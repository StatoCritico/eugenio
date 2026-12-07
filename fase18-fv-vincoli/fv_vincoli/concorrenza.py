"""«Concorrenza sulla rete» (tappa 4 della fase 18, 01/12/2026): progetti FV e agrivoltaici **in iter** nei comuni che
toccano le fasce in km scelte dall'utente, senza doppi conteggi evidenti tra le fonti, e saturazione della cabina primaria
più vicina. Dal corso (sezione 7): «controllare gli altri impianti autorizzati o in VIA nei dintorni»; dal webinar:
«Concorrenza: gli impianti in autorizzazione chiedono la stessa rete nella stessa zona».

Fonti (archivi solo sul server, tutti `mostrabile = false`: qui escono **solo numeri aggregati**, mai righe o geometrie):
  * `econnextion.sqlite`         richieste di connessione FER per comune e stato (Terna; decisione del 20/11: solo numeri
                                 elaborati), con i confini di tutti i comuni;
  * `progetti_via_<fonte>.sqlite` progetti in VIA/verifica/PAUR per comune (MASE e portali regionali: `progetti_via.py`);
  * `impianti_fer_puglia.sqlite` anagrafe FER della Puglia (D.G.R. 2122/2012): poligoni autorizzati e in valutazione;
  * `gem_impianti.sqlite`        progetti FV da 20 MW in su non ancora in esercizio di Global Energy Monitor (CC BY 4.0,
                                 dal 06/12/2026, `gem.py`): punti con lo stato del progetto, posizioni «segnaposto» scartate.

Metodo (dichiarato nella risposta e nella relazione):
  1. **Comuni nelle fasce**: per ogni fascia (distanza dal bordo del terreno) i comuni che la toccano e la quota della loro
     superficie dentro la fascia; i MW di ogni comune si contano per quella quota (come per Econnextion nel cumulo).
  2. **Per comune, per fonte**: Econnextion = MW del solare in tutti gli stati; VIA = MW dei progetti in corso,
     favorevoli da meno di 5 anni o in fase preliminare (un
     progetto in più comuni si divide in parti uguali; un progetto presente sia nel MASE sia in un portale regionale — stesso
     comune e potenza entro il 2 % — conta una volta); Puglia = MW stimati dei poligoni autorizzati o in valutazione non
     ancora realizzati (superficie × 0,65 MWp/ha, assegnati al comune che contiene il loro centro); GEM = MW dei progetti
     FV annunciati, in pre-costruzione o in costruzione (da 20 MW in su), assegnati al comune che contiene il punto.
  3. **Senza doppi conteggi**: per ogni comune si prende il **massimo** tra le fonti, non la somma: le fonti vedono in
     buona parte gli stessi progetti (quasi tutti i progetti in VIA hanno già una richiesta di connessione a Terna; gli
     autorizzati pugliesi sono in Econnextion come STMD o nulla osta). È una stima per difetto della pressione in arrivo.
  4. **Niente stima pesata** (decisione di Paolo, 02/12/2026, D1): si danno solo i **totali lordi divisi per stato** del
     progetto (VIA: preliminare, in corso, favorevole; Puglia: in valutazione, autorizzato; Econnextion: stati dell'iter
     di connessione; GEM: annunciato, pre-costruzione, costruzione, contati per distanza dal terreno), oltre al massimo
     tra le fonti per comune.
  5. **Righe a parte, fuori dal totale** (D2): «VIA favorevoli scadute (più di 5 anni)» e «esito non noto» (procedure
     concluse senza esito o stato non riconosciuto), con numero di progetti e MW per fascia (`via.a_parte`).

    concorrenza(terreno, ctx, fasce_km=None, rete=None) -> dict
"""
from __future__ import annotations

import datetime as dt
import json
import sqlite3
from pathlib import Path

import shapely
from shapely import wkb as swkb

from .archivio import bbox_allargato, in_metri, leggi_info
from .intorno import fasce_valide

