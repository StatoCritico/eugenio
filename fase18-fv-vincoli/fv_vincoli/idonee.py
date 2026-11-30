"""Aree idonee per il fotovoltaico a terra e l'agrivoltaico (fase 18, agente C, 30/11/2026; contratto § 6).

    classifica(esiti, ctx) -> {"regime", "classe", "criteri", "procedura", "agricolo", "nota", …}

`esiti`: gli esiti degli strati (§ 4 del contratto: strato, gruppo, effetto, esito, quota, distanza_m, elementi; gli
strati delle infrastrutture hanno anche `fasce`, la quota del terreno entro ciascuna distanza usata dalle regole);
`ctx`: potenza_kwp, cer, agrivoltaico, regione, comune_istat (§ 5).

Le regole stanno in `regole_idonee.toml` (nazionali e regionali, ognuna con articolo, fonte e data di verifica); il
quadro normativo in `../ricerche/C_aree_idonee_normativa.md`. Principi di prudenza:

  * «idonea» solo con un criterio pieno (terreno INTERAMENTE nell'area, art. 11-quater c. 3), di affidabilità «alta»,
    da una norma vigente, e senza aree non idonee, verifiche aperte o dati mancanti;
  * un criterio che dipende da titolarità o destinazione urbanistica (affidabilità «media»), un terreno solo in parte
    nell'area, una norma «incerta» o un archivio non ancora preparato danno «da_verificare», mai «idonea»;
  * «non_idonea» per i siti Natura 2000 e le aree protette è una scelta del progetto (decisione del 24/11/2026): la legge
    statale non elenca più aree non idonee e la non idoneità non è un divieto (Corte cost. 156/2026);
  * il vincolo agricolo (art. 11-bis c. 2: FV con moduli a terra in zona agricola solo nelle aree delle lett. a, c, d,
    e, f, l n. 1 e 2, o per una CER o per il PNRR; agrivoltaico sempre ammesso) è valutato a parte (`agricolo`).

Solo libreria standard: lo usa anche l'api.
"""
from __future__ import annotations

import re
import tomllib
from pathlib import Path

QUI = Path(__file__).resolve().parent
REGOLE = QUI / "regole_idonee.toml"
REGISTRO = QUI / "registro.toml"
LIMITE_CER_KW = 1000.0          # incentivi CER: singolo impianto ≤ 1 MW (DM 414/2023)
PIENA = 0.999                   # quota oltre la quale il terreno è «interamente» nell'area
NOTA_GENERALE = ("Primo controllo indicativo sui dati disponibili: non sostituisce il certificato di destinazione "
                 "urbanistica, gli strumenti di pianificazione e il parere degli enti.")
URL_11BIS = "https://www.normattiva.it/uri-res/N2Ls?urn:nir:stato:decreto.legislativo:2024-11-25;190~art11bis!vig=2026-11-30"
URL_TU = "https://www.normattiva.it/uri-res/N2Ls?urn:nir:stato:decreto.legislativo:2024-11-25;190!vig=2026-11-30"
URL_DM_CER = "https://www.mase.gov.it/sites/default/files/Decalogo-CER.pdf"

# Codice ISTAT della provincia (prime tre cifre del codice del comune) → regione (elenco 2026; i codici oltre 110 non
# elencati sono le nuove province sarde)
_PROVINCE = {
    "Piemonte": "001 002 003 004 005 006 096 103", "Valle d'Aosta": "007",
    "Lombardia": "012 013 014 015 016 017 018 019 020 097 098 108", "Trentino-Alto Adige": "021 022",
    "Veneto": "023 024 025 026 027 028 029", "Friuli-Venezia Giulia": "030 031 032 093",
    "Liguria": "008 009 010 011", "Emilia-Romagna": "033 034 035 036 037 038 039 040 099",
    "Toscana": "045 046 047 048 049 050 051 052 053 100", "Umbria": "054 055", "Marche": "041 042 043 044 109",
    "Lazio": "056 057 058 059 060", "Abruzzo": "066 067 068 069", "Molise": "070 094",
    "Campania": "061 062 063 064 065", "Puglia": "071 072 073 074 075 110", "Basilicata": "076 077",
    "Calabria": "078 079 080 101 102", "Sicilia": "081 082 083 084 085 086 087 088 089",
    "Sardegna": "090 091 092 095 104 105 106 107 111 112 113 114 115 116 117 118",
}
PROVINCIA_REGIONE = {p: r for r, ps in _PROVINCE.items() for p in ps.split()}
REGIONI = list(_PROVINCE)

