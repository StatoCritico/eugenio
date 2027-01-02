"""Sorveglianza delle norme regionali (02/01/2027, richiesta di Paolo): cerca atti nuovi e li prepara per la pagina.

Fonti, tutte ufficiali: Gazzetta Ufficiale, 3ª serie speciale Regioni (feed, tutte le Regioni, con settimane o mesi di ritardo
sul bollettino); feed del BURERT; pagine regionali, bollettini e banche dati delle leggi già elencati in archivio.json.
Un atto si pubblica solo se ha tipo, numero e data (o anno), è recente, non è già in archivio e riguarda un argomento.
La copertura sulla mappa NON cambia da sola: è una valutazione, si aggiorna in coperture.toml.
Un sito che risponde con una verifica anti-robot conta come non letto: non si aggira.
Solo libreria standard e httpx (già nell'immagine del server).
"""
from __future__ import annotations

import datetime as dt
import html
import json
import logging
import re
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit

log = logging.getLogger(__name__)
AGENTE = "Mozilla/5.0 (compatible; EuGEnio/1.0; +https://eugenio.statocritico.it)"
FEED = [("https://www.gazzettaufficiale.it/rss/S3", None, "Gazzetta Ufficiale, serie Regioni"),
        ("https://bur.regione.emilia-romagna.it/rss.xml", "08", "BURERT")]
RECENTE_GIORNI = 120          # quanto può precedere la data di verifica dell'archivio un atto «nuovo»
RECENTE_GAZZETTA = 400        # la serie Regioni ripubblica con mesi di ritardo
TETTO_BYTE = 4_000_000

# parole dell'argomento, cercate nel testo dell'atto senza accenti e in minuscolo
PAROLE = {
    "efficienza": r"efficien\w+ energetic|prestazion\w+ energetic\w+ (?:degli|nell|in) edil?i|requisiti (?:minimi|energetici)|risparmio energetico|edilizia sostenibile|protocollo itaca|sostenibilita (?:ambientale )?degli edifici|casaclima",
    "ape": r"attestat\w+ di prestazione energetica|certificazion\w+ energetic|certificator\w+ energetic|\bape\b",
    "termici": r"impiant\w+ termic|climatizzazione (?:invernale|estiva)|generatori di calore|\bcriter\b|\bcurit\b|\bcurmit\b|libretto di impianto",
    "emissioni": r"emission\w+ in atmosfera|qualita dell.?aria|inquinamento atmosferico|piano aria|\bpair\b|\bprqa\b|\bpria\b",
    "autorizzazioni": r"(?:autorizza\w+|procedur\w+|procediment\w+|linee guida|regimi amministrativi|disciplina).{0,120}(?:font\w+ (?:energetiche )?rinnovabil|impianti (?:fotovoltaici|eolici|fer))|(?:font\w+ (?:energetiche )?rinnovabil|impianti (?:fotovoltaici|eolici|fer)).{0,120}(?:autorizza|procedur|procediment|linee guida)|190/2024",
    "aree": r"aree (?:non )?idonee|aree e (?:delle )?superfici idonee|superfici e (?:delle )?aree idonee",
    "accelerazione": r"(?:zon|are)\w+ di accelerazione|\bpizat\b|\bprizat\b",
    "cer": r"comunita energetic|comunita di energia|autoconsumo (?:collettivo|diffuso)|autoconsumator",
    "piano": r"pian\w+ energetic|programma (?:regionale )?energia|\bpear\w*\b|\bpeap\b|\bpreac\b|piano clima|strategia energetica",
    "luce": r"inquinamento luminoso|illuminazione (?:esterna|pubblica)|risparmio energetico.{0,40}illuminazione",
}
PAROLE = {k: re.compile(v) for k, v in PAROLE.items()}
# atti su un singolo progetto o una singola persona: non sono norme
SINGOLI = re.compile(r"da realizzar|nel(?:l[ao])? (?:territorio del )?comun[ei] di|potenza (?:nominale|di picco|complessiva|pari)|proponente|"
                     r"\bditta\b|societa .{0,40}(?:s\.?r\.?l|s\.?p\.?a)|\b(?:kwp?|mwp?)\b|graduatori|concors|nomina|incaric|impegno di spesa|liquidazione|"
                     r"avviso pubblico|\bbando\b|manifestazion\w+ di interesse|perfezionamento|diniego|voltura|rinnovo dell.autorizzazione")
