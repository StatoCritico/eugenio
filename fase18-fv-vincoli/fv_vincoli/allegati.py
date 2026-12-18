"""Allegati della relazione di fattibilità (decisione di Paolo, 02/12/2026, D9).

Ogni relazione PDF termina con tre allegati, costruiti qui dall'esito concreto dell'analisi (`analisi.analizza`) e dalla
regione del terreno; i testi e le voci stanno in `allegati.toml` (dati separati dal codice):

- **Allegato 1 – Nota sulla legislazione regionale** (`legislazione`): parte nazionale comune (art. 11-bis D.Lgs.
  190/2024 e sentenze, procedure, paesaggio, bacino, incendi) e testo della regione del terreno (legge sulle aree idonee
  e stato, ricorsi, piano paesaggistico, piani di bacino vigenti e adottati in salvaguardia, Autorità di bacino, data di
  verifica e affidabilità del testo); valore legale delle cartografie usate nell'analisi (ufficiale, in salvaguardia,
  ricognitivo, tecnico, indizio, amministrativo) dal campo `valore_legale` del registro o dalle regole di `allegati.toml`.
  Dal 18/12/2026 (registro normativo, opzione A) la chiave `norme` aggiunge gli estremi degli atti della regione e
  nazionali letti da `norme.toml` (numero, data, bollettino, stato, prossima scadenza, link ufficiale): i testi
  verificati di `allegati.toml` restano com'erano.
- **Allegato 2 – Verifiche non fatte automaticamente** (`verifiche`): strati «non disponibili» con il motivo e a chi
  chiedere, controlli senza dati aperti, dati con copertura parziale, criteri che dipendono dal progetto o dalla
  proprietà, letture e stime di EuGEnio da confermare; ogni voce secondo la regione e secondo l'esito (`[[verifica]]`
  con le condizioni `quando`). È anche l'elenco del CSV della pagina. Nel PDF le voci si raggruppano per ufficio o ente
  da interpellare (`uffici`, `per_ufficio`, `righe_uffici`; decisione di Paolo, 02/12/2026, risposta B); fuori dalle
  regioni coperte gli strati con fonti solo regionali citano `fonte_altrove` (`fuori_copertura`).
- **Allegato 4 – Registro dei rischi** (`rischi`, 10/12/2026, richiesta di Paolo, sul modello dei documenti di due
  diligence): una riga per ogni strato che esclude, condiziona o è da verificare sul terreno (o vicino, se esclude o
  condiziona), più aree idonee e zona agricola quando sono condizioni: rischio in parole semplici, fonte (strato e licenza),
  norma di riferimento (campo `norma` del registro), effetto, **condizione per procedere** ([[condizione]] di
  `allegati.toml`) e ufficio da interpellare (stesse regole [[ufficio]] dell'Allegato 2). Nelle due letture («norma» e
  «prudente»); solo presentazione, nessuna regola nuova.
- **Allegato 3 – Nota sulle licenze** (`licenze`): licenza della relazione (CC BY 4.0, CC BY-SA 4.0 solo se uno strato
  CC BY-SA trova qualcosa, D16) e obblighi di chi la riusa; dati mostrati con la loro licenza; dati solo come numeri
  aggregati (Terna/Econnextion, portali VIA, SIT Puglia) e perché; dati TZ-SAM CC BY-NC (l'asterisco del piè di
  pagina); dati usati nei calcoli e mai mostrati (`mostrabile = false`); MWp degli impianti esistenti stimati dalla
  superficie (D18).

`allegati(esito, strati)` restituisce `{"versione", "regione", "legislazione", "verifiche", "licenze", "rischi"}`, senza
geometrie e senza dati GME/EEX. Solo libreria standard: lo usa anche l'api.
"""
from __future__ import annotations

import re
import tomllib
from pathlib import Path

QUI = Path(__file__).resolve().parent
TESTI = QUI / "allegati.toml"
TITOLI = {"legislazione": "Allegato 1 – Nota sulla legislazione regionale",
          "verifiche": "Allegato 2 – Verifiche non fatte automaticamente",
          "licenze": "Allegato 3 – Nota sulle licenze",
          "rischi": "Allegato 4 – Registro dei rischi"}
TROVATO = ("interferenza", "fascia", "vicino")
ORDINE_CLASSI = ("ufficiale", "salvaguardia", "ricognitivo", "tecnico", "indizio", "amministrativo")
ORDINE_CATEGORIE = ("non_disponibile", "copertura", "dati_non_aperti", "progetto", "letture")
NOTA_NON_DISPONIBILE = "archivio non ancora preparato sul server"
TZSAM = "impianti_fv_tzsam"

_cache: dict[tuple, dict] = {}


def testi(percorso: Path | None = None) -> dict:
    """Testi e voci di `allegati.toml` (letti una volta per versione del file)."""
    p = Path(percorso or TESTI)
    chiave = (str(p), p.stat().st_mtime_ns)
    if chiave not in _cache:
        _cache[chiave] = tomllib.loads(p.read_text(encoding="utf-8"))
    return _cache[chiave]


def _corrisponde(sid: str, modello: str) -> bool:
    sid = str(sid or "")
    return sid.startswith(modello[:-1]) if modello.endswith("*") else sid == modello


def _primo(sid: str, voci, chiave: str = "strati"):
    """Prima voce (dict con un elenco di modelli in `chiave`) che corrisponde all'id."""
    for v in voci or []:
        if any(_corrisponde(sid, m) for m in v.get(chiave) or []):
            return v
    return None