_cache: dict[tuple, dict] = {}


# ------------------------------------------------------------------------------------------------------- lettura
def _toml(percorso: Path) -> dict:
    p = Path(percorso)
    if not p.exists():
        return {}
    chiave = (str(p), p.stat().st_mtime_ns)
    if chiave not in _cache:
        _cache[chiave] = tomllib.loads(p.read_text(encoding="utf-8"))
    return _cache[chiave]


def carica_regole(percorso: Path | None = None) -> dict:
    """Regole e ruoli dal TOML, controllati: ValueError se una regola è scritta male (meglio fermarsi che classificare
    a metà)."""
    d = _toml(percorso or REGOLE)
    visti = set()
    for r in d.get("regola", []):
        for k in ("id", "codice", "ambito", "tipo", "testo", "stato", "fonte", "verificata"):
            if not r.get(k) and r.get(k) != {}:
                raise ValueError(f"regola {r.get('id', '?')}: manca «{k}»")
        if r["tipo"] not in ("idonea", "non_idonea", "verifica", "informa"):
            raise ValueError(f"regola {r['id']}: tipo «{r['tipo']}» non ammesso")
        if r["stato"] not in ("vigente", "incerta", "non_applicata"):
            raise ValueError(f"regola {r['id']}: stato «{r['stato']}» non ammesso")
        if r["ambito"] != "nazionale" and r["ambito"] not in REGIONI:
            raise ValueError(f"regola {r['id']}: ambito «{r['ambito']}» sconosciuto")
        if r["id"] in visti:
            raise ValueError(f"regola {r['id']} ripetuta")
        visti.add(r["id"])
    return d


def _vicino_registro(percorso: Path | None = None) -> dict[str, float]:
    """vicino_m (o fascia_m) degli strati nel registro: serve a capire se «nessuna» vuol dire «niente entro X m»."""
    out = {}
    for s in _toml(percorso or REGISTRO).get("strato", []):
        out[s.get("id")] = max(float(s.get("vicino_m") or 0), float(s.get("fascia_m") or 0))
    return out


def regione(ctx: dict) -> str | None:
    """Regione dal contesto (nome) o, se manca, dalle prime tre cifre del codice ISTAT del comune."""
    r = (ctx.get("regione") or "").strip()
    if r:
        k = re.sub(r"[^a-z]", "", r.lower())
        for nome in REGIONI:
            if re.sub(r"[^a-z]", "", nome.lower()) == k or (k.startswith("trentino") and nome.startswith("Trentino")) \
                    or (k.startswith("friuli") and nome.startswith("Friuli")) or (k.startswith("valle") and nome.startswith("Valle")):
                return nome
        return None
    istat = re.sub(r"\D", "", str(ctx.get("comune_istat") or ""))
    if len(istat) == 6:
        return PROVINCIA_REGIONE.get(istat[:3])
    return None


# ---------------------------------------------------------------------------------------------- strati e condizioni
def _esiti_ruolo(esiti: list[dict], cond: dict, ruoli: dict) -> list[dict]:
    """Esiti a cui si riferisce la condizione: per id (`strato`) o per `ruolo`. Un ruolo è un elenco di id esatti,
    prefissi con l'asterisco («paesaggio_142_*») e gruppi («gruppo:paesaggio»): valgono tutti gli strati trovati."""
    if cond.get("strato"):
        return [e for e in esiti if e.get("strato") == cond["strato"]][:1]
    nomi = ruoli.get(cond.get("ruolo"), [cond.get("ruolo")])
    out = []
    for e in esiti:
        sid = str(e.get("strato") or "")
        for n in nomi:
            if not n:
                continue
            if (n.startswith("gruppo:") and e.get("gruppo") == n[7:]) or (n.endswith("*") and sid.startswith(n[:-1])) \
                    or sid == n:
                out.append(e)
                break
    return out


def _fascia(e: dict, m: float, tipi) -> dict | None:
    want = sorted(tipi) if tipi else None
    for f in e.get("fasce") or []:
        ft = sorted(f.get("tipi")) if f.get("tipi") else None
        if abs(float(f.get("m", -1)) - m) < 0.5 and ft == want:
            return f
    return None


