"""Progetti FV e agrivoltaici in valutazione ambientale (VIA, verifica di assoggettabilità, PAUR, valutazione preliminare)
per comune, e anagrafe degli impianti FER della Puglia (tappa 4 della fase 18, 01/12/2026). Archivi SOLO sul server.

Fonti (ricerca in `ricerche/T4_iter_concorrenza.md`):

* **mase** – portale delle Valutazioni ambientali del MASE (https://va.mite.gov.it; il nome va.mase.gov.it il 01/12/2026
  non risolve): ricerca per tipologia di opera «Fotovoltaici» (38) e «Agrivoltaici» (41), poi la scheda «Info» di ogni
  progetto (`/it-IT/Oggetti/Info/<id>`): regioni, province, comuni, procedure con data di avvio, stato ed esito. Nessuna
  API, nessun CSV, nessuna geometria; nel piè di pagina «Copyright M.A.T.T.M 2017. Tutti i diritti riservati» → **solo
  elaborazioni** (`mostrabile = false`), archivio `progetti_via_mase.sqlite`.
* **er** – banca dati ViaVas della Regione Emilia-Romagna (https://serviziambiente.regione.emilia-romagna.it/viavasweb/):
  ricerca per titolo (POST con il token CSRF della sessione, poi GET della pagina dei risultati, 10 per pagina) e scheda
  di dettaglio (comune, provincia, altre localizzazioni, stato, tipo di procedura, protocollo). Licenza non dichiarata →
  solo elaborazioni, archivio `progetti_via_er.sqlite`.
* **puglia** – anagrafe degli impianti FER della D.G.R. 2122/2012 sul SIT Puglia (servizio ArcGIS
  `Operationals/ImpiantiFERDGR2122/MapServer/2`, «FOTOVOLTAICO – Area Impianti», ~3.700 poligoni con stato della pratica,
  stato dell'impianto, VIA e categoria d'impatto). Licenza non dichiarata (la scheda RNDT su dati.gov.it riporta solo quella del catalogo) → solo elaborazioni,
  archivio `impianti_fer_puglia.sqlite` nel formato § 2 del contratto (serve anche all'IPC del Criterio A).

Formato di `progetti_via_<fonte>.sqlite` (proposta per il contratto, § 2-bis):

    info(chiave, valore)                                  -- come § 2, più `stati` e `licenza`
    progetti(id PK, fonte, codice, titolo, tipologia, potenza_mw, potenza_da, procedura, stato, stato_fonte, esito,
             data_avvio, data_esito, url, comuni, n_comuni)
    progetti_comuni(progetto, istat, comune, quota)       -- quota = 1/n_comuni (la potenza si divide in parti uguali)
    comuni(rid PK, istat UNIQUE, nome, prov, regione, wkb) + comuni_rt (R*Tree): SOLO i comuni con progetti

`stato` normalizzato del progetto (dalla procedura principale più avanzata, vedi `stato_progetto`):
    in_corso · positivo (VIA favorevole, «da non assoggettare», PAUR rilasciato, verifica di ottemperanza) ·
    preliminare (solo valutazione preliminare/scoping, o screening «da assoggettare» senza VIA avviata) ·
    negativo (VIA negativa, archiviata, improcedibile, ritirata) · sconosciuto.
Nessun nome di persona (responsabili del procedimento) e nessun proponente negli archivi: non servono ai conteggi.

    python -m fv_vincoli.progetti_via mase    [--uscita …/progetti_via_mase.sqlite] [--cache DIR] [--pausa 1.5]
    python -m fv_vincoli.progetti_via er      [--uscita …/progetti_via_er.sqlite]   [--cache DIR]
    python -m fv_vincoli.progetti_via puglia  [--uscita …/impianti_fer_puglia.sqlite]
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import html as _html
import http.cookiejar
import json
import logging
import os
import re
import sqlite3
import time
import urllib.parse
import urllib.request
from pathlib import Path

from shapely import wkb as swkb

log = logging.getLogger("fv_vincoli.progetti_via")

AGENTE = "EuGEnio (https://eugenio.statocritico.it) - progetti FV in valutazione ambientale per comune"
DATI = Path(os.environ.get("FV_VINCOLI_DATI", "/srv/energia/dati/fv_vincoli"))
TMP = Path(os.environ.get("FV_VINCOLI_TMP", "/srv/lavoro/fv_vincoli_tmp"))
SEMPLIFICA_GRADI = 0.0005                     # ~50 m, come econnextion: i confini servono solo per le quote

MASE = "https://va.mite.gov.it"
MASE_TIPOLOGIE = {38: "fotovoltaico", 41: "agrivoltaico"}
ER = "https://serviziambiente.regione.emilia-romagna.it/viavasweb"
PUGLIA_FER = ("https://webapps.sit.puglia.it/arcgis/rest/services/Operationals/ImpiantiFERDGR2122/MapServer/2")

STATI = ("in_corso", "positivo", "preliminare", "negativo", "sconosciuto")
NOMI_STATI = {"in_corso": "valutazione in corso", "positivo": "conclusa con esito favorevole",
              "preliminare": "solo fase preliminare", "negativo": "esito negativo, archiviata o ritirata",
              "sconosciuto": "stato non riconosciuto"}

FONTI = {
    "mase": {"id": "progetti_via_mase", "nome": "Progetti FV e agrivoltaici in VIA di competenza statale (MASE)",
             "fonte": "MASE, portale Valutazioni e Autorizzazioni Ambientali", "url": MASE + "/it-IT/Ricerca/Via",
             "licenza": "non dichiarata («Tutti i diritti riservati» nel piè di pagina): solo elaborazioni",
             "attribuzione": "Elaborazione EuGEnio su dati del portale Valutazioni Ambientali del MASE (va.mite.gov.it)",
             "copertura": "nazionale"},
    "er": {"id": "progetti_via_er", "nome": "Progetti FV e agrivoltaici in VIA regionale (Emilia-Romagna, ViaVas)",
           "fonte": "Regione Emilia-Romagna, banca dati ViaVas", "url": ER + "/ricerca",
           "licenza": "non dichiarata: solo elaborazioni",
           "attribuzione": "Elaborazione EuGEnio su dati della banca dati ViaVas della Regione Emilia-Romagna",
           "copertura": "Emilia-Romagna"},
    "puglia": {"id": "impianti_fer_puglia", "nome": "Anagrafe degli impianti FER della Puglia (D.G.R. 2122/2012) – fotovoltaico",
               "fonte": "Regione Puglia, SIT Puglia – anagrafe impianti FER (D.G.R. 2122/2012)", "url": PUGLIA_FER,
               "licenza": "non dichiarata (servizio senza licenza; su dati.gov.it la CC BY 4.0 è quella del catalogo RNDT): solo elaborazioni",
               "attribuzione": "Elaborazione EuGEnio su dati del SIT Puglia (anagrafe FER, D.G.R. 2122/2012)",
               "copertura": "Puglia"},
}


# ------------------------------------------------------------------------------------------------ rete
class Cliente:
    """GET/POST cortesi con cookie, pausa tra le richieste, tentativi con attesa crescente e cache su disco (facoltativa:
    con `cache` le pagine già scaricate non si richiedono)."""

    def __init__(self, pausa: float = 1.5, cache: Path | None = None, tentativi: int = 4):
        self.pausa, self.cache, self.tentativi = pausa, Path(cache) if cache else None, tentativi
        self.ultimo = 0.0
        self.op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        if self.cache:
            self.cache.mkdir(parents=True, exist_ok=True)

    def _file(self, chiave: str) -> Path | None:
        return self.cache / (hashlib.sha1(chiave.encode()).hexdigest() + ".html") if self.cache else None

    def get(self, url: str, dati: dict | None = None, usa_cache: bool = True, referer: str = "") -> str:
        f = self._file(url + ("?" + json.dumps(dati, sort_keys=True) if dati else ""))
        if usa_cache and f is not None and f.exists():
            return f.read_text(encoding="utf-8")
        corpo = urllib.parse.urlencode(dati).encode() if dati is not None else None
        for i in range(self.tentativi):
            attesa = self.pausa - (time.monotonic() - self.ultimo)
            if attesa > 0:
                time.sleep(attesa)
            try:
                req = urllib.request.Request(url, data=corpo, headers={"User-Agent": AGENTE, "Referer": referer or url})
                with self.op.open(req, timeout=120) as r:
                    testo = r.read().decode("utf-8", "replace")
                self.ultimo = time.monotonic()
                if usa_cache and f is not None:
                    f.write_text(testo, encoding="utf-8")
                return testo
            except Exception as e:      # noqa: BLE001
                self.ultimo = time.monotonic()
                if i == self.tentativi - 1:
                    raise
                log.warning("%s: %s, nuovo tentativo", url, e)
                time.sleep(5 * (i + 1))
        raise RuntimeError("irraggiungibile")


# ------------------------------------------------------------------------------------------------ testo
def pulisci(s: str) -> str:
    return re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()


_NUM = r"(\d{1,3}(?:[.\s]\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?)"
_RE_POT = re.compile(_NUM + r"\s*(gw|mw|kw)\s*(?:p|e|ac|dc|el|n|picco)?\b", re.I)
_ESCLUSI = re.compile(r"accumul|bess|storage|batteri|elettroliz|idrogeno|eolic|aerogenerator", re.I)


def _numero(s: str, unita: str = "mw") -> float:
    s = s.replace(" ", "")
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?", s):           # 28.436,92 → 28436.92
        v = float(s.replace(".", "").replace(",", "."))
        if unita == "mw" and v > 2000 and "," not in s:             # «99.792 MW» = 99,792 MW (punto decimale)
            v = float(s)
        return v
    return float(s.replace(",", "."))


def potenza_da_testo(t: str) -> float | None:
    """Potenza in MW dal titolo: la prima potenza che non riguarda accumuli, idrogeno o aerogeneratori (una di queste
    parole nelle 60 lettere prima del numero, senza virgole né «denominato» in mezzo, la esclude, a meno che subito prima
    ci sia «fotovoltaico», «agrivoltaico» o «solare»); kW → MW, GW → MW. None se manca o è fuori scala (0,01–2.000 MW)."""
    t = t or ""
    for m in _RE_POT.finditer(t):
        prima = t[max(0, m.start() - 60):m.start()]
        esc = list(_ESCLUSI.finditer(prima))
        if esc:
            tratto = prima[esc[-1].start():]
            if not re.search(r",|denominat", tratto, re.I) and not re.search(r"fotovolt|agrivolt|agro-?fotovolt|solare",
                                                                             tratto, re.I):
                continue
        u = m.group(2).lower()
        try:
            v = _numero(m.group(1), u)
        except ValueError:
            continue
        mw = v / 1000 if u == "kw" else v * 1000 if u == "gw" else v
        if 0.01 <= mw <= 2000:
            return round(mw, 3)
    return None


def tipologia_da_testo(t: str, predefinita: str = "fotovoltaico") -> str:
    return "agrivoltaico" if re.search(r"agri-?\s?volt|agro-?\s?(?:foto)?volt|agrovolt|agri-?fotovolt", t or "", re.I) \
        else predefinita


def _data_iso(s: str) -> str:
    m = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", s or "")
    return f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}" if m else ""


# ------------------------------------------------------------------------------------------------ stato
PRINCIPALI = re.compile(r"impatto ambientale|assoggettabilit|provvedimento unico|paur|via\b|screening|preliminare|"
                        r"scoping|definizione contenuti|26 ?bis|art\.? ?6", re.I)
PRELIMINARI = re.compile(r"preliminare|scoping|definizione contenuti|definizione livello|26 ?bis|art\.? ?6", re.I)


def stato_procedura(procedura: str, stato: str, esito: str = "") -> str:
    """Una procedura → in_corso | positivo | preliminare | negativo | sconosciuto."""
    p, s, e = (procedura or "").lower(), (stato or "").lower(), (esito or "").lower()
    if re.search(r"archiviat|improcedibil|ritirat|rinunci|decadut|annullat|interrott", s + " " + e):
        return "negativo"
    if re.search(r"negativ|non favorevole|sfavorevole|non compatibil|diniego", e):
        return "negativo"
    if "ottemperanza" in p or "attuazione" in p:
        return "positivo"                                           # c'è già un provvedimento favorevole
    if PRELIMINARI.search(p):
        return "preliminare"                                        # scoping, valutazione preliminare (in corso o chiusa)
    concl = re.search(r"conclus|chius|emess|rilasciat|esitat", s) or bool(e)
    if not concl:
        return "in_corso" if (s or p) else "sconosciuto"
    if re.search(r"da assoggettare|assoggettat[oa] a via|sottopo", e) and not re.search(r"non (?:da )?assoggett", e):
        return "preliminare"                                        # screening: serve la VIA
    if re.search(r"positiv|favorevole|non (?:da )?assoggett|esclus|compatibil|ottemperat|rilasciat|parere", e) or not e:
        return "positivo" if e else "sconosciuto"
    return "sconosciuto"


_ORDINE = {"positivo": 4, "in_corso": 3, "preliminare": 2, "sconosciuto": 1, "negativo": 0}


def stato_progetto(procedure: list[dict]) -> tuple[str, dict | None]:
    """Stato del progetto dalle sue procedure: la più avanzata tra le principali (VIA, verifica, PAUR, preliminare;
    l'ottemperanza conta come «positivo»). Una procedura negativa vale solo se è la più recente delle principali."""
    if not procedure:
        return "sconosciuto", None
    pr = sorted(procedure, key=lambda x: x.get("data_avvio") or "")
    principali = [x for x in pr if PRINCIPALI.search(x.get("procedura") or "") or "ottemperanza" in (x.get("procedura") or "").lower()] or pr
    for x in principali:
        x["stato_norm"] = stato_procedura(x.get("procedura", ""), x.get("stato", ""), x.get("esito", ""))
    ultima = principali[-1]
    if ultima["stato_norm"] == "negativo":
        return "negativo", ultima
    migliore = max(principali, key=lambda x: (_ORDINE[x["stato_norm"]], x.get("data_avvio") or ""))
    return migliore["stato_norm"], migliore


# ------------------------------------------------------------------------------------------------ MASE
def mase_elenco(html_: str) -> tuple[list[dict], int]:
    """Righe di una pagina di ricerca per tipologia → [{id, titolo, ultima_procedura}], numero di pagine."""
    righe = []
    for tr in re.findall(r"<tr>(.*?)</tr>", html_, re.S):
        m = re.search(r"/Oggetti/Info/(\d+)", tr)
        celle = re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)
        if m and len(celle) >= 3:
            righe.append({"id": m.group(1), "titolo": pulisci(celle[0]), "ultima_procedura": pulisci(celle[2])})
    pag = re.search(r"Pagina\s+\d+\s+di\s+(\d+)", html_)
    return righe, int(pag.group(1)) if pag else 1