def _norm(x) -> str:
    return re.sub(r"[^a-z]", "", str(x or "").lower())


def nome_regione(regione: str) -> str:
    """Nome della regione come in `idonee.REGIONI` (accetta «Friuli Venezia Giulia», «Trentino», ecc.)."""
    if not regione:
        return ""
    try:
        from .idonee import regione as _reg
        return _reg({"regione": regione}) or regione
    except Exception:   # noqa: BLE001
        return regione


def testo_regione(regione: str, d: dict | None = None) -> tuple[dict, bool]:
    """(testo della regione, specifico?) da `allegati.toml`; il testo generico se la regione non c'è."""
    d = d or testi()
    k = _norm(nome_regione(regione))
    for r in d.get("regione") or []:
        if k and _norm(r["nome"]) == k:
            return r, True
    return {**d.get("generica", {}), "nome": regione or ""}, False


def fuori_copertura(strato: dict | None, regione: str) -> bool:
    """True se lo strato ha fonti solo regionali (`copertura` = elenco di regioni del registro, es. vincolo
    idrogeologico, incendi regionali, siti contaminati della Puglia) e la regione del terreno non è fra quelle (o non è
    nota): lì fonte e url del registro nominano altre regioni e non si citano (02/12/2026)."""
    cop = str((strato or {}).get("copertura") or "nazionale")
    if _norm(cop) in ("nazionale", "italia"):
        return False
    return _norm(nome_regione(regione)) not in {_norm(x) for x in re.split(r"[,;]", cop) if x.strip()}


def _registro(strati) -> dict:
    if strati is None:
        try:
            from . import registro
            strati = registro()
        except Exception:   # noqa: BLE001
            strati = []
    return {s.get("id"): s for s in strati or []}


def _comune(esito: dict) -> str:
    c = esito.get("comune") or {}
    n = c.get("nome") if isinstance(c, dict) else ""
    if not n:
        ps = esito.get("particelle") or []
        n = (ps[0].get("comune") if ps and isinstance(ps[0], dict) else "") or ""
    return f"Comune di {n}" if n else "Comune"


def _riempi(t: str, ctx: dict) -> str:
    for k, v in ctx.items():
        t = t.replace("{" + k + "}", v)
    return t[:1].upper() + t[1:] if t else t


# ---------------------------------------------------------------------------------------------- Allegato 1
def classe_valore(testo: str) -> str:
    """Classe del valore legale da un testo del registro («ufficiale (vigente)», «adottato, in salvaguardia», …)."""
    t = str(testo or "").lower()
    if "salvaguardia" in t or "adottat" in t:
        return "salvaguardia"
    if t.startswith("ufficiale"):
        return "ufficiale"
    if "ricognitiv" in t:
        return "ricognitivo"
    if "non ufficial" in t or "indizio" in t:
        return "indizio"
    return "tecnico"


def valore_legale(sid: str, strato: dict | None, esito: dict | None = None, d: dict | None = None) -> dict:
    """{"classe", "testo"} del valore legale di uno strato: campo `valore_legale` dell'esito o del registro, altrimenti la
    regola di `allegati.toml`, altrimenti «tecnico»."""
    d = d or testi()
    v = (esito or {}).get("valore_legale") or (strato or {}).get("valore_legale")
    if v:
        return {"classe": classe_valore(v), "testo": str(v)}
    r = _primo(sid, d.get("valore_legale"))
    if r:
        return {"classe": r["classe"], "testo": r.get("testo", "")}
    return {"classe": "tecnico", "testo": ""}


def norme_allegato(regione: str) -> dict | None:
    """Estremi degli atti dal registro normativo (`norme.toml`, 18/12/2026) per la regione e nazionali; None se il
    registro non c'è o non si legge (l'Allegato 1 resta com'era)."""
    try:
        from .norme import per_allegato
        return per_allegato(regione)
    except Exception:   # noqa: BLE001
        return None