def _copertura_esito(e: dict, cond: dict, vicini: dict) -> dict:
    """Copertura del terreno da parte di UN esito: intera | parziale | nessuna | ignota (+ quota, distanza)."""
    if e.get("esito") == "non_disponibile":
        return {"copertura": "ignota", "quota": None, "distanza_m": None, "motivo": e.get("nota") or "dato non disponibile"}
    entro = 0.0 if cond.get("dentro") else float(cond.get("entro_m") or 0)
    tipi = cond.get("tipi")
    f = _fascia(e, entro, tipi)
    if f is not None:
        q = float(f.get("quota") or 0)
        out = {"copertura": "intera" if q >= PIENA else ("parziale" if q > 0 else "nessuna"), "quota": q,
               "distanza_m": f.get("distanza_m"), "motivo": ""}
        if cond.get("oltre_m") and out["copertura"] != "nessuna":
            g = _fascia(e, float(cond["oltre_m"]), tipi)
            if g is None:
                out["copertura"] = "parziale"
                out["motivo"] = f"fascia dei primi {int(cond['oltre_m'])} m non calcolata"
            elif float(g.get("quota") or 0) > 1 - PIENA:
                out["copertura"] = "parziale"
                out["motivo"] = f"parte del terreno entro i primi {int(cond['oltre_m'])} m, esclusi dalla norma"
        return out
    # senza fasce calcolate: si usano quota (sovrapposizione) e distanza minima dell'esito generico
    els = e.get("elementi") or []
    if tipi:
        dentro_tipi = [x for x in els if x.get("tipo") in tipi]
        altri = [x for x in els if x.get("tipo") not in tipi]
        if els and not dentro_tipi:
            return {"copertura": "nessuna", "quota": 0.0, "distanza_m": None, "motivo": "nessun elemento del tipo richiesto"}
    else:
        dentro_tipi, altri = els, []
    d = e.get("distanza_m")
    q = float(e.get("quota") or 0)
    if entro <= 0:
        if e.get("esito") == "interferenza" or (d is not None and d <= 0.01):
            if altri and any((x.get("distanza_m") or 0) <= 0.01 for x in altri):
                return {"copertura": "parziale", "quota": q, "distanza_m": 0.0,
                        "motivo": "sovrapposizione con elementi di tipi diversi: quota del tipo richiesto non separabile"}
            return {"copertura": "intera" if q >= PIENA else "parziale", "quota": q, "distanza_m": 0.0, "motivo": ""}
        return {"copertura": "nessuna", "quota": 0.0, "distanza_m": d, "motivo": ""}
    if d is not None and d <= entro:
        if d <= 0.01 and q >= PIENA and not altri:
            return {"copertura": "intera", "quota": q, "distanza_m": d, "motivo": ""}
        return {"copertura": "parziale", "quota": None, "distanza_m": d,
                "motivo": f"distanza minima {_m(d)}: non si sa se tutto il terreno è entro {_m(entro)}"}
    if d is not None and d > entro:
        return {"copertura": "nessuna", "quota": 0.0, "distanza_m": d, "motivo": ""}
    # «nessuna» senza distanza: vale come «niente entro X m» solo se lo strato cerca almeno fino a X m
    if vicini.get(e.get("strato"), 0) >= entro:
        return {"copertura": "nessuna", "quota": 0.0, "distanza_m": None, "motivo": ""}
    return {"copertura": "ignota", "quota": None, "distanza_m": None,
            "motivo": f"lo strato non dice se ci sono elementi entro {_m(entro)}"}


_ORDINE = {"intera": 3, "parziale": 2, "ignota": 1, "nessuna": 0}


