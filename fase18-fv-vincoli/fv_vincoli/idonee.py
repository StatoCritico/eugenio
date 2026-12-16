"""Aree idonee per il fotovoltaico a terra e l'agrivoltaico (fase 18, agente C, 30/11/2026; contratto § 6).

    classifica(esiti, ctx) -> {"regime", "classe", "criteri", "procedura", "agricolo", "nota", …}

`esiti`: gli esiti degli strati (§ 4 del contratto: strato, gruppo, effetto, esito, quota, distanza_m, elementi, fonte;
molti strati hanno anche `fasce` = [{m, tipi, quota, area_m2, distanza_m, tutto}], la quota del terreno entro ciascuna
distanza usata dalle regole, ed `effetto_prudente`/`letture`, che qui non servono: l'idoneità NON dipende dalla
lettura «norma» o «prudente» scelta dall'utente, `ctx["lettura"]` è ignorato);
`ctx`: potenza_kwp, cer, agrivoltaico, regione, comune_istat (§ 5).

Le regole stanno in `regole_idonee.toml` (nazionali e regionali, ognuna con articolo, fonte e data di verifica); il
quadro normativo in `../ricerche/C_aree_idonee_normativa.md`. Classi (decisioni di Paolo del 30/11/2026, V4 e V5):

  * «idonea»: un criterio pieno (terreno INTERAMENTE nell'area, art. 11-quater c. 3), di affidabilità «alta», da una
    norma vigente, su un dato di FONTE UFFICIALE (es. perimetri dei SIN del MASE, cartografia regionale delle aree
    idonee), senza aree non idonee, verifiche aperte o dati mancanti;
  * «idonea_da_confermare»: criterio pieno e norma vigente, ma fonte NON ufficiale (OpenStreetMap: autostrade, zone
    produttive, stabilimenti, FS, aeroporti, discariche…) o criterio che dipende da destinazione urbanistica o
    titolarità (affidabilità «media»): gli effetti dell'area idonea si scrivono al condizionale;
  * «da_verificare»: dati mancanti (archivio non preparato, strato non controllato), terreno solo in parte nell'area,
    norma «incerta», beni tutelati non controllati, siti potenzialmente inquinati, UNESCO, Sardegna;
  * «non_idonea»: siti Natura 2000 e aree protette (scelta del progetto, decisioni del 24/11 e del 30/11/2026): la legge
    statale non elenca più aree non idonee e la non idoneità non è un divieto (Corte cost. 156/2026);
  * «ordinaria»: nessun criterio e tutti i dati che contano ci sono.

Prevalenza: non_idonea > da_verificare > idonea_da_confermare > idonea > ordinaria per i segnali che LIMITANO
(un'area non idonea vince anche su un'area idonea per legge; una verifica aperta o un dato mancante vince su qualunque
idoneità). I criteri di area idonea sono invece ALTERNATIVI (art. 11-bis c. 1: basta una lettera): fra loro conta il più
solido, quindi un criterio certo dà «idonea» anche se un altro è solo da confermare o parziale, e un criterio da
confermare dà «idonea_da_confermare» anche se un altro è parziale.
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
        nome = (r.get("condizione") or {}).get("comuni")
        if nome is not None and nome not in (d.get("comuni") or {}):
            raise ValueError(f"regola {r['id']}: elenco di comuni «{nome}» non definito in [comuni]")
        visti.add(r["id"])
    for nome, t in (d.get("comuni") or {}).items():
        for k in ("nome", "fonte", "codici"):
            if not t.get(k):
                raise ValueError(f"elenco di comuni {nome}: manca «{k}»")
        for c in list(t["codici"]) + list(t.get("parziali") or []):
            if not re.fullmatch(r"\d{6}", str(c)):
                raise ValueError(f"elenco di comuni {nome}: codice ISTAT «{c}» non valido")
    return d


def valuta_comuni(cond: dict, ctx: dict, d_regole: dict) -> dict:
    """(16/12/2026, L.R. Marche sulle ulteriori aree idonee) Condizione `{ comuni = "<elenco>" }`: il terreno è nell'area
    se il suo comune (codice ISTAT attuale, `ctx["comune_istat"]`) è nell'elenco `[comuni.<elenco>]` delle regole.
    `parziali` = comuni nati da fusioni di cui solo alcuni ex comuni sono nell'area: copertura «parziale»."""
    t = (d_regole.get("comuni") or {}).get(cond["comuni"]) or {}
    istat = re.sub(r"\D", "", str(ctx.get("comune_istat") or ""))
    base = {"quota": None, "distanza_m": None, "strati": [], "elementi": [], "comuni": t.get("nome", cond["comuni"]),
            "fonte_comuni": t.get("fonte_nome") or t.get("nome", "")}
    if len(istat) != 6:
        return {**base, "copertura": "ignota", "motivo": "comune del terreno non noto"}
    if istat in {str(c) for c in t.get("codici", [])}:
        return {**base, "copertura": "intera", "quota": 1.0, "motivo": ""}
    if istat in {str(c) for c in t.get("parziali", [])}:
        return {**base, "copertura": "parziale", "motivo": t.get("nota_parziali")
                or "comune nato da una fusione: solo una parte degli ex comuni è nell'elenco"}
    return {**base, "copertura": "nessuna", "quota": 0.0, "motivo": ""}