def legislazione(esito: dict, strati=None, d: dict | None = None, con_norme: bool = True) -> dict:
    d = d or testi()
    per_id = _registro(strati)
    reg = nome_regione(esito.get("regione") or ((esito.get("comune") or {}).get("regione") if isinstance(esito.get("comune"), dict) else ""))
    t, specifica = testo_regione(reg, d)
    voci = [{"tema": "Legge regionale sulle aree idonee", "testo": t.get("legge_aree_idonee", "")},
            {"tema": "Stato della legge", "testo": t.get("stato_legge", "")},
            {"tema": "Ricorsi e sentenze", "testo": t.get("ricorsi", "")},
            {"tema": "Piano paesaggistico", "testo": t.get("paesaggio", "")},
            {"tema": "Piani di bacino (PAI, PGRA)", "testo": t.get("bacino", "")}]
    if t.get("salvaguardia"):
        voci.append({"tema": "Piani adottati in salvaguardia", "testo": t["salvaguardia"]})
    voci = [v for v in voci if v["testo"]]
    # valore legale delle cartografie davvero usate (esito diverso da «non disponibile»)
    classi: dict[str, list] = {}
    for e in esito.get("esiti") or []:
        if e.get("esito") == "non_disponibile":
            continue
        sid = e.get("strato", "")
        v = valore_legale(sid, per_id.get(sid), e, d)
        dett = v["testo"] if ((e.get("valore_legale") or (per_id.get(sid) or {}).get("valore_legale"))) else ""
        classi.setdefault(v["classe"], []).append({"strato": sid, "nome": e.get("nome") or sid, "dettaglio": dett,
                                                  "regola": "" if dett else v["testo"],
                                                  "trovato": e.get("esito") in TROVATO})
    cart = []
    for c in ORDINE_CLASSI:
        if c in classi:
            regole = list(dict.fromkeys(x["regola"] for x in classi[c] if x["regola"]))
            cart.append({"classe": c, "spiegazione": d.get("classi", {}).get(c, c), "regole": regole,
                         "strati": [{k: x[k] for k in ("strato", "nome", "dettaglio", "trovato")} for x in classi[c]]})
    naz = d.get("nazionale", {})
    return {"titolo": TITOLI["legislazione"], "regione": reg or "", "specifica": specifica,
            "modulo": bool(t.get("modulo")), "verificata": t.get("verificata", ""), "affidabilita": t.get("affidabilita", ""),
            "autorita_bacino": t.get("autorita_bacino", ""), "ancora_da_verificare": t.get("ancora_da_verificare", ""),
            "voci": voci, "note": list(t.get("note") or []),
            "collegamenti": [dict(c) for c in t.get("collegamenti") or []], "cartografie": cart,
            "nazionale": {"titolo": naz.get("titolo", ""), "paragrafi": list(naz.get("paragrafi") or []),
                          "collegamenti": [dict(c) for c in naz.get("collegamenti") or []], "verificata": naz.get("verificata", "")},
            "data_verifica": d.get("data_verifica", ""),
            **({"norme": n} if con_norme and (n := norme_allegato(reg)) else {})}


# ---------------------------------------------------------------------------------------------- Allegato 2
def _esiti_di(esiti, modello: str):
    return [e for e in esiti if _corrisponde(e.get("strato"), modello)]


def _testo_esito(e: dict) -> str:
    parti = [e.get("nota") or "", e.get("nome") or ""]
    for x in e.get("elementi") or []:
        parti += [str(x.get("nome") or ""), str(x.get("tipo") or ""), str(x.get("contesto") or ""), str(x.get("articolo_nta") or "")]
    return " ".join(parti).lower()


def condizione(c: str, esito: dict, regione_testo: dict, specifica: bool) -> bool:
    """Una condizione `quando` di una voce dell'allegato 2 (vedi allegati.toml)."""
    es = esito.get("esiti") or []
    tipo, _, resto = c.partition(":")
    if tipo == "sempre":
        return True
    if tipo == "presente":
        return bool(_esiti_di(es, resto))
    if tipo == "trovato":
        return any(e.get("esito") in TROVATO for e in _esiti_di(es, resto))
    if tipo == "non_disponibile":
        return any(e.get("esito") == "non_disponibile" for e in _esiti_di(es, resto))
    if tipo == "letto":
        return any(e.get("esito") != "non_disponibile" for e in _esiti_di(es, resto))
    if tipo == "testo":
        modello, _, parole = resto.partition(":")
        return any(parole.lower() in _testo_esito(e) for e in _esiti_di(es, modello))
    if tipo == "agrivoltaico":
        return bool(esito.get("agrivoltaico"))
    if tipo == "cer":
        return bool(esito.get("cer"))
    if tipo == "idonea":
        return (esito.get("idoneita") or {}).get("classe") in ("idonea", "idonea_da_confermare")
    if tipo == "cumulo":
        cu = esito.get("cumulo") or {}
        return bool(cu.get("fasce")) and cu.get("disponibile") is not False
    if tipo == "via_a_parte":
        for f in (esito.get("concorrenza") or {}).get("fasce") or []:
            if any((x.get("n") or 0) > 0 for x in ((f.get("via") or {}).get("a_parte") or [])):
                return True
        return False
    if tipo == "senza_modulo":
        return not regione_testo.get("modulo")
    if tipo == "legge_regionale":
        return (specifica and not regione_testo.get("modulo")
                and str(regione_testo.get("stato_legge", "")).lower().startswith("in vigore"))
    return False


def _chi_strato(sid: str, strato: dict | None, d: dict) -> str:
    for k, v in (d.get("chi_strato") or {}).items():
        if _corrisponde(sid, k):
            return v
    f = str((strato or {}).get("fonte") or "").split(" – ")[0].strip()
    return f or "ente che pubblica il dato"