ECONNEXTION = "econnextion.sqlite"
PUGLIA = "impianti_fer_puglia.sqlite"
GEM = "gem_impianti.sqlite"
# province pugliesi (prime tre cifre del codice ISTAT del comune): Foggia, Bari, Taranto, Brindisi, Lecce, BAT
PROVINCE_PUGLIA = ("071", "072", "073", "074", "075", "110")
PREFISSO_VIA = "progetti_via_"
STATI_VIA = ("in_corso", "preliminare", "positivo")   # nel totale (D1: totali lordi per stato, senza pesi)
STATI_VIA_A_PARTE = ("scaduto", "sconosciuto")        # D2: righe a parte, fuori dal totale
CATEGORIE_PUGLIA = ("in_valutazione", "autorizzato")
DENSITA_AUTORIZZATI_MWP_HA = 0.65            # come impianti_fv per gli impianti dal 2018
ANNI_VALIDITA_VIA = 5                        # art. 25 c. 5 D.Lgs. 152/2006: efficacia del provvedimento di VIA ≥ 5 anni
NOTA_MANCA = "archivi dei progetti in iter non ancora preparati sul server"
NOMI_STATI_VIA = {"in_corso": "VIA o verifica in corso", "preliminare": "solo fase preliminare (scoping, valutazione "
                  "preliminare, screening che chiede la VIA)", "positivo": "VIA favorevole (da meno di 5 anni)"}
NOMI_A_PARTE = {"scaduto": "VIA favorevoli scadute (più di 5 anni)",
                "sconosciuto": "esito non noto (procedure concluse senza esito o stato non riconosciuto)"}
NOMI_PUGLIA = {"in_valutazione": "in valutazione (anagrafe FER Puglia)", "autorizzato": "autorizzati o in cantiere, non "
               "ancora realizzati (anagrafe FER Puglia)"}
METODO = ("per ogni fascia, i comuni che la toccano contano per la quota della loro superficie dentro la fascia; per ogni "
          "comune si prende il massimo tra le fonti (richieste di connessione a Terna, procedure di VIA del MASE e delle "
          "regioni, anagrafe FER della Puglia, progetti FV da 20 MW in su di Global Energy Monitor), non la somma, perché le fonti vedono in buona parte gli stessi progetti; un "
          "progetto in VIA su più comuni si divide in parti uguali; un progetto presente nel MASE e in un portale regionale "
          "(stesso comune, potenza entro il 2 %) conta una volta; i progetti con esito negativo, archiviati o ritirati non si "
          "contano; le VIA favorevoli da più di 5 anni e i progetti con esito non noto sono in righe a parte, fuori dal "
          "totale; si danno i totali lordi per stato, senza pesi")


def _cartella(dati) -> Path | None:
    if not dati:
        return None
    d = Path(dati)
    return d / "fv_vincoli" if (d / "fv_vincoli").is_dir() and not (d / ECONNEXTION).exists() else d


def _ro(p: Path) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{p}?mode=ro", uri=True)


def _comuni(archivi: list[Path], bbox) -> dict[str, dict]:
    """Confini dei comuni nel riquadro, dalle tabelle `comuni` degli archivi (prima Econnextion, che li ha tutti)."""
    x0, y0, x1, y1 = bbox
    out: dict[str, dict] = {}
    for p in archivi:
        try:
            con = _ro(p)
            try:
                for istat, nome, w in con.execute(
                        "SELECT c.istat, c.nome, c.wkb FROM comuni c JOIN comuni_rt r ON c.rid = r.id "
                        "WHERE r.maxx >= ? AND r.minx <= ? AND r.maxy >= ? AND r.miny <= ?", (x0, x1, y0, y1)):
                    if istat not in out:
                        out[istat] = {"istat": istat, "nome": nome, "g": in_metri(swkb.loads(w))}
            finally:
                con.close()
        except sqlite3.Error:
            continue
    return out