def valuta_condizione(esiti: list[dict], cond: dict, ruoli: dict, vicini: dict | None = None) -> dict:
    """Copertura complessiva della condizione: intera | parziale | nessuna | ignota | non_valutata (strato assente)."""
    if not cond:
        return {"copertura": "intera", "quota": None, "distanza_m": None, "motivo": "", "strati": []}
    sel = _esiti_ruolo(esiti, cond, ruoli)
    if not sel:
        return {"copertura": "non_valutata", "quota": None, "distanza_m": None, "strati": [],
                "motivo": f"strato «{cond.get('strato') or cond.get('ruolo')}» non presente nell'analisi"}
    vicini = vicini if vicini is not None else _vicino_registro()
    parti = [_copertura_esito(e, cond, vicini) for e in sel]
    migliore = max(parti, key=lambda p: (_ORDINE[p["copertura"]], p.get("quota") or 0))
    # più strati (es. tutti i beni tutelati): «nessuna» solo se tutti dicono nessuna
    if migliore["copertura"] == "nessuna" and any(p["copertura"] == "ignota" for p in parti):
        migliore = next(p for p in parti if p["copertura"] == "ignota")
    dist = [p["distanza_m"] for p in parti if p.get("distanza_m") is not None]
    return {**migliore, "distanza_m": min(dist) if dist else None, "strati": [e.get("strato") for e in sel],
            "elementi": [x for e in sel for x in (e.get("elementi") or [])][:3]}


def _quando(r: dict, ctx: dict, agricolo: str) -> bool:
    q = r.get("quando") or {}
    p = float(ctx.get("potenza_kwp") or 0)
    if "agricolo" in q and q["agricolo"] != (agricolo != "no"):
        return False
    if "cer" in q and bool(q["cer"]) != bool(ctx.get("cer")):
        return False
    if "agrivoltaico" in q and bool(q["agrivoltaico"]) != bool(ctx.get("agrivoltaico")):
        return False
    if "potenza_min_kw" in q and p < float(q["potenza_min_kw"]):
        return False
    if "potenza_max_kw" in q and p > float(q["potenza_max_kw"]):
        return False
    return True


# ------------------------------------------------------------------------------------------------------ testi
def _num(x: float, d: int = 0) -> str:
    s = f"{x:,.{d}f}"
    return s.replace(",", "\u0001").replace(".", ",").replace("\u0001", ".")


def _m(x) -> str:
    if x is None:
        return "–"
    return f"{_num(x / 1000, 1)} km" if x >= 1000 else f"{_num(x)} m"


def _misura(r: dict, v: dict) -> str:
    cond = r.get("condizione") or {}
    cop = v["copertura"]
    if not cond:
        return ""
    if cop == "non_valutata":
        return v["motivo"]
    if cop == "ignota":
        return f"non valutabile: {v['motivo']}"
    entro = 0 if cond.get("dentro") else float(cond.get("entro_m") or 0)
    cosa = ", ".join(e.get("nome") or "" for e in (v.get("elementi") or []) if e.get("nome"))[:120]
    cosa = f" ({cosa})" if cosa else ""
    d = v.get("distanza_m")
    if cop == "intera":
        s = "terreno interamente dentro l'area" if entro <= 0 else f"terreno interamente entro {_m(entro)}"
        return s + (f", distanza minima {_m(d)}" if d else "") + cosa
    if cop == "parziale":
        q = v.get("quota")
        s = f"{_num(100 * q)} % del terreno" if q else "solo una parte del terreno"
        s += " dentro l'area" if entro <= 0 else f" entro {_m(entro)}"
        if d is not None and entro > 0:
            s += f" (distanza minima {_m(d)})"
        return s + cosa + (f"; {v['motivo']}" if v.get("motivo") else "")
    return "nessun elemento" + ("" if entro <= 0 else f" entro {_m(entro)}") + (f" (il più vicino a {_m(d)})" if d else "")