def verifiche(esito: dict, strati=None, d: dict | None = None) -> dict:
    d = d or testi()
    per_id = _registro(strati)
    reg = nome_regione(esito.get("regione") or "")
    rt, specifica = testo_regione(reg, d)
    ctx = {"comune": _comune(esito), "regione": reg or "questa regione",
           "autorita_bacino": rt.get("autorita_bacino") or "Autorità di bacino distrettuale competente"}
    voci: list[dict] = []
    # 1. strati «non disponibili» per questa analisi (archivio mancante, servizio non raggiungibile, copertura parziale)
    for e in esito.get("esiti") or []:
        if e.get("esito") != "non_disponibile":
            continue
        sid = e.get("strato", "")
        s = per_id.get(sid) or {}
        nota = (e.get("nota") or NOTA_NON_DISPONIBILE).strip()
        n = nota.lower()
        cat = "copertura" if ("fuori dall" in n or "senza studio" in n or "non copre" in n) else "non_disponibile"
        if "raggiungibil" in n or "non riuscit" in n:
            nota += " (servizio non raggiungibile o valutazione non riuscita: riprovare più tardi)"
        fonte = s.get("fonte") or e.get("fonte") or ""
        url = s.get("url") or ""
        if fuori_copertura(s, reg):                    # fonti di altre regioni: testo generico, niente url (02/12/2026)
            fonte, url = s.get("fonte_altrove") or f"dati della Regione, non ancora raccolti da EuGEnio per {reg or 'questa regione'}", ""
            if nota == NOTA_NON_DISPONIBILE:
                nota = f"per {reg or 'la regione del terreno'} EuGEnio non ha ancora un dato aperto di questo strato"
        voci.append({"id": f"strato:{sid}", "categoria": cat, "voce": e.get("nome") or s.get("nome") or sid,
                     "motivo": nota[:1].upper() + nota[1:] + (f". Fonte: {fonte}" if fonte else "") + (f" ({url})" if url.startswith("http") else ""),
                     "chi": _riempi(_chi_strato(sid, s, d), ctx), "rif": "", "strati": [sid], "nota": nota, "chiedere": ""})
    # 2. voci della regione e dell'esito
    for v in d.get("verifica") or []:
        regs = v.get("regioni") or []
        if regs and _norm(reg) not in {_norm(x) for x in regs}:
            continue
        if _norm(reg) in {_norm(x) for x in v.get("escludi") or []}:
            continue
        if not any(condizione(c, esito, rt, specifica) for c in v.get("quando") or []):
            continue
        motivo = _riempi(v.get("motivo", ""), ctx)
        if v["id"] == "usi_civici":
            motivo = _motivo_usi_civici(esito, motivo)
        voci.append({"id": v["id"], "categoria": v.get("categoria", "dati_non_aperti"), "voce": _riempi(v["voce"], ctx),
                     "motivo": motivo, "chi": _riempi(v.get("chi", ""), ctx), "rif": v.get("rif", ""),
                     "strati": list(v.get("strati") or []), "chiedere": _riempi(v.get("chiedere", ""), ctx)})
    tolti = set()
    for x in voci:
        if x["id"].startswith("strato:") or not x["strati"]:
            continue
        nd = [y for y in voci if y["id"].startswith("strato:") and any(_corrisponde(y["strati"][0], m) for m in x["strati"])]
        if nd:
            x["motivo"] = (x["motivo"].rstrip(". ") + ". Non disponibili su questo server: "
                           + "; ".join(y["voce"] for y in nd) + ".")
            x["assorbiti"] = [nome_breve(y["voce"]) for y in nd]
            tolti.update(y["id"] for y in nd)
    voci = [x for x in voci if x["id"] not in tolti]
    ordine = {c: i for i, c in enumerate(ORDINE_CATEGORIE)}
    voci.sort(key=lambda x: ordine.get(x["categoria"], 99))
    nomi = d.get("categorie") or {}
    for x in voci:
        x["categoria_nome"] = nomi.get(x["categoria"], x["categoria"])
    return {"titolo": TITOLI["verifiche"], "regione": reg or "",
            "introduzione": ("Controlli che questa analisi non ha fatto o ha fatto solo in parte: dati che mancano o non sono "
                             "aperti, servizi non raggiungibili, coperture parziali, criteri che dipendono dal progetto o "
                             "dalla proprietà, letture di EuGEnio da confermare. Per ognuno: perché e a chi chiedere."),
            "voci": voci, "in_ogni_caso": list(d.get("in_ogni_caso") or []),
            "categorie": [{"id": c, "nome": nomi.get(c, c)} for c in ORDINE_CATEGORIE if any(x["categoria"] == c for x in voci)],
            "uffici": per_ufficio(voci, d, ctx, reg)}


# ---------------------------------------------------------------------------------------------- Allegato 2 per ufficio
def nome_breve(nome: str) -> str:
    """Nome di una voce senza le parentesi lunghe («Pericolosità idraulica bassa (P1, scarsa probabilità)» →
    «Pericolosità idraulica bassa»); le sigle brevi restano («Aree aeroportuali (DBTR)»)."""
    n = re.sub(r"\s*\(([^()]*)\)", lambda m: m.group(0) if len(m.group(1)) <= 12 else "", str(nome or ""))
    return n.strip() or str(nome or "")


def _parole(testo: str, parole) -> int | None:
    """Prima posizione, a inizio di parola e senza distinguere maiuscole, di una delle parole nel testo."""
    pos = [m.start() for p in parole or [] for m in [re.search(r"(?<![^\W\d_])" + re.escape(p), testo, re.I)] if m]
    return min(pos) if pos else None


def ufficio_di(chi: str, d: dict | None = None) -> tuple[str | None, list[str]]:
    """(ufficio principale, altri uffici nominati) di un testo «a chi chiedere», con le regole [[ufficio]] del TOML:
    il principale è il primo nominato nel testo (a pari posizione, la parola più lunga)."""
    d = d or testi()
    trovati = []
    for u in d.get("ufficio") or []:
        best = None
        for p in u.get("parole") or []:
            i = _parole(chi, [p])
            if i is not None and (best is None or (i, -len(p)) < best):
                best = (i, -len(p))
        if best is not None:
            trovati.append((best, u["id"]))
    trovati.sort()
    return (trovati[0][1] if trovati else None), [x[1] for x in trovati[1:]]