def _econnextion(p: Path, istat: list[str]) -> tuple[dict, dict]:
    per: dict[str, dict] = {}
    if not istat:
        return per, leggi_info(p)
    con = _ro(p)
    try:
        q = ",".join("?" * len(istat))
        for i, stato, mw in con.execute(f"SELECT istat, stato, SUM(potenza_mw) FROM progetti WHERE fonte = 'Solare' "
                                        f"AND istat IN ({q}) GROUP BY istat, stato", istat):
            d = per.setdefault(i, {"mw": 0.0, "stati": {}})
            d["mw"] += mw or 0
            d["stati"][stato] = d["stati"].get(stato, 0) + (mw or 0)
    finally:
        con.close()
    return per, leggi_info(p)


def _via(archivi: list[Path], istat: list[str], oggi: dt.date) -> tuple[dict, list[dict], dict]:
    """Progetti in VIA dei comuni dati, da tutti gli archivi `progetti_via_*` (MASE per primo), senza doppioni.
    Ritorna ({istat: [(id, stato, mw_quota)]}, info degli archivi, {id: progetto}); stato «scaduto» = VIA favorevole
    di più di 5 anni (D2), «sconosciuto» = esito non noto (D2): tutti e due fuori dal totale."""
    progetti: dict[str, dict] = {}
    righe: list[tuple] = []
    infos = []
    archivi = sorted(archivi, key=lambda p: (p.name != f"{PREFISSO_VIA}mase.sqlite", p.name))
    limite = (oggi - dt.timedelta(days=365 * ANNI_VALIDITA_VIA)).isoformat()
    for p in archivi:
        try:
            con = _ro(p)
        except sqlite3.Error:
            continue
        try:
            infos.append({"archivio": p.stem, **leggi_info(p)})
            if not istat:
                continue
            q = ",".join("?" * len(istat))
            for pid, i, quota, stato, mw, d_av, d_es, n in con.execute(
                    f"SELECT p.id, c.istat, c.quota, p.stato, p.potenza_mw, p.data_avvio, p.data_esito, p.n_comuni "
                    f"FROM progetti_comuni c JOIN progetti p ON p.id = c.progetto WHERE c.istat IN ({q})", istat):
                if stato == "positivo" and (d_es or d_av or "9999") < limite:
                    stato = "scaduto"                                   # VIA favorevole scaduta (D2: riga a parte)
                if stato not in STATI_VIA and stato not in STATI_VIA_A_PARTE:
                    continue                                            # negativo, archiviato, ritirato
                righe.append((pid, i, quota, stato, mw))
                progetti.setdefault(pid, {"id": pid, "stato": stato, "mw": mw, "comuni": set(), "fonte": p.stem})
                progetti[pid]["comuni"].add(i)
        except sqlite3.Error:
            pass
        finally:
            con.close()
    # doppioni tra MASE e regioni: stesso comune e potenza entro il 2 % → vale il primo (MASE)
    tenuti: dict[str, dict] = {}
    for pid, x in progetti.items():
        dop = next((y for y in tenuti.values() if y["fonte"] != x["fonte"] and x["mw"] and y["mw"]
                    and abs(x["mw"] - y["mw"]) <= 0.02 * y["mw"] and x["comuni"] & y["comuni"]), None)
        if dop is None:
            tenuti[pid] = x
        else:
            dop.setdefault("doppioni", []).append(pid)
    per: dict[str, list] = {}
    for pid, i, quota, stato, mw in righe:
        if pid in tenuti:
            per.setdefault(i, []).append((pid, stato, (mw or 0) * (quota or 0)))
    return per, infos, tenuti