STATALI = re.compile(r"\bmase\b|\bmite\b|\bmise\b|minister|cacer")
MESI = {m: i for i, m in enumerate("gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre".split(), 1)}
_M = "|".join(MESI)
_DATA = rf"(?:(?P<g%s>\d{{1,2}})(?:°|º)?\s+(?P<m%s>{_M})\s+(?P<a%s>\d{{4}})|(?P<g2%s>\d{{1,2}})[/.\-](?P<m2%s>\d{{1,2}})[/.\-](?P<a2%s>\d{{4}}))"
_D1, _D2 = _DATA.replace("%s", "x"), _DATA.replace("%s", "y")
_N = r"n(?:\.|°|º|umero|r\.)?\s*(?P<%s>(?:[IVXL]+\s*/\s*)?\d{1,6}(?:[-/]\d{1,6})?)"
_TIPI = [
    ("legge_regionale", r"legge\s+(?:regionale|provinciale|reg\.)|\bl\.?\s?[rp]\.?(?=\s)"),
    ("regolamento_regionale", r"regolamento\s+(?:regionale|provinciale)|\br\.\s?r\.?(?=\s)|decreto\s+del\s+presidente\s+della\s+(?:giunta\s+regionale|giunta|regione|provincia)|\bd\.?\s?p\.?\s?(?:g\.?\s?)?r\.?\s?(?:g\.?)?(?=\s)"),
    ("dgr", r"deliber\w*\s+(?:di|della)\s+giunta(?:\s+(?:regionale|provinciale))?|\bd\.?\s?g\.?\s?[rp]\.?(?:\s?[cv]\.?)?(?=\s)"),
    ("delibera_assemblea_legislativa", r"deliber\w*\s+(?:di|del|dell)\W?\s*(?:consiglio|assemblea)(?:\s+(?:regionale|provinciale|legislativa))?|\bd\.?\s?(?:c\.?\s?r|a\.?\s?l)\.?(?=\s)"),
    ("determinazione_regionale", r"(?:determin\w+|decreto|atto)\s+(?:del\s+)?(?:dirigenzial\w|dirigente|direttore|regionale\s+dirigenziale)(?:\s+(?:generale|unita\s+organizzativa|di\s+settore))?|\bd\.\s?d\.?(?:\s?[gs]\.?|\s?u\.?\s?o\.?)?(?=\s)"),
]
ATTO = [(t, re.compile(rf"(?:{p})[^.;:()]{{0,60}}?(?:{_D1}\s*,?\s*{_N % 'n1'}|{_N % 'n2'}\s*(?:,?\s*(?:del|dd\.?|in data|adottat\w il|approvat\w il)\s*(?:l\W)?{_D2}|\s*(?:/|del(?:l.anno)?\s)\s*(?P<anno>20\d\d)\b))", re.I))
        for t, p in _TIPI]
ESTREMI = {"legge_regionale": "L.R.", "regolamento_regionale": "Regolamento o D.P.G.R.", "dgr": "D.G.R.",
           "delibera_assemblea_legislativa": "Delibera del Consiglio", "determinazione_regionale": "Atto dirigenziale"}
CLASSE = {"legge_provinciale": "legge_regionale", "regolamento_provinciale": "regolamento_regionale"}
BLOCCHI = set("p li tr div td th dt dd h1 h2 h3 h4 h5 h6 article section ul ol table main br".split())
MUTI = {"script", "style", "noscript", "template", "svg", "nav"}
CONTROLLO = re.compile(r"Radware Captcha|perfdrive\.com|cf-challenge|challenge-platform|<title>\s*Just a moment|Request Rejected|_Incapsula_", re.I)


def piano(t: str) -> str:
    """Testo senza accenti, minuscolo, spazi singoli: per cercare le parole."""
    import unicodedata
    return re.sub(r"\s+", " ", "".join(c for c in unicodedata.normalize("NFD", t) if not unicodedata.combining(c))).lower().strip()