_NON_UFFICIALE = re.compile(r"openstreetmap|\bosm\b|odbl|tz-sam", re.I)


def fonte_strato(e: dict, d_regole: dict, registro: dict) -> tuple[str, bool]:
    """(nome breve della fonte, ufficiale?) di un esito. Non ufficiale se lo strato è in `[fonti] non_ufficiali` delle
    regole o se fonte/licenza (dell'esito o del registro) citano OpenStreetMap, ODbL o TZ-SAM. Senza alcuna fonte:
    non ufficiale (prudenza)."""
    sid = e.get("strato")
    reg = registro.get(sid) or {}
    testo = " ".join(str(x or "") for x in (e.get("fonte"), e.get("licenza"), reg.get("fonte"), reg.get("licenza")))
    lista = set((d_regole.get("fonti") or {}).get("non_ufficiali") or [])
    if sid in lista or _NON_UFFICIALE.search(testo):
        osm = re.search(r"openstreetmap|\bosm\b|odbl", testo, re.I)
        return ("OpenStreetMap" if osm else (e.get("fonte") or reg.get("fonte") or "una fonte non ufficiale")), False
    nome = e.get("fonte") or reg.get("fonte") or ""
    return (nome or "i dati disponibili"), bool(nome)


def _registro_strati(percorso: Path | None = None) -> dict[str, dict]:
    return {s.get("id"): s for s in _toml(percorso or REGISTRO).get("strato", [])}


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
        if isinstance(f.get("tutto"), bool):      # campo «tutto» degli strati degli altri agenti: vale lui
            cop = "intera" if f["tutto"] else ("parziale" if q > 0 else "nessuna")
        else:
            cop = "intera" if q >= PIENA else ("parziale" if q > 0 else "nessuna")
        out = {"copertura": cop, "quota": q,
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
    if cond.get("comuni"):
        el = v.get("comuni") or "l'elenco"
        if cop == "intera":
            return f"comune del terreno compreso in: {el}"
        if cop == "parziale":
            return f"comune del terreno compreso solo in parte in: {el}" + (f"; {v['motivo']}" if v.get("motivo") else "")
        return f"comune del terreno non compreso in: {el}"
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


def _codice_breve(codice: str) -> str:
    """«D.Lgs. 190/2024 art. 11-bis c. 1 lett. l) n. 2» → «art. 11-bis c. 1 lett. l) n. 2» (le regionali restano intere)."""
    return re.sub(r"^D\.Lgs\. 190/2024\s+", "", codice)


def effetti_area_idonea(eccezione_agricola: bool = False, agrivoltaico: bool = False,
                        condizionale: bool = False) -> list[str]:
    """Effetti dell'area idonea (D.Lgs. 190/2024 all. B, art. 11-quater, art. 11-bis c. 2; D.Lgs. 152/2006 all. II-bis
    e IV), al presente o al condizionale («idonea_da_confermare»)."""
    if condizionale:
        out = ["basterebbe la PAS fino a 12 MW invece dell'autorizzazione unica (all. B sez. I lett. b)",
               "il parere paesaggistico sarebbe obbligatorio ma non vincolante e non servirebbe l'autorizzazione "
               "paesaggistica per gli interventi degli all. A e B; in autorizzazione unica i termini sarebbero ridotti "
               "di un terzo (art. 11-quater, solo con l'impianto interamente nell'area)",
               "la verifica di assoggettabilità a VIA servirebbe solo oltre 12 MW (regionale, D.Lgs. 152/2006 all. IV "
               "p. 2 lett. d-quater) e oltre 25 MW (statale, all. II-bis n. 1 lett. a-bis)"]
        if eccezione_agricola and not agrivoltaico:
            out.append("il FV con moduli a terra sarebbe ammesso anche in zona agricola (art. 11-bis c. 2)")
    else:
        out = ["PAS fino a 12 MW invece dell'autorizzazione unica (all. B sez. I lett. b)",
               "parere paesaggistico obbligatorio ma non vincolante, senza autorizzazione paesaggistica per gli "
               "interventi degli all. A e B; in autorizzazione unica termini ridotti di un terzo (art. 11-quater, solo "
               "con l'impianto interamente nell'area)",
               "verifica di assoggettabilità a VIA solo oltre 12 MW (regionale, D.Lgs. 152/2006 all. IV p. 2 lett. "
               "d-quater) e oltre 25 MW (statale, all. II-bis n. 1 lett. a-bis)"]
        if eccezione_agricola and not agrivoltaico:
            out.append("FV con moduli a terra ammesso anche in zona agricola (art. 11-bis c. 2)")
    return out


def dichiarazione(c: dict, agrivoltaico: bool = False) -> str:
    """Testo per la pagina e la relazione di un criterio pieno «certo» o «da confermare» (decisione V4 del 30/11)."""
    cod = _codice_breve(c["codice"])
    if c.get("livello") == "certa":
        eff = effetti_area_idonea(c.get("eccezione_agricola"), agrivoltaico, False)
        return (f"Il terreno è in area idonea ({cod}) secondo {c['fonte_dati']}. Effetti: " + "; ".join(eff) + ".")
    eff = effetti_area_idonea(c.get("eccezione_agricola"), agrivoltaico, True)
    limiti = c.get("limiti") or []
    controlli = (" Da controllare anche: " + "; ".join(limiti) + ".") if limiti else ""
    return (f"Il terreno risulta in area idonea ({cod}) secondo {c['fonte_dati']}: da confermare con il certificato di "
            "destinazione urbanistica o con la cartografia ufficiale." + controlli + " Se confermata: "
            + "; ".join(eff) + ".")


# ------------------------------------------------------------------------------------- soglie della SAU (10/12/2026)
SAU = QUI / "sau_istat_2020.csv"


def _sau_comuni(percorso: Path | None = None) -> dict[str, float]:
    """{codice ISTAT del comune (2020): SAU in ettari} dal 7° Censimento dell'agricoltura (ISTAT, CC BY 4.0)."""
    p = Path(percorso or SAU)
    if not p.exists():
        return {}
    chiave = (str(p), p.stat().st_mtime_ns)
    if chiave not in _cache:
        d = {}
        for riga in p.read_text(encoding="utf-8").splitlines():
            if riga.startswith("#") or riga.startswith("comune_istat"):
                continue
            k, _, v = riga.partition(",")
            try:
                d[k.strip()] = float(v)
            except ValueError:
                continue
        _cache[chiave] = d
    return _cache[chiave]


def soglie_sau(comune_istat: str, soglie: dict, regione_nome: str | None = None, percorso: Path | None = None) -> str:
    """Testo con le soglie della SAU in ettari per il comune, la provincia e la regione del terreno (regola con
    `soglie_sau = {comune = %, provincia = %, regione_min = %, regione_max = %}`). SAU del censimento 2020 per comune
    (attribuita al comune del centro aziendale), province e regione come somme dei comuni: stime di EuGEnio, il calcolo
    ufficiale lo stabilisce la Regione."""
    sau = _sau_comuni(percorso)
    istat = re.sub(r"\D", "", str(comune_istat or ""))
    if not sau or len(istat) != 6:
        return "SAU del comune non calcolata (codice ISTAT del comune non disponibile)"
    reg = regione_nome or PROVINCIA_REGIONE.get(istat[:3])
    prov = sum(v for k, v in sau.items() if k[:3] == istat[:3])
    tot_reg = sum(v for k, v in sau.items() if PROVINCIA_REGIONE.get(k[:3]) == reg) if reg else 0.0
    parti = []
    if istat in sau and soglie.get("comune"):
        s = sau[istat]
        parti.append(f"comune: SAU {_num(s)} ha, {_num(soglie['comune'], 1)} % = {_num(s * soglie['comune'] / 100)} ha")
    elif soglie.get("comune"):
        parti.append("comune: SAU 2020 non trovata (codice cambiato dopo il censimento?)")
    if prov and soglie.get("provincia"):
        parti.append(f"provincia: SAU {_num(prov)} ha, {_num(soglie['provincia'], 1)} % = "
                     f"{_num(prov * soglie['provincia'] / 100)} ha")
    if tot_reg and soglie.get("regione_max"):
        lo, hi = soglie.get("regione_min"), soglie["regione_max"]
        pct = f"{_num(lo, 1)}–{_num(hi, 1)} %" if lo else f"{_num(hi, 1)} %"
        ha = (f"{_num(tot_reg * lo / 100)}–{_num(tot_reg * hi / 100)} ha" if lo else f"{_num(tot_reg * hi / 100)} ha")
        parti.append(f"regione: SAU {_num(tot_reg)} ha, {pct} = {ha}")
    return ("Soglie stimate con la SAU del censimento ISTAT 2020 (superficie attribuita al comune del centro aziendale; "
            "il calcolo ufficiale lo fissa la Regione): " + "; ".join(parti))


def _limiti(r: dict, esiti: list[dict], ruoli: dict, vicini: dict, zona_agr: str) -> tuple[str, str | None, list[str]]:
    """Controlli aggiuntivi di una regola idonea soddisfatta (`vincoli = [{…}]`, 10/12/2026, L.R. Toscana 35/2026):
    ogni voce ha `ruolo` o `strato`, `entro_m` (o `dentro`), `effetto` («esclude» o «verifica»), `se_manca`
    («verifica», «da_confermare», «nulla»), `solo_agricolo` e `testo`. Restituisce (esclusa, livello massimo, testi):
    esclusa = testo se un elemento che esclude è trovato; livello massimo «dubbia» (verifica aperta) o «da_confermare»."""
    esclusa, massimo, testi = "", None, []
    for v in r.get("vincoli") or []:
        if v.get("solo_agricolo") and zona_agr == "no":
            continue
        cond = {k: v[k] for k in ("ruolo", "strato", "entro_m", "dentro", "tipi") if k in v}
        x = valuta_condizione(esiti, cond, ruoli, vicini)
        trovato = x["copertura"] in ("intera", "parziale")
        manca = x["copertura"] in ("ignota", "non_valutata")
        if trovato and v.get("effetto", "verifica") == "esclude":
            esclusa = esclusa or v["testo"]
        elif trovato:
            massimo = "dubbia"
            testi.append(v["testo"])
        elif manca and v.get("se_manca", "verifica") != "nulla":
            if v.get("se_manca", "verifica") == "verifica":
                massimo = "dubbia"
            elif massimo is None:
                massimo = "da_confermare"
            testi.append(v.get("testo_manca") or f"non controllato: {v['testo']}")
    return esclusa, massimo, testi


# --------------------------------------------------------------------------------------------- classificazione
def classifica(esiti: list[dict], ctx: dict, percorso_regole: Path | None = None,
               percorso_registro: Path | None = None) -> dict:
    """Classificazione del terreno (§ 6 del contratto). Non solleva eccezioni per dati mancanti: li dichiara.
    `ctx["lettura"]` («norma» o «prudente») non cambia l'idoneità. `ctx["sin_idonei"]` (predefinito True): con False la
    regola dei SIN (art. 11-bis c. 1 lett. b; regole con `parametro = "sin_idonei"`) non rende il terreno idoneo."""
    d = carica_regole(percorso_regole)
    ruoli = d.get("ruoli", {})
    vicini = _vicino_registro(percorso_registro)
    registro = _registro_strati(percorso_registro)
    esiti = [e for e in (esiti or []) if isinstance(e, dict)]
    per_id = {}
    for e in esiti:
        per_id.setdefault(e.get("strato"), e)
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
        cond_r = r.get("condizione") or {}
        v = valuta_comuni(cond_r, ctx, d) if cond_r.get("comuni") else valuta_condizione(esiti, cond_r, ruoli, vicini)
        cop = v["copertura"]
        # parametro dell'utente (richiesta di Paolo del 30/11, 21:38): con ctx["sin_idonei"] = False la regola non
        # rende il terreno idoneo e compare solo tra le informazioni
        par = r.get("parametro")
        if par and not ctx.get(par, True):
            if cop in ("intera", "parziale"):
                informazioni.append({"id": r["id"], "codice": r["codice"], "testo": r["testo"],
                                     "misura": _misura(r, v), "stato": r["stato"], "fonte": r["fonte"],
                                     "verificata": r["verificata"], "nota": "esclusa per scelta dell'utente",
                                     "esclusa_utente": True})
                fonti.append({"testo": r["codice"], "url": r["fonte"]})
            continue
        if r["tipo"] == "informa":
            if cop in ("intera", "parziale"):
                misura = _misura(r, v)
                if r.get("soglie_sau"):
                    misura = soglie_sau(ctx.get("comune_istat"), r["soglie_sau"], reg)
                informazioni.append({"id": r["id"], "codice": r["codice"], "testo": r["testo"], "misura": misura,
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
        massimo, limiti = None, []
        if r["tipo"] == "idonea" and cop == "intera" and not (bloccata and bloccata != "?") and r.get("vincoli"):
            escl, massimo, limiti = _limiti(r, esiti, ruoli, vicini, zona_agr)
            if escl:
                bloccata = escl
        sodd = {"intera": True, "nessuna": False}.get(cop)   # parziale, ignota, non_valutata → None
        if bloccata and bloccata != "?":
            sodd, cop = False, "esclusa"
        # fonte dei dati che soddisfano la condizione: ufficiale solo se lo sono tutti gli strati che la toccano
        usati = [per_id[s] for s in v.get("strati", []) if s in per_id]
        if cop == "intera":
            usati = [e for e in usati if e.get("esito") not in ("nessuna", "non_disponibile")] or usati
        ff = [fonte_strato(e, d, registro) for e in usati]
        if cond_r.get("comuni"):                 # elenco ufficiale di comuni (es. decreti del MIMIT), non uno strato
            ff = [(v.get("fonte_comuni") or "elenco ufficiale dei comuni", True)]
        nomi = list(dict.fromkeys(n for n, _u in ff))
        c = {"id": r["id"], "codice": r["codice"], "testo": r["testo"], "tipo": r["tipo"], "soddisfatto": sodd,
             "copertura": cop, "misura": _misura(r, v) if cop != "esclusa" else bloccata,
             "affidabilita": r.get("affidabilita", "alta" if r["tipo"] != "idonea" else "media"),
             "stato": r["stato"], "eccezione_agricola": bool(r.get("eccezione_agricola")),
             "fonte": r["fonte"], "verificata": r["verificata"], "nota": r.get("nota", ""),
             "beni_da_verificare": bloccata == "?",
             "fonte_dati": ", ".join(nomi) or "i dati disponibili", "fonte_ufficiale": bool(ff) and all(u for _n, u in ff),
             "livello": None, "controllo_manuale": r.get("controllo_manuale", ""), "limiti": limiti}
        if r["tipo"] == "idonea" and cop == "intera":
            if c["stato"] != "vigente" or c["beni_da_verificare"] or c["controllo_manuale"] or massimo == "dubbia":
                c["livello"] = "dubbia"
            elif c["affidabilita"] == "alta" and c["fonte_ufficiale"] and massimo is None:
                c["livello"] = "certa"
            else:
                c["livello"] = "da_confermare"
            if c["livello"] in ("certa", "da_confermare"):
                c["dichiarazione"] = dichiarazione(c, agrivolt)
        if r["tipo"] == "verifica":
            c["superata_da"] = list(r.get("superata_da") or [])
            c["ignota_blocca"] = bool(r.get("ignota_blocca", True))
            c["motivo"] = r.get("motivo") or ""
        criteri.append(c)
        if cop in ("intera", "parziale", "esclusa"):
            fonti.append({"testo": r["codice"], "url": r["fonte"]})
            t_com = (d.get("comuni") or {}).get(cond_r.get("comuni")) if cond_r.get("comuni") else None
            if t_com:                            # elenco ufficiale dei comuni usato (es. MIMIT)
                fonti.append({"testo": t_com.get("fonte_nome") or t_com["nome"], "url": t_com["fonte"]})

    # ---------------------------------------------------------------------------------------------- classe
    # Prevalenza (decisione V4 del 30/11/2026): non_idonea > da_verificare > idonea_da_confermare > idonea > ordinaria
    # per i segnali che limitano; fra criteri di area idonea, alternativi tra loro, vince il più solido.
    idonee = [c for c in criteri if c["tipo"] == "idonea"]
    piene = [c for c in idonee if c["copertura"] == "intera"]
    certe = [c for c in piene if c["livello"] == "certa"]
    da_confermare = [c for c in piene if c["livello"] == "da_confermare"]
    ids_certe = {c["id"] for c in certe}
    non_id = [c for c in criteri if c["tipo"] == "non_idonea" and c["copertura"] in ("intera", "parziale")]
    non_id_ignote = [c for c in criteri if c["tipo"] == "non_idonea" and c["copertura"] == "ignota"]
    verifiche = [c for c in criteri if c["tipo"] == "verifica" and not (set(c["superata_da"]) & ids_certe)
                 and (c["copertura"] in ("intera", "parziale") or (c["copertura"] == "ignota" and c["ignota_blocca"]))]
    dubbi = [c for c in idonee if c["copertura"] in ("parziale", "ignota") or c["livello"] == "dubbia"]
    non_valutati = [c for c in criteri if c["copertura"] == "non_valutata"]
    motivi: list[str] = []
    dich = ""
    if non_id:
        classe = "non_idonea"
        motivi.append(f"dentro «{non_id[0]['testo']}»" + (" (in parte)" if non_id[0]["copertura"] == "parziale" else ""))
        if piene:
            motivi.append(f"il terreno sarebbe in area idonea per legge ({_codice_breve(piene[0]['codice'])}), ma il "
                          "progetto tratta i siti Natura 2000 e le aree protette come non idonei (decisioni del 24/11 e "
                          "del 30/11/2026; la non idoneità non è un divieto)")
    elif non_id_ignote or verifiche:
        classe = "da_verificare"
        for c in non_id_ignote[:2]:
            motivi.append(f"non controllato: {c['testo']} (dato non disponibile)")
        for c in verifiche[:2]:
            perche = "dato non disponibile" if c["copertura"] == "ignota" else c["motivo"]
            motivi.append(f"da verificare: {c['testo']}" + (f" ({perche})" if perche else ""))
        for c in (certe + da_confermare)[:1]:
            motivi.append(f"criterio di area idonea soddisfatto ma non decisivo finché le verifiche restano aperte: "
                          f"{c['testo']} ({_codice_breve(c['codice'])}, secondo {c['fonte_dati']})")
    elif certe:
        classe = "idonea"
        motivi.append(f"{certe[0]['testo']} ({certe[0]['codice']})")
        dich = certe[0]["dichiarazione"]
    elif da_confermare:
        classe = "idonea_da_confermare"
        c = da_confermare[0]
        perche = (f"secondo una fonte non ufficiale ({c['fonte_dati']})" if not c["fonte_ufficiale"] else
                  f"da controllare: {c['limiti'][0]}" if c.get("limiti") else
                  "criterio che dipende da destinazione urbanistica o titolarità")
        motivi.append(f"{c['testo']} ({c['codice']}), {perche}")
        dich = c["dichiarazione"]
    elif dubbi:
        classe = "da_verificare"
        for c in dubbi[:3]:
            perche = {"parziale": "solo in parte", "ignota": "dato non disponibile"}.get(c["copertura"])
            if not perche:
                perche = ("norma incerta" if c["stato"] != "vigente" else
                          "beni tutelati non controllati" if c["beni_da_verificare"] else
                          "; ".join([x for x in [c.get("controllo_manuale")] + list(c.get("limiti") or []) if x])
                          or "da verificare")
            motivi.append(f"{c['testo']}: {perche}")
    else:
        classe = "ordinaria"
        motivi.append("nessuna area idonea riconosciuta negli strati disponibili")
    for c in non_valutati:
        if c["tipo"] in ("idonea", "non_idonea", "verifica"):
            avvertenze.append(f"non controllato: {c['testo']} ({c['misura']})")

    # ---------------------------------------------------------------------------------------------- agricolo
    eccezioni = [c for c in piene if c["eccezione_agricola"]]
    ecc_certe = [c for c in eccezioni if c in certe]
    ecc_confermare = [c for c in eccezioni if c in da_confermare]
    ecc_dubbie = [c for c in idonee if c["eccezione_agricola"] and c not in ecc_certe and c not in ecc_confermare
                  and c["copertura"] in ("intera", "parziale", "ignota")]
    if agrivolt:
        fv_terra = "non_pertinente"
    elif zona_agr == "no":
        fv_terra = "ammesso"
    elif ecc_certe:
        fv_terra = "ammesso_eccezione"
    elif cer:
        fv_terra = "ammesso_cer"
    elif ecc_confermare:
        fv_terra = "ammesso_eccezione_da_confermare"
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
        "ammesso_eccezione_da_confermare":
            "il FV a terra sarebbe ammesso anche in zona agricola "
            f"({_codice_breve(ecc_confermare[0]['codice']) if ecc_confermare else ''}, art. 11-bis c. 2) se l'area idonea "
            "fosse confermata con il certificato di destinazione urbanistica o con la cartografia ufficiale",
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
    nota = (f"{NOMI_CLASSE[classe]}: {'; '.join(motivi)}." + (f" {dich}" if dich else "")
            + f" {agricolo['nota'][0].upper() + agricolo['nota'][1:]}. {NOTA_GENERALE}")
    effetti = []
    if classe in ("idonea", "idonea_da_confermare"):
        c0 = (certe or da_confermare)[0]
        effetti = effetti_area_idonea(c0["eccezione_agricola"], agrivolt, classe == "idonea_da_confermare")
    return {"regime": regime, "classe": classe, "classe_testo": NOMI_CLASSE[classe], "criteri": criteri,
            "procedura": proc["codice"], "procedura_dettaglio": proc, "agricolo": agricolo, "nota": nota,
            "motivi": motivi, "dichiarazione": dich, "effetti": effetti, "condizionale": classe == "idonea_da_confermare",
            "regione": reg or "", "informazioni": informazioni, "avvertenze": avvertenze, "fonti": f_uniche,
            "in_evidenza": bool(cer), "versione_regole": d.get("versione", ""), "disponibile": True}


NOMI_CLASSE = {"idonea": "Area idonea", "idonea_da_confermare": "Area idonea da confermare",
               "non_idonea": "Area non idonea", "ordinaria": "Area ordinaria",
               "da_verificare": "Idoneità da verificare"}
CLASSI = ("non_idonea", "da_verificare", "idonea_da_confermare", "idonea", "ordinaria")   # in ordine di prevalenza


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
        if classe in ("da_verificare", "idonea_da_confermare") and p_kw < 12000:
            note.append("se l'area fosse confermata idonea basterebbe la PAS (all. B sez. I lett. b)")
    else:
        codice, rif = "AU statale", "D.Lgs. 190/2024 art. 9, all. C sez. II (oltre 300 MW)"
    if reg == "Emilia-Romagna" and "naz_l1_stabilimenti" in piene and codice == "AU":
        note.append("Emilia-Romagna: soglia della PAS +30 % nelle aree entro 350 m dagli stabilimenti se almeno metà "
                    "dell'energia va in autoconsumo (L.R. 5/2026 art. 10 c. 1)")
    if classe == "idonea":
        note.append("in area idonea il parere paesaggistico è obbligatorio ma non vincolante (art. 11-quater)")
    elif classe == "idonea_da_confermare":
        note.append("se l'area fosse confermata idonea il parere paesaggistico sarebbe obbligatorio ma non vincolante "
                    "(art. 11-quater) e la verifica di assoggettabilità a VIA servirebbe solo oltre 12 MW; finché non è "
                    "confermata si indica la procedura ordinaria")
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