def _puglia(p: Path, bbox, t3035, comuni: dict, r_max: float) -> tuple[list[dict], dict]:
    """Poligoni autorizzati o in valutazione (non realizzati) entro r_max dal terreno, uniti per pratica, con comune."""
    from .archivio import cerca
    pezzi: dict[str, dict] = {}
    for g, nome, tipo, a in cerca(p, bbox):
        if tipo not in CATEGORIE_PUGLIA:
            continue
        k = str(a.get("objectid") or nome)
        x = pezzi.get(k)
        gm = in_metri(g)
        if x is None:
            pezzi[k] = {"cat": tipo, "g": gm, "area": float(a.get("area_m2") or 0)}
        else:
            x["g"] = x["g"].union(gm)
    out = []
    alberi = list(comuni.values())
    for x in pezzi.values():
        d = float(x["g"].distance(t3035))
        if d > r_max:
            continue
        area = x["area"] or float(x["g"].area)
        c = x["g"].representative_point()
        istat = next((k["istat"] for k in alberi if k["g"].contains(c)), None)
        out.append({"cat": x["cat"], "distanza_m": d, "area_m2": area,
                    "mw": area / 1e4 * DENSITA_AUTORIZZATI_MWP_HA, "istat": istat})
    return out, leggi_info(p)