class _Pezzi(HTMLParser):
    """Divide la pagina in pezzi di testo (un paragrafo, una voce d'elenco…), ognuno con i suoi collegamenti."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.pezzi, self.testo, self.link, self.a, self.muto = [], [], [], None, []

    def chiudi_pezzo(self):
        t = re.sub(r"\s+", " ", "".join(self.testo)).strip()
        if t:
            self.pezzi.append((t, self.link))
        self.testo, self.link = [], []

    def handle_starttag(self, tag, attrs):
        if tag in MUTI:
            self.muto.append(tag)
        if self.muto:
            return
        if tag in BLOCCHI and self.a is None:
            self.chiudi_pezzo()
        if tag == "a":
            self.a = [dict(attrs).get("href") or "", ""]
        elif self.testo:
            self.testo.append(" " if tag in BLOCCHI else "")

    def handle_endtag(self, tag):
        if self.muto:
            if tag in self.muto:
                del self.muto[len(self.muto) - 1 - self.muto[::-1].index(tag):]
            return
        if tag == "a" and self.a is not None:
            self.link.append((self.a[0], self.a[1].strip()))
            self.a = None
        elif tag in BLOCCHI and self.a is None:
            self.chiudi_pezzo()

    def handle_data(self, d):
        if self.muto:
            return
        self.testo.append(d)
        if self.a is not None:
            self.a[1] += d


def pezzi(testo_html: str) -> list[tuple[str, list[tuple[str, str]]]]:
    p = _Pezzi()
    p.feed(testo_html)
    p.close()
    p.chiudi_pezzo()
    return p.pezzi


def _numero(n: str) -> str:
    """Il numero che distingue l'atto: «29-3386» → 3386, «XII/5360» → 5360, «344/2025» → 344."""
    n = re.sub(r"\s", "", n)
    m = re.fullmatch(r"(\d+)/(?:19|20)\d\d", n)
    return (m.group(1) if m else re.split(r"[-/]", n)[-1]).lstrip("0") or "0"


def atti_nel_testo(t: str) -> list[dict]:
    """Atti regionali citati in un testo: tipo, numero, data (ISO o None), anno, inizio e fine."""
    trovati = []
    for tipo, rx in ATTO:
        for m in rx.finditer(t):
            g = m.groupdict()
            s = "x" if g["n1"] else "y"
            data, anno = None, None
            try:
                if g[f"g{s}"]:
                    data = dt.date(int(g[f"a{s}"]), MESI[g[f"m{s}"].lower()], int(g[f"g{s}"]))
                elif g[f"g2{s}"]:
                    data = dt.date(int(g[f"a2{s}"]), int(g[f"m2{s}"]), int(g[f"g2{s}"]))
            except ValueError:
                continue
            anno = data.year if data else int(g["anno"]) if g["anno"] else None
            if anno:
                trovati.append({"t": tipo, "n": _numero(g["n1"] or g["n2"]), "scritto": re.sub(r"\s", "", g["n1"] or g["n2"]),
                                "data": data.isoformat() if data else None, "anno": anno, "i": m.start(), "f": m.end()})
    return sorted(trovati, key=lambda x: x["i"])


def argomenti(t: str) -> list[str]:
    p = piano(t)
    return [k for k, rx in PAROLE.items() if rx.search(p)]


def chiave(ente: str, a: dict) -> str:
    return f"{ente}-{a['t']}-{a['n']}-{a['anno']}"


def chiavi_archivio(arch: dict) -> set[str]:
    """Chiavi degli atti già in archivio (per ente, tipo, numero e anno; la data cambia fra adozione e pubblicazione)."""
    di_chi = {}
    for arg in arch["argomenti"]:
        for cod, r in arg["regioni"].items():
            for k in r["a"]:
                di_chi.setdefault(k, set()).add(cod)
    out = set()
    for k, x in arch["atti"].items():
        m = re.search(rf"(\d{{1,2}}\s+(?:{_M})\s+)?(\d{{4}}),?\s*n\.\s*([\w/\- ]*\d)", x["e"], re.I)
        if m:
            for cod in di_chi.get(k, ()):
                out.add(f"{cod}-{CLASSE.get(x['t'], x['t'])}-{_numero(m.group(3))}-{m.group(2)}")
    return out