def _frase(t: str) -> str:
    t = str(t or "").strip().split(". ")[0].rstrip(". ")
    return t[:1].lower() + t[1:] if t[1:2].islower() else t


def per_ufficio(voci: list[dict], d: dict | None = None, ctx: dict | None = None, reg: str = "") -> list[dict]:
    """Allegato 2 raggruppato per ufficio o ente da interpellare (decisione di Paolo, 02/12/2026, risposta B: nel PDF
    metà dello spazio; pagina e CSV restano per voce). Per gruppo: nome, voci (nomi brevi), perché (deduplicato, con il
    numero di voci), cosa chiedere (deduplicato), altri uffici nominati, decisioni citate."""
    d = d or testi()
    ctx = ctx or {}
    regole = {u["id"]: u for u in d.get("ufficio") or []}
    ordine = {u["id"]: i for i, u in enumerate(d.get("ufficio") or [])}
    brevi = d.get("categorie_brevi") or d.get("categorie") or {}
    gruppi: dict[str, dict] = {}
    for x in voci:
        uid, altri = ufficio_di(x.get("chi") or "", d)
        chiave = uid or f"altro:{x.get('chi') or ''}"
        if uid:
            u = regole[uid]
            nome = _riempi(u.get("nome", uid), ctx) if not (uid == "regione" and not reg) else "Regione"
        else:
            nome = x.get("chi") or "Ente competente"
        g = gruppi.setdefault(chiave, {"id": chiave, "nome": nome, "voci": [], "id_voci": [], "perche": {}, "chiedere": [],
                                       "anche": [], "rif": [], "categorie": []})
        x["ufficio"] = chiave
        g["voci"].append(nome_breve(x.get("voce") or ""))
        g["id_voci"].append(x["id"])
        if x["categoria"] not in g["categorie"]:
            g["categorie"].append(x["categoria"])
        motivi = [_frase(x.get("nota") or NOTA_NON_DISPONIBILE) if x["id"].startswith("strato:")
                  else brevi.get(x["categoria"], x["categoria"])]
        if x["id"].startswith("strato:"):
            chiedere = (regole.get(uid) or {}).get("chiedere_strati") or "dato ufficiale aggiornato"
        else:
            chiedere = x.get("chiedere") or nome_breve(x.get("voce") or "").lower()
            if x.get("assorbiti"):
                motivi.append("non disponibili su questo server: " + ", ".join(x["assorbiti"]))
        for m in motivi:
            g["perche"][m] = g["perche"].get(m, 0) + 1
        if chiedere not in g["chiedere"]:
            g["chiedere"].append(chiedere)
        if x.get("rif") and x["rif"] not in g["rif"]:
            g["rif"].append(x["rif"])
        for a in altri:
            n = regole[a].get("breve") or _riempi(regole[a].get("nome", a), ctx)
            if a != uid and n not in g["anche"]:
                g["anche"].append(n)
    out = []
    for g in sorted(gruppi.values(), key=lambda g: (ordine.get(g["id"], 99), g["id"])):
        g["n"] = len(g["voci"])
        g["perche"] = [f"{k} ({n})" if n > 1 else k for k, n in g["perche"].items()]
        out.append(g)
    return out


def _motivo_usi_civici(esito: dict, base: str) -> str:
    """Il testo degli usi civici secondo l'esito: dato mancante, solo indicativo o da confermare."""
    es = [e for e in esito.get("esiti") or [] if "usi_civici" in str(e.get("strato") or "")]
    if not es:
        return base
    e = es[0]
    if e.get("esito") == "non_disponibile":
        return "Dato non disponibile su questo server: da chiedere."
    if e.get("da_chiedere") or e.get("possibile"):
        return (e.get("nota") or base).strip()
    if e.get("esito") in TROVATO:
        return "La cartografia indica usi civici sul terreno o vicino: l'accertamento e il mutamento di destinazione sono del Comune e della Regione."
    return base