def concorrenza(terreno, ctx: dict, fasce_km=None, rete: dict | None = None, oggi: dt.date | None = None) -> dict:
    """Numeri aggregati dei progetti in iter nei comuni dentro le fasce (vedi il metodo in testa al modulo)."""
    fasce = fasce_valide(fasce_km if fasce_km is not None else (ctx or {}).get("fasce_km"))
    cart = _cartella((ctx or {}).get("dati"))
    oggi = oggi or dt.date.today()
    out = {"disponibile": False, "fasce_km": fasce, "fasce": [], "comuni": [], "archivi": [], "fonti": [], "metodo": METODO,
           "nota": "", "cabina_primaria": None,
           "licenza": "solo numeri elaborati (fonti con licenza non dichiarata o riservata: nessun dato dei singoli progetti)"}
    _cabina(out, rete)
    if cart is None or not cart.exists():
        out["nota"] = NOTA_MANCA
        return out
    p_e = cart / ECONNEXTION
    p_via = sorted(cart.glob(f"{PREFISSO_VIA}*.sqlite"))
    p_pu = cart / PUGLIA
    p_gem = cart / GEM
    presenti = [p for p in [p_e, *p_via, p_pu, p_gem] if p.exists()]
    if not presenti:
        out["nota"] = NOTA_MANCA
        return out
    t3035 = in_metri(terreno)
    r_max = fasce[-1] * 1000.0
    bbox = bbox_allargato(terreno, r_max + 100)
    comuni = _comuni([p for p in [p_e, *p_via] if p.exists()], bbox)
    zone = {f: t3035.buffer(f * 1000.0, 32) for f in fasce}
    quote: dict[float, dict[str, float]] = {f: {} for f in fasce}
    for k, c in comuni.items():
        g = c["g"]
        if not g.intersects(zone[fasce[-1]]):
            continue
        for f in fasce:
            if g.intersects(zone[f]):
                q = g.intersection(zone[f]).area / g.area if g.area else 0
                if q > 0:
                    quote[f][k] = q
    toccati = sorted(quote[fasce[-1]])
    econ, info_e = (_econnextion(p_e, toccati) if p_e.exists() else ({}, {}))
    via, info_v, tenuti = _via(p_via, toccati, oggi)
    pug, info_p = (_puglia(p_pu, bbox, t3035, comuni, r_max) if p_pu.exists() else ([], {}))
    gem_l, info_g = _gem(terreno, cart, r_max) if p_gem.exists() else ([], {})
    gem_per_comune: dict[str, float] = {}
    for x in gem_l:
        if x.get("istat"):
            gem_per_comune[x["istat"]] = gem_per_comune.get(x["istat"], 0.0) + float(x.get("mw") or 0)
    # l'anagrafe FER della Puglia conta solo per un terreno in Puglia o vicino (03/12/2026): un comune pugliese nella
    # fascia più ampia o un poligono dell'anagrafe entro la fascia; altrove niente colonna a 0 MW nella pagina e nel PDF
    puglia_vicina = p_pu.exists() and (bool(pug) or any(str(k).zfill(6)[:3] in PROVINCE_PUGLIA for k in toccati))
    pug_per_comune: dict[str, dict] = {}
    for x in pug:
        if x["istat"]:
            d = pug_per_comune.setdefault(x["istat"], {"mw": 0.0})
            d["mw"] += x["mw"]
    from .econnextion import ORDINE_STATI
    for f in fasce:
        q = quote[f]
        e_stati: dict[str, float] = {}
        e_mw = 0.0
        v_stati = {s: {"n": 0, "mw": 0.0} for s in STATI_VIA + STATI_VIA_A_PARTE}
        v_visti: set = set()
        a_parte_visti: set = set()
        stima = 0.0
        prevale = {"econnextion": 0, "via": 0, "puglia": 0, "gem": 0}
        for k, qk in q.items():
            e = econ.get(k) or {}
            for s, mw in (e.get("stati") or {}).items():
                e_stati[s] = e_stati.get(s, 0) + mw * qk
            e_mw += (e.get("mw") or 0) * qk
            v_mw = 0.0
            for pid, s, mwq in via.get(k, []):
                v_stati[s]["mw"] += mwq * qk
                visti = v_visti if s in STATI_VIA else a_parte_visti
                if s in STATI_VIA:
                    v_mw += mwq
                if pid not in visti:
                    visti.add(pid)
                    v_stati[s]["n"] += 1
            pu = pug_per_comune.get(k) or {}
            cand = {"econnextion": e.get("mw") or 0, "via": v_mw, "puglia": pu.get("mw") or 0,
                    "gem": gem_per_comune.get(k, 0.0)}
            migliore = max(cand, key=lambda n: cand[n])
            if cand[migliore] > 0:
                prevale[migliore] += 1
            stima += cand[migliore] * qk
        if not comuni and gem_l:                    # senza i confini dei comuni (niente Econnextion né VIA): solo GEM
            g_f = [x for x in gem_l if x["distanza_m"] <= f * 1000]
            stima = sum(float(x.get("mw") or 0) for x in g_f)
            prevale["gem"] = len({x.get("istat") or x["nome"] for x in g_f})
        dentro = [x for x in pug if x["distanza_m"] <= f * 1000]
        pu_cat = {c: {"n": sum(1 for x in dentro if x["cat"] == c), "ettari": round(sum(x["area_m2"] for x in dentro if x["cat"] == c) / 1e4, 1),
                      "mw": round(sum(x["mw"] for x in dentro if x["cat"] == c), 1)} for c in CATEGORIE_PUGLIA}
        out["fasce"].append({
            "km": f, "n_comuni": len(q),
            "econnextion": {"mw": round(e_mw, 1),
                            "per_stato": [{"stato": s, "mw": round(e_stati[s], 1)} for s in
                                          sorted(e_stati, key=lambda s: ORDINE_STATI.index(s) if s in ORDINE_STATI else 99)]}
            if p_e.exists() else None,
            "via": {"n": len(v_visti), "mw": round(sum(v_stati[s]["mw"] for s in STATI_VIA), 1),
                    "per_stato": [{"stato": s, "nome": NOMI_STATI_VIA[s], "n": v_stati[s]["n"], "mw": round(v_stati[s]["mw"], 1)}
                                  for s in ("preliminare", "in_corso", "positivo")],
                    # D2: fuori dal totale
                    "a_parte": [{"stato": s, "nome": NOMI_A_PARTE[s], "n": v_stati[s]["n"], "mw": round(v_stati[s]["mw"], 1)}
                                for s in STATI_VIA_A_PARTE]} if p_via else None,
            "puglia": {"n": sum(v["n"] for v in pu_cat.values()), "mw": round(sum(v["mw"] for v in pu_cat.values()), 1),
                       "per_categoria": [{"categoria": c, "nome": NOMI_PUGLIA[c], **pu_cat[c]} for c in CATEGORIE_PUGLIA]}
            if puglia_vicina else None,
            "gem": _gem_fascia(gem_l, f) if p_gem.exists() else None,
            "stima_mw": round(stima, 1), "fonte_prevalente": prevale})
    nomi = {k: comuni[k]["nome"] for k in quote[fasce[-1]]}
    out["comuni"] = [{"istat": k, "nome": nomi[k], "quota": round(v, 3)}
                     for k, v in sorted(quote[fasce[-1]].items(), key=lambda kv: -kv[1])][:40]
    out["n_comuni"] = len(quote[fasce[-1]])
    out["disponibile"] = True
    if p_e.exists():
        out["archivi"].append(_voce("econnextion", "Richieste di connessione FER per comune (Terna, Econnextion)", info_e))
    for i in info_v:
        out["archivi"].append(_voce(i.get("archivio") or i.get("id", ""), i.get("nome", ""), i))
    if puglia_vicina:
        out["archivi"].append(_voce("impianti_fer_puglia", info_p.get("nome", "Anagrafe FER della Puglia"), info_p))
    if p_gem.exists():
        out["archivi"].append({**_voce("gem_impianti", "Progetti FV da 20 MW in su (Global Energy Monitor)", info_g),
                               "nome": "Progetti FV da 20 MW in su (Global Energy Monitor)", "mostrabile": True})
    mancano = [n for n, p in (("Econnextion", p_e), ("VIA", p_via[0] if p_via else None)) if p is None or not p.exists()]
    if mancano:
        out["nota"] = f"non ancora sul server: {', '.join(mancano)}; i numeri contano solo le altre fonti"
    out["doppioni_via"] = sum(len(x.get("doppioni", [])) for x in tenuti.values())
    out["fonti"] = [{"testo": a["attribuzione"] + (f" ({a['edizione']})" if a.get("edizione") else ""), "licenza": a["licenza"]}
                    for a in out["archivi"] if a.get("attribuzione")]
    return out