def gia_presente(ente: str, a: dict, note: set[str]) -> bool:
    """Anche con il tipo scritto in modo diverso (un piano approvato con una delibera, una D.D. chiamata decreto)."""
    coda = f"-{a['n']}-{a['anno']}"
    return chiave(ente, a) in note or any(k.startswith(f"{ente}-") and k.endswith(coda) for k in note
                                          if k.split("-")[1] in ("piano_regionale", "circolare", "determinazione_regionale", a["t"]))


def ente_da_titolo(titolo: str, enti: dict) -> str | None:
    p = piano(titolo).replace("-", " ")
    if "bolzano" in p:
        return "BZ"
    if "trento" in p:
        return "TN"
    for cod, e in enti.items():
        if cod not in ("BZ", "TN") and re.search(r"\b" + re.escape(piano(e["nome"]).replace("-", " ").replace("valle d'aosta", "valle d")), p):
            return cod
    return None


def _leggi_feed(corpo: bytes) -> list[tuple[str, str]]:
    """Voci di un feed RSS 1.0 o 2.0: (testo, collegamento)."""
    if b"<!ENTITY" in corpo[:4000]:
        raise ValueError("feed con entità")
    out = []
    for e in ET.fromstring(corpo).iter():
        if e.tag.split("}")[-1] != "item":
            continue
        v = {c.tag.split("}")[-1]: (c.text or "").strip() for c in e}
        corpo_v = re.sub(r"<[^>]+>|\(\d\dR\d+\)", " ", html.unescape(v.get("encoded") or v.get("description") or ""))
        out.append((v.get("title", ""), re.sub(r"\s+", " ", corpo_v).strip(), v.get("link") or v.get("guid") or ""))
    return out


def _pulisci(t: str, n: int = 320) -> str:
    t = re.sub(r"\s+", " ", t).strip(" -–—:;,.\"“”«»")
    t = re.sub(r"\s*\((?:file\s+)?\.?pdf[^)]*\)|\s*\[?\d+([.,]\d+)?\s*[kKmM]b\]?$", "", t)
    return t if len(t) <= n else t[:n].rsplit(" ", 1)[0] + "…"


def _titolo(t: str, a: dict, inizio: int, fine: int) -> str:
    """Il titolo dopo gli estremi; se lì c'è solo un pezzo di frase, la frase intera che cita l'atto."""
    dopo = _pulisci(re.sub(r"^(?:[\s,;:.\-–—]|ad oggetto|avente (?:ad|per) oggetto|recante|concernente|oggetto)+", "", t[a["f"]:fine], flags=re.I))
    if len(dopo) > 15 and (dopo[0].isupper() or dopo[0] in "\"“«"):
        return dopo
    capo = max(t.rfind(". ", inizio, a["i"]) + 2, inizio)
    if capo == inizio and capo and capo < a["i"]:            # finestra tagliata a metà: si riparte dalla parola dopo
        capo = min((t.find(" ", capo) + 1) or a["i"], a["i"])
    frase = _pulisci(t[capo:fine])
    return frase if len(frase) > a["f"] - a["i"] + 15 else ""


def _url(u: str, base: str) -> str | None:
    try:
        u = urljoin(base, u.strip()).replace(" ", "%20")
        s = urlsplit(u)
    except ValueError:
        return None
    return u if s.scheme in ("http", "https") and s.hostname and not re.search(r"[\"'<>\\\s]", u) else None


def voce(ente: str, a: dict, titolo: str, url: str, fonte: str, arg: list[str], oggi: dt.date, nome: str) -> dict:
    sigla = "L.P." if a["t"] == "legge_regionale" and ente in ("TN", "BZ") else ESTREMI[a["t"]]
    quando = dt.date.fromisoformat(a["data"]) if a["data"] else None
    mesi = {v: k for k, v in MESI.items()}
    data = f"{quando.day} {mesi[quando.month]} {quando.year}" if quando else str(a["anno"])
    return {"k": chiave(ente, a), "ente": ente, "arg": arg, "t": a["t"], "e": f"{sigla} {nome} {data}, n. {a['scritto']}",
            "data": a["data"], "anno": a["anno"], "o": _pulisci(titolo), "u": url, "fonte": fonte, "trovato": oggi.isoformat()}