def mase_info(html_: str) -> dict:
    """Scheda «Info» di un progetto → titolo, tipologia, regioni, province, comuni, procedure."""
    def campo(nome):
        m = re.search(r"<strong>\s*" + nome + r"\s*:?\s*</strong>\s*:?\s*(.*?)</p>", html_, re.S)
        return pulisci(m.group(1)) if m else ""
    out = {"titolo": campo("Progetto"), "opera": campo("Opera"), "tipologia_opera": campo("Tipologia di opera"),
           "regioni": [x.strip() for x in campo("Regioni").split(",") if x.strip()],
           "province": [x.strip() for x in campo("Province").split(",") if x.strip()],
           "comuni": [x.strip() for x in campo("Comuni").split(",") if x.strip()], "procedure": []}
    tab = re.search(r'class="table DatiAmministrativiResTable">(.*?)</table>', html_, re.S)
    if tab:
        blocchi = re.split(r'<tr class="trProcedura">', tab.group(1))[1:]
        for b in blocchi:
            celle = [pulisci(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", b.split("</tr>")[0], re.S)]
            det = {}
            for k, v in re.findall(r'<tr class="datiAmministrativi"[^>]*>\s*<td>(.*?)</td>\s*<td[^>]*>(.*?)</td>', b, re.S):
                det[pulisci(k).rstrip(": ").lower()] = pulisci(v)
            esito = next((v for k, v in det.items() if k.startswith("esito")), "")
            data_esito = next((v for k, v in det.items() if k.startswith("data decreto") or k.startswith("data comunicazione esito")
                               or k.startswith("data provvedimento") or k.startswith("data determina")), "")
            out["procedure"].append({"procedura": celle[0] if celle else "", "codice": celle[2] if len(celle) > 2 else "",
                                     "data_avvio": _data_iso(celle[3] if len(celle) > 3 else ""),
                                     "stato": celle[4] if len(celle) > 4 else det.get("stato procedura", ""),
                                     "esito": esito, "data_esito": _data_iso(data_esito)})
    return out


def scarica_mase(cliente: Cliente, tipologie=MASE_TIPOLOGIE, massimo: int | None = None) -> list[dict]:
    """Tutti i progetti FV e agrivoltaici del portale (elenco per tipologia, poi la scheda di ognuno)."""
    progetti: dict[str, dict] = {}
    for tid, tipo in tipologie.items():
        url = f"{MASE}/it-IT/Ricerca/ViaTipologia?tipologiaID={tid}"
        righe, pagine = mase_elenco(cliente.get(url, usa_cache=False))
        log.info("MASE tipologia %s: %d pagine", tipo, pagine)
        for p in range(2, pagine + 1):
            righe += mase_elenco(cliente.get(f"{url}&pagina={p}", usa_cache=False))[0]
        for r in righe:
            progetti.setdefault(r["id"], {**r, "tipologia_lista": tipo})
    out = []
    for i, (pid, r) in enumerate(sorted(progetti.items(), key=lambda kv: int(kv[0]))):
        if massimo and i >= massimo:
            break
        url = f"{MASE}/it-IT/Oggetti/Info/{pid}"
        try:
            info = mase_info(cliente.get(url))
        except Exception as e:      # noqa: BLE001 - un progetto che non risponde non ferma gli altri
            log.warning("MASE %s: %s", pid, e)
            continue
        titolo = info["titolo"] or r["titolo"]
        if re.search(r"eolic|aerogenerator", titolo, re.I) and not re.search(r"fotovolt|agrivolt|agrovolt|solare", titolo, re.I):
            continue        # eolico finito per errore nelle tipologie FV
        stato, proc = stato_progetto(info["procedure"])
        out.append({"id": f"mase:{pid}", "fonte": "mase", "codice": pid, "titolo": titolo,
                    "tipologia": tipologia_da_testo(titolo, r["tipologia_lista"]) if r["tipologia_lista"] == "fotovoltaico"
                    else "agrivoltaico", "potenza_mw": potenza_da_testo(titolo),
                    "procedura": (proc or {}).get("procedura", r.get("ultima_procedura", "")), "stato": stato,
                    "stato_fonte": (proc or {}).get("stato", ""), "esito": (proc or {}).get("esito", ""),
                    "data_avvio": min((x["data_avvio"] for x in info["procedure"] if x["data_avvio"]), default=""),
                    "data_esito": (proc or {}).get("data_esito", ""), "url": url, "comuni": info["comuni"],
                    "regioni": info["regioni"], "province": info["province"]})
        if (i + 1) % 100 == 0:
            log.info("MASE: %d schede", i + 1)
    return out


# ------------------------------------------------------------------------------------------------ ViaVas ER
def er_elenco(html_: str) -> tuple[list[str], int]:
    ids = list(dict.fromkeys(re.findall(r"/viavasweb/ricerca/dettaglio/(\d+)", html_)))
    pag = [int(x) for x in re.findall(r"onSubmitCercaPaginazione\(\s*(\d+)\s*,", html_)]
    return ids, max(pag) if pag else 1


def _gettoni(html_: str) -> list[str]:
    """Testo della pagina come elenco di pezzi (uno per cella o etichetta), senza i vuoti."""
    t = _html.unescape(re.sub(r"<[^>]+>", "\x00", html_ or ""))
    return [re.sub(r"\s+", " ", x).strip() for x in t.split("\x00") if x.strip()]


def er_dettaglio(html_: str) -> dict:
    """Scheda ViaVas → titolo, stato, procedura, comuni (principale + «Altre localizzazioni»: «prov. X : A, B, prov. Y : C»),
    provincia, data di attivazione, esito (ultima voce della sezione «Decisioni»)."""
    g = _gettoni(html_)

    def dopo(etichetta, n=1):
        try:
            i = g.index(etichetta)
        except ValueError:
            return ""
        return g[i + n] if i + n < len(g) else ""
    etichette = {"Proponente", "Stato", "Tipo Procedura", "Tipologia progetto o piano", "Localizzazione", "Comune",
                 "Provincia/Città Metropolitana", "Altre localizzazioni", "Protocollo di attivazione", "Numero", "Data"}
    val = lambda e: "" if dopo(e) in etichette else dopo(e)          # noqa: E731
    comuni = [val("Comune")] if val("Comune") else []
    altre = val("Altre localizzazioni")
    for parte in re.split(r"prov\.\s*", altre):
        nomi = parte.split(":", 1)[1] if ":" in parte else parte
        comuni += [x.strip() for x in nomi.split(",") if x.strip()]
    esito, data_esito = "", ""
    if "Decisioni" in g and "Documenti Presenti" in g:
        # righe «Tipo decisione | Atto (gg/mm/aaaa - n. - tipo) | Esito | Descrizione»: vale l'esito del provvedimento
        # (di VIA, di screening…), altrimenti l'ultimo; le volture e le proroghe non cambiano l'esito
        sez = g[g.index("Decisioni"):g.index("Documenti Presenti")]
        righe = [(sez[i - 1] if i else "", sez[i], sez[i + 1]) for i in range(len(sez) - 1)
                 if re.match(r"\d{1,2}/\d{1,2}/\d{4}\s*-", sez[i])]
        scelta = [r for r in righe if r[0].lower().startswith("provvedimento")] or \
                 [r for r in righe if not re.search(r"voltura|proroga", r[0], re.I)] or righe
        if scelta:
            esito, data_esito = scelta[-1][2], _data_iso(scelta[-1][1])
    data = ""
    if "Protocollo di attivazione" in g:
        k = g.index("Protocollo di attivazione")
        data = next((_data_iso(x) for x in g[k:k + 6] if _data_iso(x)), "")
    return {"titolo": val("Titolo"), "stato": val("Stato"), "procedura": val("Tipo Procedura"), "esito": esito,
            "data_esito": data_esito,
            "comuni": list(dict.fromkeys(c for c in comuni if c)), "provincia": val("Provincia/Città Metropolitana"),
            "data_avvio": data}


def scarica_er(cliente: Cliente, testi=("voltaic",), massimo: int | None = None) -> list[dict]:
    """Procedure ViaVas il cui titolo contiene «voltaic» (fotovoltaico, agrivoltaico, agrofotovoltaico…)."""
    url = ER + "/ricerca"
    ids: list[str] = []
    for testo in testi:
        pagina = cliente.get(url, usa_cache=False)
        tok = re.search(r'name="_csrf" value="([^"]+)"', pagina)
        campi = {"_csrf": tok.group(1) if tok else "", "TIPOPROCEDURALABEL_HIDDEN": "", "DESC_PROVINCIA": "", "DESC_COMUNE": "",
                 "TITOLODESC": testo, "STATOLABEL_HIDDEN": "", "PROPONENTE": "", "CATEGORIA": "", "NUMEROPROTOCOLLO": "",
                 "PUBBLICAZIONEBURDAL": "", "PUBBLICAZIONEBURAL": ""}
        res = cliente.get(url, campi, usa_cache=False, referer=url)   # POST → 302 → GET dei risultati (urllib)
        nuovi, pagine = er_elenco(res)
        ids += nuovi
        for p in range(2, pagine + 1):
            tok = re.search(r'name="_csrf" value="([^"]+)"', res)
            pag = {**{k: "" for k in campi}, "_csrf": tok.group(1) if tok else "", "PAGINAZIONE": "S", "PAGINA": str(p),
                   "DAL": str((p - 1) * 10 + 1), "AL": str(p * 10), "ORDERBY_CAMPO": "", "ORDERBY_VERSO": "",
                   **{f"PAG_{k}": "" for k in ("TIPOPROCEDURA", "TIPOPROCEDURALABEL_HIDDEN", "DESC_PROVINCIA", "DESC_COMUNE",
                                               "STATO_AGGREGATO_COD", "STATOLABEL_HIDDEN", "CODICEAUTORITACOMPETENTE",
                                               "CODICEAUTORITACOMPETENTELABEL_HIDDEN", "PROPONENTE", "CATEGORIA",
                                               "NUMEROPROTOCOLLO", "PUBBLICAZIONEBURDAL", "PUBBLICAZIONEBURAL")},
                   "PAG_TITOLODESC": testo}      # la paginazione rilegge i campi PAG_* (non quelli della ricerca)
            res = cliente.get(url, pag, usa_cache=False, referer=url)
            ids += er_elenco(res)[0]
    out = []
    for i, pid in enumerate(dict.fromkeys(ids)):
        if massimo and i >= massimo:
            break
        u = f"{ER}/ricerca/dettaglio/{pid}"
        try:
            d = er_dettaglio(cliente.get(u))
        except Exception as e:      # noqa: BLE001
            log.warning("ViaVas %s: %s", pid, e)
            continue
        if re.search(r"ministerial", d["procedura"], re.I):
            continue        # parere regionale su una procedura statale: il progetto è già nell'archivio del MASE
        s = stato_procedura(d["procedura"], d["stato"], d["esito"])
        out.append({"id": f"er:{pid}", "fonte": "er", "codice": pid, "titolo": d["titolo"],
                    "tipologia": tipologia_da_testo(d["titolo"]), "potenza_mw": potenza_da_testo(d["titolo"]),
                    "procedura": d["procedura"], "stato": s, "stato_fonte": d["stato"], "esito": d["esito"],
                    "data_avvio": d["data_avvio"], "data_esito": d["data_esito"], "url": u, "comuni": d["comuni"],
                    "regioni": ["Emilia-Romagna"], "province": [d["provincia"]] if d["provincia"] else []})
    return unisci_procedure(out)


def unisci_procedure(progetti: list[dict]) -> list[dict]:
    """ViaVas elenca le procedure, non i progetti: due procedure con un comune in comune e la stessa potenza (±2 %)
    e lo stesso nome tra virgolette (se c'è) sono lo stesso progetto; resta la procedura più avanzata, con lo stato del
    progetto calcolato come per il MASE."""
    gruppi: list[list[dict]] = []
    for p in sorted(progetti, key=lambda x: x.get("data_avvio") or ""):
        nome = (re.findall(r"[\"“«]([^\"”»]{3,60})[\"”»]", p["titolo"] or "") or [""])[0].lower()
        for g in gruppi:
            q = g[0]
            stessa_pot = p["potenza_mw"] and q["potenza_mw"] and abs(p["potenza_mw"] - q["potenza_mw"]) <= 0.02 * q["potenza_mw"]
            stesso_nome = nome and nome == (re.findall(r"[\"“«]([^\"”»]{3,60})[\"”»]", q["titolo"] or "") or [""])[0].lower()
            if set(p["comuni"]) & set(q["comuni"]) and stessa_pot and (stesso_nome or not nome):
                g.append(p)
                break
        else:
            gruppi.append([p])
    out = []
    for g in gruppi:
        proc = [{"procedura": x["procedura"], "stato": x["stato_fonte"], "esito": x["esito"], "data_avvio": x["data_avvio"],
                 "_p": x} for x in g]
        stato, m = stato_progetto(proc)
        base = dict((m or proc[-1])["_p"])
        base.update(stato=stato, comuni=list(dict.fromkeys(c for x in g for c in x["comuni"])),
                    data_avvio=min((x["data_avvio"] for x in g if x["data_avvio"]), default=""),
                    procedure_unite=len(g))
        out.append(base)
    return out


# ------------------------------------------------------------------------------------------------ anagrafe Puglia
CATEGORIE_PUGLIA = {   # campo IMPATTO dell'anagrafe → categoria del cumulo / della concorrenza
    "REALIZZATO": "realizzato", "CANTIERIZZATO": "autorizzato", "AUTORIZZATO": "autorizzato",
    "VALUTAZIONE AMBIENTALE CONCLUSA": "autorizzato", "IN VALUTAZIONE": "in_valutazione",
    "VALUTAZIONE AMBIENTALE IN CORSO": "in_valutazione", "ANNULLATO": "escluso", "RINUNCIA": "escluso",
}


def categoria_puglia(a: dict) -> str:
    """Categoria di un poligono dell'anagrafe: dal campo IMPATTO, poi dallo stato della pratica e dell'impianto."""
    imp = str(a.get("IMPATTO") or "").strip().upper()
    if imp in CATEGORIE_PUGLIA:
        return CATEGORIE_PUGLIA[imp]
    st, si = str(a.get("STATO_PRATICA_AUTORIZZAZIONE") or "").upper(), str(a.get("STATO_IMPIANTO") or "").upper()
    if st in ("ANNULLATO", "RINUNCIA") or "ANNULL" in imp:
        return "escluso"
    if si == "REALIZZATO":
        return "realizzato"
    if si == "CANTIERIZZATO" or st in ("AUTORIZZATO", "CONCLUSO"):
        return "autorizzato"
    if st == "IN VALUTAZIONE" or "VALUTAZ" in imp:
        return "in_valutazione"
    return "sconosciuto"


def scarica_puglia(get_json=None, pagina: int = 500, pausa: float = 1.0) -> list[dict]:
    """Poligoni FV dell'anagrafe FER (lon/lat) con gli attributi, a pagine (il servizio restituisce al più 1.000)."""
    def _get(url):
        req = urllib.request.Request(url, headers={"User-Agent": AGENTE})
        with urllib.request.urlopen(req, timeout=180) as r:
            return json.load(r)
    get_json = get_json or _get
    out, offset, ultimo = [], 0, -1
    while True:        # a pagine per OBJECTID crescente: il servizio ignora resultOffset (prova del 01/12/2026)
        q = urllib.parse.urlencode({"where": f"OBJECTID > {ultimo}", "outFields": "*", "returnGeometry": "true",
                                    "outSR": "4326", "resultRecordCount": pagina, "orderByFields": "OBJECTID",
                                    "f": "json"})
        d = None
        for i in range(4):
            try:
                d = get_json(f"{PUGLIA_FER}/query?{q}")
                break
            except Exception as e:      # noqa: BLE001 - il SIT chiude a volte la connessione
                log.warning("SIT Puglia offset %d: %s", offset, e)
                time.sleep(5 * (i + 1))
        if d is None:
            raise RuntimeError(f"SIT Puglia: pagina {offset} non scaricata")
        fs = d.get("features") or []
        out += fs
        nuovo = max((int((f.get("attributes") or {}).get("OBJECTID") or -1) for f in fs), default=ultimo)
        if not fs or nuovo <= ultimo or len(out) > 50000:
            break
        ultimo, offset = nuovo, offset + len(fs)
        time.sleep(pausa)
    return out


def _poligono_esri(g: dict):
    """Geometria Esri JSON (rings, lon/lat) → shapely, con i buchi assegnati al loro anello esterno."""
    import shapely
    anelli = [shapely.LinearRing(r) for r in (g or {}).get("rings") or [] if len(r) >= 4]
    if not anelli:
        return None
    esterni = [shapely.Polygon(r) for r in anelli if not r.is_ccw]           # in Esri gli esterni sono orari
    buchi = [shapely.Polygon(r) for r in anelli if r.is_ccw]
    if not esterni:
        esterni, buchi = [shapely.Polygon(r) for r in anelli], []
    poli = []
    for e in esterni:
        dentro = [b for b in buchi if e.contains(b.representative_point())]
        p = e
        for b in dentro:
            p = p.difference(b)
        poli.append(p)
    return shapely.make_valid(shapely.union_all(poli))


def costruisci_puglia(features: list[dict], uscita: Path) -> dict:
    """Archivio § 2 `impianti_fer_puglia.sqlite` (solo elaborazioni): un elemento per poligono, `tipo` = categoria."""
    from .archivio import scrivi_archivio
    from .impianti_fv import in_metri
    elementi, conta = [], {}
    for f in features:
        a = f.get("attributes") or {}
        g = _poligono_esri(f.get("geometry"))
        if g is None or g.is_empty:
            continue
        cat = categoria_puglia(a)
        conta[cat] = conta.get(cat, 0) + 1
        attr = {k.lower(): (None if v in ("****", "ND") else v) for k, v in a.items() if not k.upper().startswith("SHAPE")}
        attr["area_m2"] = round(float(in_metri(g).area), 0)
        attr["categoria"] = cat
        elementi.append((g, str(a.get("ID_AUTOR") or a.get("OBJECTID") or ""), cat, attr))
    f = FONTI["puglia"]
    info = {"id": f["id"], "nome": f["nome"], "fonte": f["fonte"], "url": f["url"], "licenza": f["licenza"],
            "attribuzione": f["attribuzione"], "anno": str(dt.date.today().year), "edizione": dt.date.today().isoformat(),
            "copertura": f["copertura"], "mostrabile": "false", "categorie": json.dumps(conta, ensure_ascii=False),
            "nota": "categorie dal campo IMPATTO dell'anagrafe (realizzato, autorizzato, in valutazione); poligoni dell'area "
                    "d'impianto dichiarata nelle pratiche"}
    n = scrivi_archivio(Path(uscita), info, elementi)
    return {"elementi": n if isinstance(n, int) else len(elementi), "categorie": conta}


# ------------------------------------------------------------------------------------------------ archivio
# comuni soppressi per fusione che le schede citano ancora (nome normalizzato → comune nuovo)
FUSI = {"massa fiscaglia": "fiscaglia", "migliaro": "fiscaglia", "sissa": "sissa trecasali", "trecasali": "sissa trecasali",
        "sorbolo": "sorbolo mezzani", "mezzani": "sorbolo mezzani", "tresigallo": "tresignana", "formignana": "tresignana",
        "san giovanni in persiceto": "san giovanni in persiceto"}


def abbina_comuni(progetti: list[dict], comuni: list[dict]) -> tuple[list[tuple], set, list[str]]:
    """Nomi dei comuni dei progetti → codici ISTAT (con la regione se c'è, poi il solo nome se è unico).
    Ritorna ([(progetto, istat, nome, quota)], istat usati, nomi non abbinati)."""
    from .econnextion import norm
    per_reg, per_nome = {}, {}
    for c in comuni:
        per_reg.setdefault((norm(c["regione_nome"]), norm(c["nome"])), []).append(c["istat"])
        per_nome.setdefault(norm(c["nome"]), []).append(c["istat"])
    righe, usati, mancano = [], set(), set()
    for p in progetti:
        trovati = []
        for nome in p.get("comuni") or []:
            nome = FUSI.get(norm(nome), nome)
            cand = []
            for reg in p.get("regioni") or [""]:
                cand = per_reg.get((norm(reg), norm(nome))) or cand
            cand = cand or per_nome.get(norm(nome)) or []
            if len(cand) == 1:
                trovati.append((cand[0], nome))
            else:
                mancano.add(nome)
        trovati = list(dict.fromkeys(trovati))
        for istat, nome in trovati:
            righe.append((p["id"], istat, nome, round(1 / len(trovati), 6)))
            usati.add(istat)
        p["n_comuni"] = len(trovati)
    return righe, usati, sorted(mancano)


def costruisci(progetti: list[dict], uscita: Path, fonte: str, mappa: Path | None = None) -> dict:
    """Archivio `progetti_via_<fonte>.sqlite` (scrittura sicura: file temporaneo e os.replace)."""
    from .impianti_fv import MAPPA, comuni_mappa
    comuni = comuni_mappa(mappa or MAPPA)
    righe, usati, mancano = abbina_comuni(progetti, comuni)
    uscita = Path(uscita)
    uscita.parent.mkdir(parents=True, exist_ok=True)
    tmp = uscita.with_name(uscita.name + f".tmp{os.getpid()}")
    if tmp.exists():
        tmp.unlink()
    con = sqlite3.connect(tmp)
    try:
        con.executescript("""
            CREATE TABLE info (chiave TEXT PRIMARY KEY, valore TEXT);
            CREATE TABLE progetti (id TEXT PRIMARY KEY, fonte TEXT, codice TEXT, titolo TEXT, tipologia TEXT, potenza_mw REAL,
                                   potenza_da TEXT, procedura TEXT, stato TEXT, stato_fonte TEXT, esito TEXT, data_avvio TEXT,
                                   data_esito TEXT, url TEXT, comuni TEXT, n_comuni INTEGER);
            CREATE TABLE progetti_comuni (progetto TEXT, istat TEXT, comune TEXT, quota REAL);
            CREATE INDEX progetti_comuni_istat ON progetti_comuni (istat);
            CREATE TABLE comuni (rid INTEGER PRIMARY KEY, istat TEXT UNIQUE, nome TEXT, prov TEXT, regione TEXT, wkb BLOB);
            CREATE VIRTUAL TABLE comuni_rt USING rtree(id, minx, maxx, miny, maxy);""")
        con.executemany("INSERT OR REPLACE INTO progetti VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", [
            (p["id"], p["fonte"], p["codice"], p["titolo"], p["tipologia"], p["potenza_mw"],
             "titolo" if p["potenza_mw"] is not None else "", p["procedura"], p["stato"], p["stato_fonte"], p["esito"],
             p["data_avvio"], p["data_esito"], p["url"], json.dumps(p["comuni"], ensure_ascii=False), p.get("n_comuni", 0))
            for p in progetti])
        con.executemany("INSERT INTO progetti_comuni VALUES (?,?,?,?)", righe)
        rid = 0
        for c in comuni:
            if c["istat"] not in usati:
                continue
            rid += 1
            g = c["geom"].simplify(SEMPLIFICA_GRADI, preserve_topology=True)
            x0, y0, x1, y1 = g.bounds
            con.execute("INSERT INTO comuni VALUES (?,?,?,?,?,?)", (rid, c["istat"], c["nome"], c["prov"], c["regione_nome"],
                                                                  swkb.dumps(g)))
            con.execute("INSERT INTO comuni_rt VALUES (?,?,?,?,?)", (rid, x0, x1, y0, y1))
        f = FONTI[fonte]
        conta = {s: sum(1 for p in progetti if p["stato"] == s) for s in STATI}
        info = {"id": f["id"], "nome": f["nome"], "fonte": f["fonte"], "url": f["url"], "licenza": f["licenza"],
                "attribuzione": f["attribuzione"], "anno": str(dt.date.today().year), "edizione": dt.date.today().isoformat(),
                "copertura": f["copertura"], "data_costruzione": dt.datetime.now().isoformat(timespec="seconds"),
                "n_elementi": str(len(progetti)), "versione_formato": "1", "mostrabile": "false",
                "stati": json.dumps(conta, ensure_ascii=False), "senza_potenza": str(sum(1 for p in progetti if p["potenza_mw"] is None)),
                "non_abbinati": json.dumps(mancano, ensure_ascii=False)}
        con.executemany("INSERT INTO info VALUES (?,?)", list(info.items()))
        con.commit()
    finally:
        con.close()
    os.replace(tmp, uscita)
    return {"progetti": len(progetti), "stati": conta, "mw": round(sum(p["potenza_mw"] or 0 for p in progetti), 1),
            "senza_potenza": sum(1 for p in progetti if p["potenza_mw"] is None), "comuni": len(usati),
            "comuni_non_abbinati": mancano[:50], "n_non_abbinati": len(mancano)}


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="python -m fv_vincoli.progetti_via", description=__doc__.split("\n")[0])
    ap.add_argument("fonte", choices=sorted(FONTI))
    ap.add_argument("--uscita", type=Path)
    ap.add_argument("--cache", type=Path, help="cartella delle pagine scaricate (predefinita FV_VINCOLI_TMP/progetti_via/<fonte>)")
    ap.add_argument("--pausa", type=float, default=1.5, help="secondi tra due richieste (predefinita 1,5)")
    ap.add_argument("--massimo", type=int, help="al più N schede (prove)")
    ap.add_argument("--json", type=Path, help="salva anche i progetti letti in un JSON (controllo interno, non pubblicare)")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    uscita = a.uscita or DATI / f"{FONTI[a.fonte]['id']}.sqlite"
    if a.fonte == "puglia":
        r = costruisci_puglia(scarica_puglia(pausa=a.pausa), uscita)
    else:
        cliente = Cliente(a.pausa, a.cache or TMP / "progetti_via" / a.fonte)
        progetti = scarica_mase(cliente, massimo=a.massimo) if a.fonte == "mase" else scarica_er(cliente, massimo=a.massimo)
        if a.json:
            a.json.write_text(json.dumps(progetti, ensure_ascii=False, indent=1), encoding="utf-8")
        r = costruisci(progetti, uscita, a.fonte)
    print(json.dumps(r, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