def _gem(terreno, cart: Path, r_max: float) -> tuple[list[dict], dict]:
    from .gem import progetti_fv
    try:
        return progetti_fv(terreno, {"dati": cart}, r_max)
    except Exception:   # noqa: BLE001 - archivio illeggibile: la concorrenza va avanti con le altre fonti
        return [], {}


def _gem_fascia(gem_l: list[dict], km: float) -> dict:
    """Progetti FV di GEM entro la fascia (distanza dal bordo del terreno), per stato; i progetti si contano una volta
    anche con più fasi."""
    from .gem import IN_PROGETTO, NOMI_STATI, _nmw
    d = [x for x in gem_l if x["distanza_m"] <= km * 1000]
    return {**_nmw(d), "per_stato": [{"stato": s, "nome": NOMI_STATI[s], **_nmw([x for x in d if x.get("stato") == s])}
                                     for s in IN_PROGETTO]}


def _voce(aid: str, nome: str, info: dict) -> dict:
    return {"id": aid, "nome": info.get("nome") or nome, "attribuzione": info.get("attribuzione", ""),
            "licenza": info.get("licenza", ""), "edizione": info.get("edizione", ""), "copertura": info.get("copertura", ""),
            "mostrabile": False}


def _cabina(out: dict, rete: dict | None) -> None:
    """Cabina primaria più vicina (già calcolata dal server con la saturazione di e-distribuzione, se c'è)."""
    rete = rete or {}
    cp = rete.get("piu_vicina") or ((rete.get("cabine") or [None])[0])
    if cp:
        out["cabina_primaria"] = {k: cp.get(k) for k in ("nome", "codice_cp", "gestore", "distanza_m", "livello",
                                                         "area_gse", "data_saturazione") if cp.get(k) is not None}
    if rete.get("criticita_comune"):
        out["criticita_comune"] = rete["criticita_comune"]