# --------------------------------------------------------------------------------------------- classificazione
def classifica(esiti: list[dict], ctx: dict, percorso_regole: Path | None = None,
               percorso_registro: Path | None = None) -> dict:
    """Classificazione del terreno (§ 6 del contratto). Non solleva eccezioni per dati mancanti: li dichiara."""
    d = carica_regole(percorso_regole)
    ruoli = d.get("ruoli", {})
    vicini = _vicino_registro(percorso_registro)
    esiti = [e for e in (esiti or []) if isinstance(e, dict)]
    p_kw = max(0.0, float(ctx.get("potenza_kwp") or 0))
    cer = bool(ctx.get("cer")) and p_kw < LIMITE_CER_KW
    agrivolt = bool(ctx.get("agrivoltaico"))
    tecnologia = "agrivoltaico" if agrivolt else "fv_terra"
    reg = regione(ctx)
    avvertenze: list[str] = []
    if not reg:
        avvertenze.append("regione non nota: applicate solo le regole statali")

    # zona agricola (indizio dall'uso del suolo: la classificazione urbanistica va letta nel CDU)
    agr = valuta_condizione(esiti, {"ruolo": "agricolo", "dentro": True}, ruoli, vicini)
    zona_agr = {"intera": "si", "parziale": "in_parte", "nessuna": "no"}.get(agr["copertura"], "non_nota")

    criteri, informazioni, fonti = [], [], []
    for r in d.get("regola", []):
        if r["ambito"] != "nazionale" and r["ambito"] != reg:
            continue
        if tecnologia not in (r.get("tecnologie") or ["fv_terra", "agrivoltaico"]):
            continue
        if r["stato"] == "non_applicata" or not _quando(r, ctx, zona_agr):
            continue
        v = valuta_condizione(esiti, r.get("condizione") or {}, ruoli, vicini)
        cop = v["copertura"]
        if r["tipo"] == "informa":
            if cop in ("intera", "parziale"):
                informazioni.append({"id": r["id"], "codice": r["codice"], "testo": r["testo"], "misura": _misura(r, v),
                                     "stato": r["stato"], "fonte": r["fonte"], "verificata": r["verificata"]})
                fonti.append({"testo": r["codice"], "url": r["fonte"]})
            continue
        bloccata = ""
        if r["tipo"] == "idonea" and cop == "intera" and r.get("vincolo_beni_m"):
            b = valuta_condizione(esiti, {"ruolo": "beni_tutelati", "entro_m": float(r["vincolo_beni_m"])}, ruoli, vicini)
            if b["copertura"] in ("intera", "parziale"):
                bloccata = (f"entro {_m(float(r['vincolo_beni_m']))} da beni tutelati: le Regioni non possono "
                            "qualificarla idonea (art. 11-bis c. 4 lett. m)")
            elif b["copertura"] in ("ignota", "non_valutata"):
                bloccata = "?"
        sodd = {"intera": True, "nessuna": False}.get(cop)   # parziale, ignota, non_valutata → None
        if bloccata and bloccata != "?":
            sodd, cop = False, "esclusa"
        c = {"id": r["id"], "codice": r["codice"], "testo": r["testo"], "tipo": r["tipo"], "soddisfatto": sodd,
             "copertura": cop, "misura": _misura(r, v) if cop != "esclusa" else bloccata,
             "affidabilita": r.get("affidabilita", "alta" if r["tipo"] != "idonea" else "media"),
             "stato": r["stato"], "eccezione_agricola": bool(r.get("eccezione_agricola")),
             "fonte": r["fonte"], "verificata": r["verificata"], "nota": r.get("nota", ""),
             "beni_da_verificare": bloccata == "?"}
        criteri.append(c)
        if cop in ("intera", "parziale", "esclusa"):
            fonti.append({"testo": r["codice"], "url": r["fonte"]})

    # ---------------------------------------------------------------------------------------------- classe
    idonee = [c for c in criteri if c["tipo"] == "idonea"]
    piene = [c for c in idonee if c["copertura"] == "intera"]
    certe = [c for c in piene if c["affidabilita"] == "alta" and c["stato"] == "vigente" and not c["beni_da_verificare"]]
    non_id = [c for c in criteri if c["tipo"] == "non_idonea" and c["copertura"] in ("intera", "parziale")]
    non_id_ignote = [c for c in criteri if c["tipo"] == "non_idonea" and c["copertura"] == "ignota"]
    verifiche = [c for c in criteri if c["tipo"] == "verifica" and c["copertura"] in ("intera", "parziale", "ignota")]
    dubbi = [c for c in idonee if c["copertura"] in ("parziale", "ignota") or (c["copertura"] == "intera" and c not in certe)]
    non_valutati = [c for c in criteri if c["copertura"] == "non_valutata"]
    motivi: list[str] = []
    if non_id and piene:
        classe = "da_verificare"
        motivi.append(f"area idonea ({piene[0]['codice']}) ma dentro «{non_id[0]['testo']}»: idoneità per legge, "
                      "vincoli da verificare (scelta prudente)")
    elif non_id:
        classe = "non_idonea"
        motivi.append(f"dentro «{non_id[0]['testo']}»" + (" (in parte)" if non_id[0]["copertura"] == "parziale" else ""))
    elif certe and not non_id_ignote and not verifiche:
        classe = "idonea"
        motivi.append(f"{certe[0]['testo']} ({certe[0]['codice']})")
    elif certe or dubbi or non_id_ignote or verifiche:
        classe = "da_verificare"
        for c in (certe + dubbi)[:3]:
            perche = {"parziale": "solo in parte", "ignota": "dato non disponibile"}.get(c["copertura"])
            if not perche:
                perche = ("norma incerta" if c["stato"] != "vigente" else
                          "beni tutelati non controllati" if c["beni_da_verificare"] else
                          "da confermare (titolarità, stato o destinazione urbanistica)")
            motivi.append(f"{c['testo']}: {perche}")
        for c in non_id_ignote[:2]:
            motivi.append(f"non controllato: {c['testo']} (dato non disponibile)")
        for c in verifiche[:2]:
            motivi.append(f"da verificare: {c['testo']}")
    else:
        classe = "ordinaria"
        motivi.append("nessuna area idonea riconosciuta negli strati disponibili")
    for c in non_valutati:
        if c["tipo"] in ("idonea", "non_idonea", "verifica"):
            avvertenze.append(f"non controllato: {c['testo']} ({c['misura']})")

    # ---------------------------------------------------------------------------------------------- agricolo
    eccezioni = [c for c in piene if c["eccezione_agricola"]]
    ecc_certe = [c for c in eccezioni if c in certe]
    ecc_dubbie = [c for c in idonee if c["eccezione_agricola"] and c not in ecc_certe and c["copertura"] in ("intera", "parziale", "ignota")]
    if agrivolt:
        fv_terra = "non_pertinente"
    elif zona_agr == "no":
        fv_terra = "ammesso"
    elif ecc_certe:
        fv_terra = "ammesso_eccezione"
    elif cer:
        fv_terra = "ammesso_cer"
    elif ecc_dubbie or zona_agr == "non_nota":
        fv_terra = "da_verificare"
    else:
        fv_terra = "vietato"
    testi_agr = {
        "non_pertinente": "agrivoltaico: sempre ammesso con moduli adeguatamente elevati da terra (art. 11-bis c. 2), con "
                          "asseverazione che conservi almeno l'80 % della produzione lorda vendibile",
        "ammesso": "nessuna zona agricola rilevata negli strati: verificare la classificazione urbanistica (CDU)",
        "ammesso_eccezione": f"FV a terra ammesso anche in zona agricola: {ecc_certe[0]['codice'] if ecc_certe else ''} "
                             "(art. 11-bis c. 2)",
        "ammesso_cer": "FV a terra in zona agricola ammesso perché il progetto è finalizzato a una CER (art. 11-bis c. 2, "
                       "secondo periodo; art. 31 D.Lgs. 199/2021)",
        "da_verificare": "zona agricola o eccezioni non accertate: verificare CDU e titolarità prima del FV a terra",
        "vietato": "zona agricola: FV con moduli a terra non ammesso (art. 11-bis c. 2, ex art. 5 DL 63/2024); "
                   "ammessi l'agrivoltaico con moduli elevati o un impianto per una CER",
    }
    agricolo = {"zona_agricola": zona_agr, "quota": agr.get("quota"), "strati": agr.get("strati", []),
                "fv_a_terra": fv_terra, "eccezioni": [c["codice"] for c in eccezioni],
                "agrivoltaico": "sempre ammesso con moduli elevati da terra e asseverazione ≥ 80 % della produzione "
                                "lorda vendibile (art. 11-bis c. 2; art. 4 c. 1 lett. f-bis)",
                "nota": testi_agr[fv_terra], "norma": "D.Lgs. 190/2024 art. 11-bis c. 2",
                "fonte": URL_11BIS}
    if zona_agr == "non_nota":
        avvertenze.append("zona agricola non accertata (strato dell'uso del suolo non disponibile)")

    # ---------------------------------------------------------------------------------------------- procedura
    proc = procedura(p_kw, agrivolt, classe, criteri, agricolo, reg)
    regime = "cer" if cer else ("aree_idonee" if classe == "idonea" else "ordinario")
    if cer:
        informazioni += informazioni_cer(p_kw)
        fonti.append({"testo": "DM MASE 7/12/2023 n. 414 (CER)", "url": URL_DM_CER})
    fonti.append({"testo": "D.Lgs. 190/2024 art. 11-bis (aree idonee), testo vigente", "url": URL_11BIS})
    fonti.append({"testo": "D.Lgs. 190/2024, allegati A, B, C (regimi amministrativi)", "url": URL_TU})
    visti, f_uniche = set(), []
    for f in fonti:
        if f["testo"] not in visti:
            visti.add(f["testo"])
            f_uniche.append(f)
    nomi_classe = {"idonea": "Area idonea", "non_idonea": "Area non idonea", "ordinaria": "Area ordinaria",
                   "da_verificare": "Idoneità da verificare"}
    nota = f"{nomi_classe[classe]}: {'; '.join(motivi)}. {agricolo['nota'][0].upper() + agricolo['nota'][1:]}. {NOTA_GENERALE}"
    return {"regime": regime, "classe": classe, "criteri": criteri, "procedura": proc["codice"],
            "procedura_dettaglio": proc, "agricolo": agricolo, "nota": nota, "motivi": motivi,
            "regione": reg or "", "informazioni": informazioni, "avvertenze": avvertenze, "fonti": f_uniche,
            "in_evidenza": bool(cer), "versione_regole": d.get("versione", ""), "disponibile": True}