# ---------------------------------------------------------------------------------------------- Allegato 3
def licenze(esito: dict, strati=None, d: dict | None = None) -> dict:
    d = d or testi()
    L = d.get("licenze") or {}
    per_id = _registro(strati)
    lic = (esito.get("licenze") or {})
    relazione = lic.get("relazione") if lic.get("relazione") in ("CC BY 4.0", "CC BY-SA 4.0") else "CC BY 4.0"
    nc = bool((esito.get("cumulo") or {}).get("nota_nc") or lic.get("nc"))
    sa = lic.get("strati_sa") or []
    if relazione == "CC BY-SA 4.0":
        testo = L.get("by_sa", "").replace("{strati}", ", ".join(x.get("nome") or x.get("strato") for x in sa) or "alluvioni ISPRA, IFFI")
    else:
        testo = L.get("by", "")
    mostrati: dict[str, list] = {}
    for x in L.get("sempre_mostrati") or []:
        mostrati.setdefault(x["licenza"], []).append(x["testo"])
    aggregati, non_mostrati, visti = [], [], set()
    osm = False
    for e in esito.get("esiti") or []:
        sid = e.get("strato", "")
        if e.get("esito") == "non_disponibile" or sid in visti:
            continue
        visti.add(sid)
        s = per_id.get(sid) or {}
        licenza = e.get("licenza") or s.get("licenza") or "non indicata"
        nome = e.get("nome") or s.get("nome") or sid
        ag = _primo(sid, d.get("aggregati"))
        if ag:                                         # solo se ha contato qualcosa vicino al terreno
            if e.get("esito") in TROVATO:
                aggregati.append({"strato": sid, "nome": nome, "licenza": licenza, "motivo": ag["motivo"]})
            else:
                visti.discard(sid)
            continue
        if sid == TZSAM:
            continue                                   # nota NC a parte
        mostrabile = e.get("mostrabile") if e.get("mostrabile") is not None else s.get("mostrabile", True)
        if not mostrabile:
            nm = _primo(sid, d.get("non_mostrati"))
            non_mostrati.append({"strato": sid, "nome": nome, "licenza": licenza,
                                 "motivo": nm["motivo"] if nm else f"licenza: {licenza}",
                                 "esito": e.get("esito"), "trovato": e.get("esito") in TROVATO})
            continue
        licenza = s.get("licenza") or licenza          # licenza dello strato (l'esito del cumulo le somma)
        if "odbl" in licenza.lower():
            osm = True
        att = s.get("attribuzione") or f"{nome}: {s.get('fonte') or e.get('fonte') or ''}"
        mostrati.setdefault(licenza, [])
        if att not in mostrati[licenza]:
            mostrati[licenza].append(att)
    usati = _fonti_concorrenza(esito.get("concorrenza"))
    for a in (esito.get("concorrenza") or {}).get("archivi") or []:   # concorrenza: solo numeri aggregati (D1, D4)
        aid = a.get("id") or ""
        if aid in visti or not any(_corrisponde(aid, m) for m in usati):
            continue
        visti.add(aid)
        ag = _primo(aid, d.get("aggregati"))
        aggregati.append({"strato": aid, "nome": a.get("attribuzione") or a.get("nome") or aid,
                          "licenza": a.get("licenza") or "non dichiarata",
                          "motivo": ag["motivo"] if ag else "licenza non dichiarata: solo numeri elaborati"})
    note = []
    if nc:
        note.append(L.get("nc", ""))
    if osm:
        note.append(L.get("odbl", ""))
    if non_mostrati:
        note.append(L.get("retino", ""))
    if (esito.get("cumulo") or {}).get("fasce"):
        note.append(L.get("stime", ""))
    return {"titolo": TITOLI["licenze"], "introduzione": L.get("introduzione", ""), "licenza": relazione,
            "asterisco": nc, "testo_licenza": testo, "strati_sa": [dict(x) for x in sa],
            "titoli": {k: L.get(k, "") for k in ("mostrati", "aggregati", "non_mostrati")},
            "mostrati": [{"licenza": k, "fonti": v} for k, v in mostrati.items()],
            "aggregati": aggregati, "non_mostrati": non_mostrati,
            "tzsam": {"licenza": "CC BY-NC 4.0", "nota": L.get("nc", "")} if nc else None,
            "note": [n for n in note if n]}


def _fonti_concorrenza(c: dict | None) -> set[str]:
    """Archivi della concorrenza che hanno contato qualcosa nelle fasce (modelli di id)."""
    out = set()
    for f in (c or {}).get("fasce") or []:
        if (f.get("econnextion") or {}).get("mw"):
            out.add("econnextion")
        v = f.get("via") or {}
        if v.get("n") or any((x.get("n") or 0) > 0 for x in v.get("a_parte") or []):
            out.add("progetti_via_*")
        if (f.get("puglia") or {}).get("n"):
            out.update({"impianti_fer_puglia", "pug_impianti_fer_2122"})
    return out


# ---------------------------------------------------------------------------------------------- Allegato 4
EFFETTI_REGISTRO = {"esclude": "esclude", "condiziona": "condiziona", "segnala": "da verificare"}
GRAVITA_REGISTRO = {"esclude": 0, "condiziona": 1, "segnala": 2}
LETTURE = ("norma", "prudente")


def _effetto_letto(e: dict, lettura: str) -> str:
    """Effetto nella lettura (come analisi.effetto_letto, senza importarla: qui solo libreria standard)."""
    let = (e.get("letture") or {}).get(lettura) if isinstance(e.get("letture"), dict) else None
    if isinstance(let, dict) and let.get("effetto"):
        return let["effetto"]
    if lettura == "prudente":
        return e.get("effetto_prudente") or e.get("effetto") or ""
    return e.get("effetto") or ""


def _quota_letta(e: dict, lettura: str) -> float:
    let = (e.get("letture") or {}).get(lettura) if isinstance(e.get("letture"), dict) else None
    if isinstance(let, dict) and let.get("quota_esclusa") not in (None, "") and _effetto_letto(e, lettura) == "esclude":
        return float(let["quota_esclusa"])
    return float(e.get("quota") or 0)


def _metri(x) -> str:
    x = float(x or 0)
    if x >= 1000:
        return f"{x / 1000:.1f}".replace(".", ",") + " km"
    return f"{round(x):,}".replace(",", ".") + " m"


def _per_cento(q: float) -> str:
    return f"{max(1, round(100 * q))} %"


def condizione_per(sid: str, gruppo: str, d: dict) -> dict | None:
    """Prima [[condizione]] di allegati.toml che corrisponde allo strato (id) o, se nessuna, al suo gruppo."""
    c = _primo(sid, d.get("condizione"))
    if c:
        return c
    return next((x for x in d.get("condizione") or [] if gruppo and gruppo in (x.get("gruppi") or [])), None)