def da_pagina(testo_html: str, url: str, ente: str, nome: str, arg_pagina: list[str], titolo_pagina: str, oggi: dt.date) -> list[dict]:
    """Atti citati in una pagina. L'argomento viene dalle parole del pezzo; se non ce ne sono e la pagina è dedicata a un solo
    argomento, vale quello della pagina."""
    out = {}
    for t, link in pezzi(testo_html):
        if len(t) > 4000:
            continue
        trovati = atti_nel_testo(t)
        for i, a in enumerate(trovati):
            # il titolo dell'atto sta vicino ai suoi estremi: fino all'atto dopo, al più 400 caratteri
            fine = min(trovati[i + 1]["i"] if i + 1 < len(trovati) else len(t), a["f"] + 400)
            intorno = t[max(0, a["i"] - 160):fine] if i == 0 else t[a["i"]:fine]
            if SINGOLI.search(piano(intorno)) or (a["t"] == "determinazione_regionale" and STATALI.search(piano(intorno))):
                continue
            arg = argomenti(intorno) or (arg_pagina if len(arg_pagina) == 1 else [])
            if not arg:
                continue
            suo = next((u for u, s in link if s and (t[a["i"]:a["f"]] in s or s in t[a["i"]:fine])), None)
            v = voce(ente, a, _titolo(t, a, max(0, a["i"] - 160) if i == 0 else a["i"], fine), _url(suo, url) if suo else url, titolo_pagina, arg, oggi, nome)
            v["u"] = v["u"] or url
            out.setdefault(v["k"], v)
    return list(out.values())


def da_feed(corpo: bytes, cod: str | None, fonte: str, enti: dict, oggi: dt.date, base: str) -> list[dict]:
    out = {}
    for titolo, testo, link in _leggi_feed(corpo):
        ente = cod or ente_da_titolo(titolo, enti)
        tutto = f"{titolo} {testo}"
        if not ente or SINGOLI.search(piano(tutto)):
            continue
        estremi = atti_nel_testo(titolo + " ")
        arg = argomenti(testo or titolo)
        u = _url(re.sub(r"^http://www\.gazzettaufficiale", "https://www.gazzettaufficiale", link), base)
        if estremi and arg and u:
            v = voce(ente, estremi[0], testo or titolo, u, fonte, arg, oggi, enti[ente]["nome"])
            out.setdefault(v["k"], v)
    return list(out.values())


def fonti(arch: dict) -> list[dict]:
    """Pagine da leggere, dall'archivio pubblicato: pagine regionali per argomento, bollettino e banca dati delle leggi."""
    f: dict[str, dict] = {}
    for a in arch["argomenti"]:
        for cod, r in a["regioni"].items():
            for nome, u in r.get("p", []):
                x = f.setdefault(u, {"u": u, "ente": cod, "nome": nome, "arg": []})
                x["arg"].append(a["id"])
    for cod, e in arch["enti"].items():
        for campo, nome in (("bur", "Bollettino ufficiale"), ("leggi", "Banca dati delle leggi")):
            if e.get(campo):
                f.setdefault(e[campo], {"u": e[campo], "ente": cod, "nome": nome, "arg": []})
    return list(f.values())


def _scarica(client, u: str) -> tuple[bytes, str]:
    with client.stream("GET", u) as r:
        r.raise_for_status()
        if "pdf" in r.headers.get("content-type", ""):
            raise ValueError("PDF")
        corpo = b""
        for b in r.iter_bytes():
            corpo += b
            if len(corpo) > TETTO_BYTE:
                raise ValueError("pagina troppo grande")
        testo = corpo.decode(r.encoding or "utf-8", "replace")
    if CONTROLLO.search(testo[:20000]) or "perfdrive.com" in str(r.url):
        raise ValueError("verifica anti-robot")
    return corpo, testo