STRATI = {   # id del registro → (fonte nei numeri della fascia, archivio)
    "econnextion": ("econnextion", ECONNEXTION),
    "progetti_via_mase": ("via", f"{PREFISSO_VIA}mase.sqlite"),
    "progetti_via_er": ("via", f"{PREFISSO_VIA}er.sqlite"),
    "impianti_fer_puglia": ("puglia", PUGLIA),
}


def valuta(terreno, ctx: dict) -> list[dict]:
    """Esiti § 4 (effetto «informa», gruppo «rete») degli archivi della concorrenza: «vicino» se nella fascia più ampia ci
    sono MW in iter di quella fonte, «nessuna» se no, «non_disponibile» se l'archivio manca. Il calcolo resta in
    ctx["_concorrenza"] perché l'analisi non lo rifaccia. Senza geometrie e senza elementi (fonti solo per elaborazioni)."""
    c = concorrenza(terreno, ctx)
    if isinstance(ctx, dict):
        ctx["_concorrenza"] = c
    cart = _cartella((ctx or {}).get("dati"))
    from . import registro
    try:
        per_id = {s["id"]: s for s in registro()}
    except Exception:   # noqa: BLE001
        per_id = {}
    out = []
    ult = (c.get("fasce") or [None])[-1]
    for sid, (chiave, nome_file) in STRATI.items():
        s = per_id.get(sid, {"nome": sid, "gruppo": "rete", "effetto": "informa", "fonte": "", "licenza": "", "norma": ""})
        base = {"strato": sid, "nome": s.get("nome", sid), "gruppo": s.get("gruppo", "rete"), "effetto": "informa",
                "area_m2": 0, "quota": 0, "distanza_m": None, "elementi": [], "norma": s.get("norma", ""),
                "fonte": s.get("fonte", ""), "licenza": s.get("licenza", ""), "anno": "", "mostrabile": False}
        if cart is None or not (cart / nome_file).exists() or not ult:
            out.append({**base, "esito": "non_disponibile", "nota": "archivio non ancora preparato sul server"})
            continue
        if chiave == "puglia" and ult.get("puglia") is None:
            continue                                  # terreno lontano dalla Puglia: l'anagrafe FER non c'entra
        f = ult.get(chiave) or {}
        mw = float(f.get("mw") or 0)
        n = f.get("n")
        nota = (f"{mw:.0f} MW in iter".replace(".", ",") + (f" ({n} progetti)" if n is not None else "")
                + f" nei comuni entro {ult['km']:g} km (quota dei comuni dentro la fascia)")
        out.append({**base, "esito": "vicino" if mw > 0 else "nessuna", "nota": nota,
                    "anno": (leggi_info(cart / nome_file).get("edizione") or "")[:4]})
    return out


def riassunto(c: dict) -> str:
    """Una riga per pagina e relazione: stima nella fascia più ampia."""
    if not c or not c.get("disponibile") or not c.get("fasce"):
        return (c or {}).get("nota") or NOTA_MANCA
    f = c["fasce"][-1]
    dove = f"nei {f['n_comuni']} comuni entro {f['km']:g} km" if f.get("n_comuni") else f"entro {f['km']:g} km"
    pezzi = [f"{f['stima_mw']:.0f} MW di progetti FV in iter (massimo tra le fonti per comune) {dove}".replace(".", ",")]
    if f.get("via"):
        pezzi.append(f"{f['via']['n']} progetti in VIA")
    return "; ".join(pezzi)


if __name__ == "__main__":       # prova veloce: python -m fv_vincoli.concorrenza lon lat [dati]
    import sys
    lon, lat = float(sys.argv[1]), float(sys.argv[2])
    t = shapely.Point(lon, lat).buffer(0.003)
    print(json.dumps(concorrenza(t, {"dati": sys.argv[3] if len(sys.argv) > 3 else None}), ensure_ascii=False, indent=1))