def _ufficio(chi: str, d: dict, ctx: dict, reg: str) -> tuple[str, str]:
    """(id, nome) dell'ufficio da interpellare, con le regole [[ufficio]] dell'Allegato 2."""
    uid, _ = ufficio_di(chi, d)
    if not uid:
        return f"altro:{chi}", chi or "Ente competente"
    u = next(x for x in d.get("ufficio") or [] if x["id"] == uid)
    nome = _riempi(u.get("nome", uid), ctx) if not (uid == "regione" and not reg) else "Regione"
    return uid, nome


def _rischio_testo(e: dict, lettura: str) -> str:
    nome = e.get("nome") or e.get("strato") or ""
    es = e.get("esito")
    el = [str(x.get("nome") or "") for x in (e.get("elementi") or []) if x.get("nome")]
    el = [x for x in dict.fromkeys(el) if x and x != nome][:2]
    q = _quota_letta(e, lettura)
    if es == "vicino":
        t = f"{nome}: " + (f"a {_metri(e['distanza_m'])} dal terreno" if e.get("distanza_m") else "vicino al terreno")
    elif es == "fascia":
        t = f"{nome}: il terreno è nella fascia di rispetto" + (f" ({_per_cento(q)} del terreno)" if q > 0 else "")
    else:
        t = f"{nome}: copre il {_per_cento(q)} del terreno" if q > 0 else f"{nome}: sul terreno"
    return t + (f" – {'; '.join(el)}" if el else "")


def righe_rischi(esito: dict, lettura: str, strati=None, d: dict | None = None) -> list[dict]:
    """Righe del registro dei rischi nella lettura data: strati che escludono, condizionano o sono da verificare sul terreno
    (o vicini, se escludono o condizionano), poi aree idonee e zona agricola quando sono condizioni. Ordine: ufficio
    (come l'Allegato 2), poi gravità."""
    d = d or testi()
    per_id = _registro(strati)
    reg = nome_regione(esito.get("regione") or "")
    rt, _ = testo_regione(reg, d)
    ctx = {"comune": _comune(esito), "regione": reg or "questa regione",
           "autorita_bacino": rt.get("autorita_bacino") or "Autorità di bacino distrettuale competente"}
    rr = d.get("registro_rischi") or {}
    ordine_uffici = {u["id"]: i for i, u in enumerate(d.get("ufficio") or [])}
    righe: list[dict] = []
    for e in esito.get("esiti") or []:
        es, eff = e.get("esito"), _effetto_letto(e, lettura)
        if eff not in EFFETTI_REGISTRO:
            continue
        if es in ("interferenza", "fascia"):
            if eff == "esclude" and isinstance(e.get("letture"), dict) and _quota_letta(e, lettura) <= 0:
                continue                                 # parte ripida solo nell'altra lettura (pendenza)
        elif not (es == "vicino" and eff in ("esclude", "condiziona")):
            continue
        sid = e.get("strato") or ""
        s = per_id.get(sid) or {}
        c = condizione_per(sid, e.get("gruppo") or s.get("gruppo") or "", d) or {}
        base = _riempi(c.get("testo") or rr.get("predefinita") or "verifica presso l'ente competente", ctx)
        base = base[:1].lower() + base[1:]
        if es == "vicino":
            cond = (rr.get("vicino") or "") + base
        elif eff == "esclude":
            cond = (rr.get("esclude") or "") + base
        else:
            cond = base
        chi = _riempi(c.get("chi") or _chi_strato(sid, s, d), ctx)
        uid, unome = _ufficio(chi, d, ctx, reg)
        lic = e.get("licenza") or s.get("licenza") or "licenza non dichiarata"
        fonte = e.get("fonte") or s.get("fonte") or ""
        righe.append({"strato": sid, "gruppo": e.get("gruppo") or s.get("gruppo") or "", "esito": es,
                      "rischio": _rischio_testo(e, lettura),
                      "fonte": f"{e.get('nome') or s.get('nome') or sid}" + (f" – {fonte}" if fonte else "") + f" ({lic})",
                      "licenza": lic, "norma": e.get("norma_legge") or e.get("norma") or s.get("norma") or "",
                      "effetto": eff, "effetto_testo": EFFETTI_REGISTRO[eff],
                      "condizione": cond[:1].upper() + cond[1:], "chi": chi, "ufficio": uid, "ufficio_nome": unome})
    # aree idonee e zona agricola (classe da idonee.classifica: nessuna regola nuova)
    i = esito.get("idoneita") or {}
    ci = next((x for x in d.get("condizione_idoneita") or [] if x.get("classe") == i.get("classe")), None)
    if ci:
        m = [str(x) for x in i.get("motivi") or []]
        chi = _riempi(ci.get("chi", ""), ctx)
        uid, unome = _ufficio(chi, d, ctx, reg)
        eff = "esclude" if i.get("classe") == "non_idonea" else "segnala"
        righe.append({"strato": "aree_idonee", "gruppo": "idonee", "esito": i.get("classe"),
                      "rischio": ci["rischio"] + (f": {m[0]}" if m else ""),
                      "fonte": "Regole delle aree idonee di EuGEnio (regole_idonee.toml, dagli strati dell'analisi)",
                      "licenza": "CC BY 4.0", "norma": "D.Lgs. 190/2024 art. 11-bis e legge regionale sulle aree idonee",
                      "effetto": eff, "effetto_testo": "non idonea" if eff == "esclude" else
                      ("idonea da confermare" if i.get("classe") == "idonea_da_confermare" else "da verificare"),
                      "condizione": _riempi(ci["testo"], ctx), "chi": chi, "ufficio": uid, "ufficio_nome": unome})
    agr = i.get("agricolo") or {}
    terra = (esito.get("tipo") or ("agrivoltaico" if esito.get("agrivoltaico") else "terra")) == "terra"
    ca = next((x for x in d.get("condizione_agricolo") or [] if x.get("fv_a_terra") == agr.get("fv_a_terra")), None)
    if ca and terra:
        chi = _riempi(ca.get("chi", ""), ctx)
        uid, unome = _ufficio(chi, d, ctx, reg)
        eff = ca.get("effetto") or "segnala"
        righe.append({"strato": "zona_agricola", "gruppo": "suolo", "esito": agr.get("fv_a_terra"), "rischio": ca["rischio"],
                      "fonte": "Uso del suolo (ISPRA o regionale) e regole delle aree idonee di EuGEnio", "licenza": "CC BY 4.0",
                      "norma": agr.get("norma") or "D.Lgs. 190/2024 art. 11-bis c. 2", "effetto": eff,
                      "effetto_testo": EFFETTI_REGISTRO.get(eff, eff), "condizione": _riempi(ca["testo"], ctx),
                      "chi": chi, "ufficio": uid, "ufficio_nome": unome})
    righe.sort(key=lambda r: (ordine_uffici.get(r["ufficio"], 99), r["ufficio"], GRAVITA_REGISTRO.get(r["effetto"], 9)))
    return righe