def informazioni_cer(p_kw: float) -> list[dict]:
    """Regole delle CER da ricordare nella relazione (incentivi e contributi: requisiti da verificare sul sito del GSE)."""
    base = {"stato": "vigente", "verificata": "2026-11-30"}
    return [
        {**base, "id": "cer_dm414", "codice": "DM MASE 414/2023 art. 3",
         "testo": "Tariffa premio sull'energia condivisa: impianti nuovi di potenza non superiore a 1 MW ciascuno, connessi "
                  "sotto la stessa cabina primaria dei membri (area convenzionale del GSE), fino a 5 GW e non oltre il "
                  "31/12/2027.", "misura": f"potenza di riferimento {_num(p_kw)} kWp", "fonte": URL_DM_CER},
        {**base, "id": "cer_pnrr", "codice": "DM 414/2023 tit. III; DM 127/2025; art. 28 DL 19/2026", "stato": "incerta",
         "testo": "Contributo PNRR in conto capitale (fino al 40 %) nei comuni sotto 50.000 abitanti: accordi entro il "
                  "30/06/2026 ed esercizio entro il 31/12/2027 – per un progetto nuovo verificare sul sito del GSE se è "
                  "ancora possibile.", "misura": "",
         "fonte": "https://energiaoltre.it/wp-content/uploads/2026/03/MC2-I.1.2-Regole-Operative-Facility-CACER.pdf"},
        {**base, "id": "cer_agricolo", "codice": "D.Lgs. 190/2024 art. 11-bis c. 2",
         "testo": "Il divieto del FV a terra in zona agricola non vale per i progetti finalizzati a una CER; il limite di "
                  "1 MW è quello degli incentivi, non della deroga.", "misura": "", "fonte": URL_11BIS},
    ]