def recente(a: dict, verificato: dt.date, oggi: dt.date, vista_prima: bool, giorni: int = RECENTE_GIORNI) -> bool:
    """Nuovo = con data vicina o successiva all'ultima verifica dell'archivio e non nel futuro. Con il solo anno: dell'anno in
    corso, e solo se alla prima lettura della pagina non c'era."""
    if a["data"]:
        d = dt.date.fromisoformat(a["data"])
        return verificato - dt.timedelta(days=giorni) <= d <= oggi + dt.timedelta(days=1)
    return not vista_prima and verificato.year <= a["anno"] <= oggi.year


def giro(arch: dict, stato: dict, oggi: dt.date, client, pausa: float = 1.0) -> dict:
    """Un giro completo. `stato` (modificato sul posto): voci pubblicate, voci nascoste, chiavi viste per fonte, letture."""
    verificato = dt.datetime.strptime(arch["verificato"], "%d/%m/%Y").date()
    note = chiavi_archivio(arch)
    voci, viste, letture = stato.setdefault("voci", {}), stato.setdefault("viste", {}), stato.setdefault("letture", {})
    nascoste = set(stato.setdefault("nascoste", []))
    elenco = [{"u": u, "ente": c, "nome": n, "arg": [], "feed": True} for u, c, n in FEED] + fonti(arch)
    per_sito: dict[str, list] = {}
    for f in elenco:
        per_sito.setdefault(urlsplit(f["u"]).hostname or "", []).append(f)

    def sito(lista):
        esiti = []
        for i, f in enumerate(lista):
            if i:
                time.sleep(pausa)
            try:
                corpo, testo = _scarica(client, f["u"])
                v = da_feed(corpo, f["ente"], f["nome"], arch["enti"], oggi, f["u"]) if f.get("feed") else \
                    da_pagina(testo, f["u"], f["ente"], arch["enti"][f["ente"]]["nome"], f["arg"], f["nome"], oggi)
                esiti.append((f, v, None))
            except Exception as e:                    # una fonte che non va non ferma le altre
                esiti.append((f, [], f"{type(e).__name__}: {e}"[:160]))
        return esiti

    with ThreadPoolExecutor(8) as p:
        esiti = [x for lista in p.map(sito, per_sito.values()) for x in lista]
    nuove, errori = [], {}
    for f, trovate, errore in esiti:
        x = letture.setdefault(f["u"], {})
        if errore:
            errori[f["u"]] = x["errore"] = errore
            continue
        x.pop("errore", None)
        x["ok"] = oggi.isoformat()
        prima = f["u"] not in viste
        gia = set(viste.get(f["u"], []))
        for v in trovate:
            k = v["k"]
            a = {"t": v["t"], "n": k.rsplit("-", 2)[1], "anno": v["anno"], "data": v["data"]}
            if k in voci or k in nascoste or gia_presente(v["ente"], a, note) or any(
                    o["ente"] == v["ente"] and o["k"].rsplit("-", 2)[1:] == k.rsplit("-", 2)[1:] and o["data"] == v["data"] for o in voci.values()):
                continue
            if recente(a, verificato, oggi, prima or k in gia, RECENTE_GAZZETTA if "gazzettaufficiale" in f["u"] else RECENTE_GIORNI):
                voci[k] = v
                nuove.append(v)
        viste[f["u"]] = sorted(gia | {v["k"] for v in trovate})
    # una voce entrata nell'archivio controllato, o nascosta, non serve più fra le novità
    for k in [k for k, v in voci.items() if k in nascoste or gia_presente(v["ente"], {"t": v["t"], "n": k.rsplit("-", 2)[1], "anno": v["anno"]}, note)]:
        voci.pop(k)
    nuove = [v for v in nuove if v["k"] in voci]
    stato["ultimo"] = oggi.isoformat()
    return {"fonti": len(elenco), "lette": len(elenco) - len(errori), "nuove": nuove, "errori": errori}


def indice(stato: dict, esito: dict) -> dict:
    """Il file che legge la pagina: solo campi pubblici, le voci più recenti prima."""
    voci = sorted(stato["voci"].values(), key=lambda v: (v["trovato"], v["data"] or str(v["anno"])), reverse=True)
    return {"controllato": stato["ultimo"], "fonti": esito["fonti"], "lette": esito["lette"], "voci": voci}


def scrivi(p: Path, d: dict) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    tmp.replace(p)