def registro_rischi(esito: dict, strati=None, d: dict | None = None) -> dict:
    """Allegato 4 – Registro dei rischi (10/12/2026): righe nelle due letture, con quelle della lettura dell'analisi in
    `righe`; per ufficio, il rimando all'Allegato 2 quando lo stesso ufficio vi compare."""
    d = d or testi()
    rr = d.get("registro_rischi") or {}
    lettura = esito.get("lettura") if esito.get("lettura") in LETTURE else "prudente"
    per = {l: righe_rischi(esito, l, strati, d) for l in LETTURE}
    v = (esito.get("allegati") or {}).get("verifiche") or {}
    in_all2 = {u.get("id") for u in v.get("uffici") or []}
    for rs in per.values():
        for r in rs:
            r["in_allegato_2"] = r["ufficio"] in in_all2
    return {"titolo": rr.get("titolo") or TITOLI["rischi"], "introduzione": rr.get("introduzione", ""),
            "nessuno": rr.get("nessuno", ""), "lettura": lettura, "righe": per[lettura], "letture": per}


def righe_registro(alleg: dict, lettura: str | None = None) -> list[list[str]]:
    """Allegato 4 come righe di tabella: [rischio, fonte, norma, effetto, condizione per procedere, ufficio]."""
    r = (alleg or {}).get("rischi") or {}
    rs = (r.get("letture") or {}).get(lettura) if lettura else None
    return [[x["rischio"], x["fonte"], x.get("norma") or "—", x["effetto_testo"], x["condizione"],
             x["ufficio_nome"] + (" (vedi anche Allegato 2)" if x.get("in_allegato_2") else "")]
            for x in (rs if rs is not None else r.get("righe") or [])]


# ---------------------------------------------------------------------------------------------- insieme
def allegati(esito: dict, strati=None) -> dict:
    """Gli allegati della relazione dall'esito dell'analisi (D9; il quarto, registro dei rischi, dal 10/12/2026). `strati`:
    registro (predefinito quello del pacchetto)."""
    d = testi()
    if strati is None:
        strati = list(_registro(None).values())
    out = {"versione": d.get("versione", ""), "regione": nome_regione(esito.get("regione") or ""),
           "legislazione": legislazione(esito, strati, d), "verifiche": verifiche(esito, strati, d),
           "licenze": licenze(esito, strati, d)}
    # Allegato 4 (10/12/2026): dopo l'Allegato 2, per il rimando agli stessi uffici
    out["rischi"] = registro_rischi({**esito, "allegati": out}, strati, d)
    return out


def righe_uffici(alleg: dict) -> list[list[str]]:
    """Allegato 2 per ufficio, come righe della tabella del PDF: [a chi chiedere, voci e perché, cosa chiedere]."""
    out = []
    for g in ((alleg or {}).get("verifiche") or {}).get("uffici") or []:
        chi = g["nome"] + (f" (anche: {', '.join(g['anche'])})" if g.get("anche") else "")
        cosa = (f"{g['n']} {'voce' if g['n'] == 1 else 'voci'}: " + "; ".join(g["voci"]) + ". Perché: "
                + "; ".join(g["perche"])
                + (f" ({'decisione' if len(g['rif']) == 1 else 'decisioni'} {', '.join(g['rif'])})" if g.get("rif") else "") + ".")
        chiedere = "; ".join(g["chiedere"])
        out.append([chi, cosa, chiedere[:1].upper() + chiedere[1:] + "."])
    return out


def righe_csv(alleg: dict) -> list[list[str]]:
    """Allegato 2 come righe del CSV: [categoria, verifica, perché, a chi chiedere] (gemella di fv_vincoli.js)."""
    return [[x.get("categoria_nome", ""), x.get("voce", ""), x.get("motivo", ""), x.get("chi", "")]
            for x in ((alleg or {}).get("verifiche") or {}).get("voci") or []]