def procedura(p_kw: float, agrivoltaico: bool, classe: str, criteri: list[dict], agricolo: dict,
              reg: str | None = None) -> dict:
    """Regime amministrativo probabile per un impianto NUOVO (D.Lgs. 190/2024 all. A, B, C) e valutazioni ambientali
    indicative (art. 13; all. II, II-bis, IV D.Lgs. 152/2006). Sempre «indicativa»."""
    note: list[str] = []
    piene = {c["id"]: c for c in criteri if c["copertura"] == "intera" and c["tipo"] == "idonea"}
    produttiva = any(k in piene for k in ("naz_l4_zone_produttive", "naz_d_discariche", "naz_c_cave"))
    escl = [c for c in criteri if c["tipo"] == "non_idonea" and c["copertura"] in ("intera", "parziale")]
    escl_ignota = any(c["tipo"] == "non_idonea" and c["copertura"] == "ignota" for c in criteri)
    if escl:
        note.append("in aree protette o Natura 2000 non c'è attività libera (art. 7 c. 2) e serve la valutazione "
                    "d'incidenza")
    elif escl_ignota:
        note.append("aree protette e Natura 2000 non controllate: l'attività libera va confermata (art. 7 c. 2)")
    if not p_kw:
        return {"codice": "", "riferimento": "", "via": "", "note": ["potenza non indicata"] + note, "certezza": "indicativa"}
    if not agrivoltaico and agricolo.get("fv_a_terra") == "vietato":
        return {"codice": "non ammesso a terra", "riferimento": "D.Lgs. 190/2024 art. 11-bis c. 2",
                "via": "", "certezza": "indicativa",
                "note": ["in zona agricola il FV con moduli a terra non è ammesso: valutare l'agrivoltaico (attività "
                         "libera sotto 5 MW, all. A lett. e) o un impianto per una CER"] + note}
    codice, rif = "", ""
    if agrivoltaico and p_kw < 5000 and not escl:
        codice, rif = "attività libera", "D.Lgs. 190/2024 art. 7, all. A sez. I lett. e) (agrivoltaico < 5 MW)"
    elif not agrivoltaico and produttiva and p_kw < 5000 and not escl:
        codice, rif = "attività libera", ("D.Lgs. 190/2024 art. 7, all. A sez. I lett. c) (FV a terra < 5 MW in zone "
                                          "industriali, artigianali, commerciali, discariche o cave)")
        note.append("da confermare: destinazione urbanistica, chiusura della discarica o cessazione della cava")
    elif p_kw <= 1000:
        codice, rif = "PAS", "D.Lgs. 190/2024 art. 8, all. B sez. I lett. f) (FV fino a 1 MW)"
    elif classe == "idonea" and p_kw < 12000:
        codice, rif = "PAS", "D.Lgs. 190/2024 art. 8, all. B sez. I lett. b) (FV < 12 MW in area idonea)"
    elif produttiva and 5000 <= p_kw <= 15000:
        codice, rif = "PAS", "D.Lgs. 190/2024 art. 8, all. B sez. I lett. d) (FV a terra 5–15 MW in zone produttive)"
    elif p_kw <= 300000:
        codice, rif = "AU", "D.Lgs. 190/2024 art. 9, all. C sez. I lett. a) (FV da 1 a 300 MW, Regione)"
        if classe == "da_verificare" and p_kw < 12000:
            note.append("se l'area è confermata idonea basta la PAS (all. B lett. b)")
    else:
        codice, rif = "AU statale", "D.Lgs. 190/2024 art. 9, all. C sez. II (oltre 300 MW)"
    if reg == "Emilia-Romagna" and "naz_l1_stabilimenti" in piene and codice == "AU":
        note.append("Emilia-Romagna: soglia della PAS +30 % nelle aree entro 350 m dagli stabilimenti se almeno metà "
                    "dell'energia va in autoconsumo (L.R. 5/2026 art. 10 c. 1)")
    if classe == "idonea":
        note.append("in area idonea il parere paesaggistico è obbligatorio ma non vincolante (art. 11-quater)")
    # valutazioni ambientali (indicative)
    if codice in ("attività libera", "PAS"):
        via = "nessuna VIA né verifica di assoggettabilità (art. 13 c. 1 D.Lgs. 190/2024); resta la valutazione d'incidenza se tocca Natura 2000"
    elif classe == "idonea":
        via = ("verifica di assoggettabilità statale (D.Lgs. 152/2006 all. II-bis n. 1 lett. a-bis)" if p_kw > 25000 else
               "verifica di assoggettabilità regionale (all. IV p. 2 lett. d-quater)" if p_kw > 12000 else
               "nessuna verifica dalle voci per le aree idonee (all. IV p. 2 lett. d-quater: oltre 12 MW) – da confermare")
    elif p_kw > 10000:
        via = "VIA statale (D.Lgs. 152/2006 all. II p. 2: FV oltre 10 MW)"
    elif agrivoltaico:
        via = ("verifica di assoggettabilità regionale (all. IV p. 2 lett. d-ter: agrivoltaico da 12 MW)" if p_kw >= 12000
               else "verifica di assoggettabilità regionale probabile (all. IV p. 2 lett. b, oltre 1 MW) – da confermare")
    else:
        via = "verifica di assoggettabilità regionale (D.Lgs. 152/2006 all. IV p. 2 lett. b: impianti oltre 1 MW)"
    return {"codice": codice, "riferimento": rif, "via": via + " (indicativo: soglie dimezzate in aree sensibili, DM 52/2015)",
            "note": note, "certezza": "indicativa"}
