"""Produzione per fonte di ogni zona di mercato dalla ENTSO-E Transparency Platform (04/12/2026, token di Paolo).

Terna pubblica la produzione per fonte solo per l'Italia intera; la stessa Terna la trasmette a ENTSO-E per ciascuna
delle sette zone di mercato (documento A75 «Actual Generation per Production Type», processo A16 «Realised», ogni 15
minuti dal dicembre 2024, ogni ora prima). Con questi dati la pagina «Carichi elettrici» mostra le fonti anche per la
zona scelta.

Regole (decisione di Paolo del 20/11/2026 sui dati di Terna, applicata per prudenza: il proprietario primario dei dati
italiani su ENTSO-E è Terna): i dati si usano per le elaborazioni della pagina e **non si scaricano** dal sito; archivio
solo sul server (ENTSOE_DATI), mai nel repository. Il token sta solo nel .env del server (ENTSOE_TOKEN) e non compare
mai nei messaggi d'errore né nel registro.

  scarica(archivio, mesi, token, rifai=False) -> dict
      un file per zona e mese: <archivio>/A75_<ZONA>_<AAAA-MM>.json =
      {"zona", "mese", "scaricato", "righe": [[istante UTC ISO, psrType, MW], …]} (solo la produzione: le serie di
      consumo dei pompaggi, outBiddingZone, sono escluse). Una richiesta per zona e mese, pausa di PAUSA_S secondi
      (il limite di ENTSO-E è 400 richieste al minuto).
  righe_zona(archivio, zona, mese) -> list[(datetime UTC, psrType, MW)]

(10/12/2026, richiesta di Paolo) Flussi fisici tra le zone e alle frontiere (documento A11 «Cross-border physical flows»,
per l'intensità di carbonio del consumo e le frecce della pagina, vedi intensita.py):

  scarica_flussi(archivio, mesi, token, rifai=None) -> dict
      un file per collegamento e mese: <archivio>/A11_<COLLEGAMENTO>_<AAAA-MM>.json =
      {"collegamento", "da", "a", "mese", "scaricato", "coppia": [EIC da, EIC a] o null,
       "righe": [[istante UTC ISO, MW netti da «da» verso «a»], …]}
      Due richieste per collegamento e mese (un verso e l'altro: in_Domain = dove l'energia entra, out_Domain = da dove
      esce). Per i collegamenti con l'estero i codici EIC delle frontiere non sono sicuri (zona o Italia intera): si
      provano le coppie di COLLEGAMENTI nell'ordine e si tiene la prima che ha dati. Un mese che non risponde resta
      senza file e si riprova al giro dopo, senza fermare gli altri (come la A75).
  flussi_collegamento(archivio, collegamento, mese) -> list[(datetime UTC, MW netti)]

  python -m elettricita.entsoe scarica <archivio> --da 2025-11 [--a 2026-12] [--rifai-ultimi 2]   (token in ENTSOE_TOKEN)
  python -m elettricita.entsoe flussi <archivio> --da 2025-11 [--a 2026-12] [--rifai-ultimi 2]
"""
from __future__ import annotations

import argparse
import datetime as dt
import http.client
import json
import logging
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from zoneinfo import ZoneInfo

log = logging.getLogger("elettricita.entsoe")

URL = "https://web-api.tp.entsoe.eu/api"
AGENTE = "EuGEnio (https://eugenio.statocritico.it) - carichi elettrici"
ROMA = ZoneInfo("Europe/Rome")
UTC = dt.timezone.utc
PAUSA_S = 0.5
MAX_FALLITI = 10      # richieste fallite di fila: la ENTSO-E non risponde, si smette (email del worker)
FONTE = ("ENTSO-E Transparency Platform – Actual Generation per Production Type (A75), per zona di mercato; dati "
         "trasmessi da Terna S.p.A.; elaborazione EuGEnio")

# codici EIC delle zone di mercato italiane (configurazione in vigore dal 1° gennaio 2021)
EIC = {
    "NORD": "10Y1001A1001A73I",
    "CNOR": "10Y1001A1001A70O",
    "CSUD": "10Y1001A1001A71M",
    "SUD": "10Y1001A1001A788",
    "CALA": "10Y1001C--00096J",
    "SICI": "10Y1001A1001A75E",
    "SARD": "10Y1001A1001A74G",
}

# psrType di ENTSO-E → voci della pagina (stessi id di carichi.VOCI). B25 (accumuli) resta fuori: finisce nel saldo,
# come pompaggi e accumuli nella serie dell'Italia. I rifiuti (B17) vanno nelle bioenergie come nella produzione
# rinnovabile di Terna.
PSR = {
    "B01": "bio", "B15": "bio", "B17": "bio",
    "B02": "termo", "B03": "termo", "B04": "termo", "B05": "termo", "B06": "termo", "B07": "termo", "B08": "termo",
    "B14": "termo", "B20": "termo",
    "B09": "geo",
    "B10": "idro", "B11": "idro", "B12": "idro", "B13": "idro",
    "B16": "fv",
    "B18": "eol", "B19": "eol",
}
DURATE = {"PT15M": 15, "PT30M": 30, "PT60M": 60, "PT1H": 60}

# (10/12/2026) flussi fisici A11. Codici EIC delle aree vicine (bidding zone o area di controllo della ENTSO-E) e
# dell'Italia intera, usata da alcune frontiere al posto della zona. IT-SACOAC e IT-SACODC sono le due «zone virtuali» dei
# collegamenti con la Corsica (SARCO in corrente alternata, SACOI in continua).
EIC_ESTERI = {
    "IT": "10YIT-GRTN-----B",
    "FR": "10YFR-RTE------C",
    "CH": "10YCH-SWISSGRIDZ",
    "AT": "10YAT-APG------L",
    "SI": "10YSI-ELES-----O",
    "GR": "10YGR-HTSO-----Y",
    "ME": "10YCS-CG-TSO---S",
    "MT": "10Y1001A1001A93C",
    "SACOAC": "10Y1001A1001A885",
    "SACODC": "10Y1001A1001A893",
}
# nodi esteri della pagina e dell'intensità (fattori in fattori_emissione.toml, [esteri]); COR = Corsica (Francia)
ESTERI = {"FR": "Francia", "CH": "Svizzera", "AT": "Austria", "SI": "Slovenia", "GR": "Grecia", "ME": "Montenegro",
          "MT": "Malta", "COR": "Corsica (Francia)"}
# collegamenti: id → (nodo da, nodo a, [coppie di EIC (da, a) da provare nell'ordine]). Il flusso netto scritto è
# positivo da «da» verso «a». Frontiere con l'estero: prima la zona italiana, poi l'Italia intera (come la pubblica la
# ENTSO-E per alcune frontiere: Austria, Montenegro); da controllare dal vivo quale risponde (README della fase 15).
_E, _Z = EIC_ESTERI, EIC
COLLEGAMENTI = {
    "NORD-CNOR": ("NORD", "CNOR", [(_Z["NORD"], _Z["CNOR"])]),
    "CNOR-CSUD": ("CNOR", "CSUD", [(_Z["CNOR"], _Z["CSUD"])]),
    "CSUD-SUD": ("CSUD", "SUD", [(_Z["CSUD"], _Z["SUD"])]),
    "SUD-CALA": ("SUD", "CALA", [(_Z["SUD"], _Z["CALA"])]),
    "CALA-SICI": ("CALA", "SICI", [(_Z["CALA"], _Z["SICI"])]),
    "SARD-CSUD": ("SARD", "CSUD", [(_Z["SARD"], _Z["CSUD"])]),
    "FR-NORD": ("FR", "NORD", [(_E["FR"], _Z["NORD"]), (_E["FR"], _E["IT"])]),
    "CH-NORD": ("CH", "NORD", [(_E["CH"], _Z["NORD"]), (_E["CH"], _E["IT"])]),
    "AT-NORD": ("AT", "NORD", [(_E["AT"], _Z["NORD"]), (_E["AT"], _E["IT"])]),
    "SI-NORD": ("SI", "NORD", [(_E["SI"], _Z["NORD"]), (_E["SI"], _E["IT"])]),
    "GR-SUD": ("GR", "SUD", [(_E["GR"], _Z["SUD"]), (_E["GR"], _E["IT"])]),
    "ME-CSUD": ("ME", "CSUD", [(_E["ME"], _Z["CSUD"]), (_E["ME"], _E["IT"])]),
    "MT-SICI": ("MT", "SICI", [(_E["MT"], _Z["SICI"]), (_E["MT"], _E["IT"])]),
    "COR-SARD-AC": ("COR", "SARD", [(_E["SACOAC"], _Z["SARD"])]),
    "COR-SARD-DC": ("COR", "SARD", [(_E["SACODC"], _Z["SARD"])]),
    "COR-CNOR-DC": ("COR", "CNOR", [(_E["SACODC"], _Z["CNOR"])]),
}
FONTE_FLUSSI = ("ENTSO-E Transparency Platform – Cross-Border Physical Flows (A11), tra le zone di mercato italiane e alle "
                "frontiere; dati trasmessi da Terna S.p.A.; elaborazione EuGEnio")


class ErroreEntsoe(RuntimeError):
    pass


class TokenRifiutato(ErroreEntsoe):
    """401: il token è sbagliato; ferma tutto il giro (le altre richieste fallirebbero allo stesso modo)."""


def _ns(tag: str) -> str:
    return tag.split("}", 1)[-1]


def _figlio(el, nome):
    for c in el:
        if _ns(c.tag) == nome:
            return c
    return None


def _testo(el, *percorso) -> str | None:
    for nome in percorso:
        el = _figlio(el, nome) if el is not None else None
    return el.text.strip() if el is not None and el.text else None


def _istante(s: str) -> dt.datetime:
    return dt.datetime.strptime(s.replace("Z", ""), "%Y-%m-%dT%H:%M").replace(tzinfo=UTC)


def leggi_xml(testo: bytes | str) -> list[tuple[dt.datetime, str, float]]:
    """Righe (istante UTC, psrType, MW) di un GL_MarketDocument A75. Solo le serie di produzione (inBiddingZone);
    curveType A03: le posizioni mancanti ripetono il valore precedente fino alla fine del periodo."""
    radice = ET.fromstring(testo)
    if _ns(radice.tag) == "Acknowledgement_MarketDocument":
        motivo = _testo(radice, "Reason", "text") or ""
        if _testo(radice, "Reason", "code") == "999" or "No matching data" in motivo:
            return []
        raise ErroreEntsoe(f"risposta di ENTSO-E: {motivo[:300]}")
    righe = []
    for ts in radice:
        if _ns(ts.tag) != "TimeSeries":
            continue
        if _figlio(ts, "inBiddingZone_Domain.mRID") is None:   # consumo (pompaggi): fuori
            continue
        psr = _testo(ts, "MktPSRType", "psrType") or ""
        a03 = (_testo(ts, "curveType") or "A01") == "A03"
        for per in ts:
            if _ns(per.tag) != "Period":
                continue
            t0 = _istante(_testo(per, "timeInterval", "start"))
            t1 = _istante(_testo(per, "timeInterval", "end"))
            passo = dt.timedelta(minutes=DURATE.get(_testo(per, "resolution") or "", 60))
            punti = {}
            for p in per:
                if _ns(p.tag) == "Point":
                    punti[int(_testo(p, "position"))] = float(_testo(p, "quantity"))
            n = int((t1 - t0) / passo)
            ultimo = None
            for pos in range(1, n + 1):
                v = punti.get(pos, ultimo if a03 else None)
                if v is not None:
                    righe.append((t0 + (pos - 1) * passo, psr, v))
                    ultimo = v
    return righe


def leggi_flussi_xml(testo: bytes | str) -> list[tuple[dt.datetime, str, str, float]]:
    """(10/12/2026) Righe (istante UTC, EIC in_Domain, EIC out_Domain, MW) di un Publication_MarketDocument A11 (flussi
    fisici: l'energia esce da out_Domain ed entra in in_Domain). Più TimeSeries con periodi separati (i buchi restano
    buchi); curveType A03 come in leggi_xml. «Nessun dato» = []."""
    radice = ET.fromstring(testo)
    if _ns(radice.tag) == "Acknowledgement_MarketDocument":
        motivo = _testo(radice, "Reason", "text") or ""
        if _testo(radice, "Reason", "code") == "999" or "No matching data" in motivo:
            return []
        raise ErroreEntsoe(f"risposta di ENTSO-E: {motivo[:300]}")
    righe = []
    for ts in radice:
        if _ns(ts.tag) != "TimeSeries":
            continue
        dentro, fuori = _testo(ts, "in_Domain.mRID"), _testo(ts, "out_Domain.mRID")
        if not dentro or not fuori:
            continue
        a03 = (_testo(ts, "curveType") or "A01") == "A03"
        for per in ts:
            if _ns(per.tag) != "Period":
                continue
            t0 = _istante(_testo(per, "timeInterval", "start"))
            t1 = _istante(_testo(per, "timeInterval", "end"))
            passo = dt.timedelta(minutes=DURATE.get(_testo(per, "resolution") or "", 60))
            punti = {int(_testo(p, "position")): float(_testo(p, "quantity")) for p in per if _ns(p.tag) == "Point"}
            ultimo = None
            for pos in range(1, int((t1 - t0) / passo) + 1):
                v = punti.get(pos, ultimo if a03 else None)
                if v is not None:
                    righe.append((t0 + (pos - 1) * passo, dentro, fuori, v))
                    ultimo = v
    return righe


def _limiti_mese(anno: int, mese: int) -> tuple[dt.datetime, dt.datetime]:
    a2, m2 = (anno + 1, 1) if mese == 12 else (anno, mese + 1)
    return (dt.datetime(anno, mese, 1, tzinfo=ROMA).astimezone(UTC), dt.datetime(a2, m2, 1, tzinfo=ROMA).astimezone(UTC))


def _richiesta(token: str, q: dict, anno: int, mese: int, cosa: str, lettore, tentativi: int = 3) -> list:
    """Una richiesta all'API per il mese (periodStart/periodEnd aggiunti qui, fino all'ora in corso per il mese in corso),
    con i tentativi per 429 e 5xx. Il token non compare mai nei messaggi d'errore."""
    t0, t1 = _limiti_mese(anno, mese)
    ora = dt.datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
    t1 = min(t1, ora) if t0 < ora else t1
    q = {**q, "periodStart": t0.strftime("%Y%m%d%H%M"), "periodEnd": t1.strftime("%Y%m%d%H%M")}
    url = f"{URL}?{urllib.parse.urlencode(q)}&securityToken={urllib.parse.quote(token)}"
    for k in range(tentativi):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": AGENTE}), timeout=120) as r:
                return lettore(r.read())
        except urllib.error.HTTPError as e:
            corpo = e.read() if hasattr(e, "read") else b""
            if e.code == 400 and corpo:              # «nessun dato» arriva come 400 con un Acknowledgement
                return lettore(corpo)
            if e.code == 401:
                raise TokenRifiutato("token ENTSO-E rifiutato (401): controllare ENTSOE_TOKEN nel .env") from None
            if (e.code == 429 or e.code >= 500) and k + 1 < tentativi:   # anche 599 (05/12/2026, SICI 2022-01)
                time.sleep(30 * (k + 1))
                continue
            raise ErroreEntsoe(f"ENTSO-E ha risposto {e.code} per {cosa} {anno}-{mese:02d}") from None
        except urllib.error.URLError as e:          # il messaggio non contiene l'indirizzo (né il token)
            if k + 1 < tentativi:
                time.sleep(15)
                continue
            raise ErroreEntsoe(f"ENTSO-E non raggiungibile ({e.reason})") from None
        except (TimeoutError, ConnectionError, http.client.HTTPException) as e:
            # (19/12/2026) tempo scaduto durante la lettura, connessione interrotta, risposta troncata: non sono URLError
            # e prima uscivano dal giro con l'email «produzione per zona non scaricata» (06:37 del 19/12). Ora si
            # riprova come per gli altri errori di rete e, se non passa, il mese va fra i «falliti» (si riprova domani).
            if k + 1 < tentativi:
                time.sleep(15)
                continue
            raise ErroreEntsoe(f"ENTSO-E non ha risposto in tempo per {cosa} {anno}-{mese:02d} ({type(e).__name__})") from None
    return []


def scarica_mese(token: str, zona: str, anno: int, mese: int, tentativi: int = 3) -> list:
    return _richiesta(token, {"documentType": "A75", "processType": "A16", "in_Domain": EIC[zona]}, anno, mese, zona,
                      leggi_xml, tentativi)


def scarica_flusso(token: str, dentro: str, fuori: str, anno: int, mese: int, cosa: str = "", tentativi: int = 3) -> list:
    """(10/12/2026) Flusso fisico A11 di un verso: l'energia esce da `fuori` (EIC) ed entra in `dentro` (EIC)."""
    return _richiesta(token, {"documentType": "A11", "in_Domain": dentro, "out_Domain": fuori}, anno, mese,
                      cosa or f"{fuori}>{dentro}", leggi_flussi_xml, tentativi)


def file_mese(archivio: Path, zona: str, am: str) -> Path:
    return Path(archivio) / f"A75_{zona}_{am}.json"


def mesi_presenti(archivio: Path) -> set[str]:
    return {m.group(1) for f in Path(archivio).glob("A75_*_*.json") if (m := re.search(r"_(\d{4}-\d{2})\.json$", f.name))}


def righe_zona(archivio: Path, zona: str, am: str) -> list[tuple[dt.datetime, str, float]]:
    f = file_mese(archivio, zona, am)
    if not f.exists():
        return []
    d = json.loads(f.read_text(encoding="utf-8"))
    return [(dt.datetime.fromisoformat(t.replace("Z", "+00:00")), p, v) for t, p, v in d.get("righe", [])]


def scarica(archivio: Path, mesi: list[tuple[int, int]], token: str, rifai: set[str] | None = None,
            pausa: float = PAUSA_S, massimo: int | None = None) -> dict:
    """Scarica i mesi che mancano (e quelli in `rifai`, per esempio il mese in corso) per tutte le zone. `massimo` =
    numero massimo di richieste in questo giro (il resto al giro dopo)."""
    if not token:
        raise ErroreEntsoe("manca il token ENTSO-E (ENTSOE_TOKEN)")
    archivio = Path(archivio)
    archivio.mkdir(parents=True, exist_ok=True)
    rifai = rifai or set()
    fatti, vuoti, falliti, richieste, di_fila = [], [], [], 0, 0
    for a, m in mesi:
        am = f"{a}-{m:02d}"
        for zona in EIC:
            f = file_mese(archivio, zona, am)
            if f.exists() and am not in rifai:
                continue
            if massimo is not None and richieste >= massimo:
                return {"scaricati": fatti, "vuoti": vuoti, "falliti": falliti, "richieste": richieste, "interrotto": True}
            richieste += 1
            try:
                righe = scarica_mese(token, zona, a, m)
            except TokenRifiutato:
                raise
            except ErroreEntsoe as e:                # (05/12/2026) un mese che non risponde non ferma gli altri:
                falliti.append(f"{zona} {am}: {e}")  # niente file, si riprova al giro dopo
                di_fila += 1
                if di_fila >= MAX_FALLITI:
                    raise ErroreEntsoe(f"{di_fila} richieste fallite di fila; l'ultima: {e}") from None
                time.sleep(pausa)
                continue
            di_fila = 0
            if righe:
                tmp = f.with_suffix(".tmp")
                tmp.write_text(json.dumps({"zona": zona, "mese": am, "scaricato": dt.datetime.now(UTC).isoformat(timespec="seconds"),
                                           "righe": [[t.strftime("%Y-%m-%dT%H:%MZ"), p, round(v, 3)] for t, p, v in righe]},
                                          separators=(",", ":")), encoding="utf-8")
                tmp.replace(f)
                fatti.append(f"{zona} {am}")
            else:
                vuoti.append(f"{zona} {am}")
            time.sleep(pausa)
    return {"scaricati": fatti, "vuoti": vuoti, "falliti": falliti, "richieste": richieste, "interrotto": False}


# ----------------------------------------------------------------------------------------------- flussi A11 (10/12/2026)
def file_flussi(archivio: Path, collegamento: str, am: str) -> Path:
    return Path(archivio) / f"A11_{collegamento}_{am}.json"


def mesi_flussi(archivio: Path) -> set[str]:
    return {m.group(1) for f in Path(archivio).glob("A11_*_*.json") if (m := re.search(r"_(\d{4}-\d{2})\.json$", f.name))}


def flussi_collegamento(archivio: Path, collegamento: str, am: str) -> list[tuple[dt.datetime, float]]:
    """Righe (istante UTC, MW netti da «da» verso «a» del collegamento) dell'archivio; [] se il file manca o è vuoto."""
    f = file_flussi(archivio, collegamento, am)
    if not f.exists():
        return []
    d = json.loads(f.read_text(encoding="utf-8"))
    return [(dt.datetime.fromisoformat(t.replace("Z", "+00:00")), float(v)) for t, v in d.get("righe", [])]


def netti(andata: list, ritorno: list, da: str, a: str) -> list[tuple[dt.datetime, float]]:
    """Flusso netto da `da` verso `a` (EIC) dalle righe dei due versi (leggi_flussi_xml): andata = energia che entra in
    `a` uscendo da `da`, ritorno il contrario. Le righe con domini diversi da quelli chiesti sono scartate; un istante con
    un solo verso vale come se l'altro fosse zero (la ENTSO-E a volte pubblica solo il verso con il flusso)."""
    somma: dict = {}
    for t, dentro, fuori, v in andata:
        if (dentro, fuori) == (a, da):
            somma[t] = somma.get(t, 0.0) + v
    for t, dentro, fuori, v in ritorno:
        if (dentro, fuori) == (da, a):
            somma[t] = somma.get(t, 0.0) - v
    return sorted(somma.items())


def scarica_flussi(archivio: Path, mesi: list[tuple[int, int]], token: str, rifai: set[str] | None = None,
                   pausa: float = PAUSA_S, massimo: int | None = None) -> dict:
    """(10/12/2026) Flussi fisici A11 di tutti i COLLEGAMENTI per i mesi che mancano (e quelli in `rifai`). Per ogni
    collegamento si provano le coppie di EIC nell'ordine (due richieste, un verso e l'altro) e si tiene la prima con dati;
    se nessuna ha dati il mese si scrive vuoto («coppia»: null) tranne che per i mesi in `rifai` (si riprova). Un mese che
    non risponde resta senza file (`falliti`, si riprova al giro dopo) senza fermare gli altri; il giro si ferma solo con
    il token rifiutato o dopo MAX_FALLITI richieste fallite di fila. `massimo` = richieste di questo giro."""
    if not token:
        raise ErroreEntsoe("manca il token ENTSO-E (ENTSOE_TOKEN)")
    archivio = Path(archivio)
    archivio.mkdir(parents=True, exist_ok=True)
    rifai = rifai or set()
    fatti, vuoti, falliti, richieste, di_fila = [], [], [], 0, 0
    for a, m in mesi:
        am = f"{a}-{m:02d}"
        for cid, (nodo_da, nodo_a, coppie) in COLLEGAMENTI.items():
            f = file_flussi(archivio, cid, am)
            if f.exists() and am not in rifai:
                continue
            righe, usata, errore = [], None, None
            for eic_da, eic_a in coppie:
                if massimo is not None and richieste + 2 > massimo:
                    return {"scaricati": fatti, "vuoti": vuoti, "falliti": falliti, "richieste": richieste, "interrotto": True}
                try:
                    richieste += 1
                    andata = scarica_flusso(token, eic_a, eic_da, a, m, f"{cid}")
                    time.sleep(pausa)
                    richieste += 1
                    ritorno = scarica_flusso(token, eic_da, eic_a, a, m, f"{cid}")
                    time.sleep(pausa)
                except TokenRifiutato:
                    raise
                except ErroreEntsoe as e:            # il mese resta senza file: si riprova al giro dopo
                    errore = e
                    di_fila += 1
                    if di_fila >= MAX_FALLITI:
                        raise ErroreEntsoe(f"{di_fila} richieste fallite di fila; l'ultima: {e}") from None
                    time.sleep(pausa)
                    break
                di_fila = 0
                righe = netti(andata, ritorno, eic_da, eic_a)
                if righe:
                    usata = [eic_da, eic_a]
                    break
            if errore is not None:
                falliti.append(f"{cid} {am}: {errore}")
                continue
            if not righe and am in rifai:            # mese recente senza dati: nessun file, si riprova domani
                vuoti.append(f"{cid} {am}")
                continue
            tmp = f.with_suffix(".tmp")
            tmp.write_text(json.dumps({"collegamento": cid, "da": nodo_da, "a": nodo_a, "mese": am,
                                       "scaricato": dt.datetime.now(UTC).isoformat(timespec="seconds"), "coppia": usata,
                                       "righe": [[t.strftime("%Y-%m-%dT%H:%MZ"), round(v, 3)] for t, v in righe]},
                                      separators=(",", ":")), encoding="utf-8")
            tmp.replace(f)
            (fatti if righe else vuoti).append(f"{cid} {am}")
    return {"scaricati": fatti, "vuoti": vuoti, "falliti": falliti, "richieste": richieste, "interrotto": False}


def _mesi_tra(da: str, a: str) -> list[tuple[int, int]]:
    y, m = map(int, da.split("-"))
    y2, m2 = map(int, a.split("-"))
    out = []
    while (y, m) <= (y2, m2):
        out.append((y, m))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def main(argv: list[str] | None = None) -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    p = argparse.ArgumentParser(prog="python -m elettricita.entsoe")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scarica")
    s.add_argument("archivio", type=Path)
    s.add_argument("--da", required=True)
    s.add_argument("--a", default=dt.datetime.now(ROMA).strftime("%Y-%m"))
    s.add_argument("--rifai-ultimi", type=int, default=0)
    fl = sub.add_parser("flussi", help="flussi fisici A11 tra le zone e alle frontiere (10/12/2026)")
    fl.add_argument("archivio", type=Path)
    fl.add_argument("--da", required=True)
    fl.add_argument("--a", default=dt.datetime.now(ROMA).strftime("%Y-%m"))
    fl.add_argument("--rifai-ultimi", type=int, default=0)
    a = p.parse_args(argv)
    mesi = _mesi_tra(a.da, a.a)
    rifai = {f"{y}-{m:02d}" for y, m in mesi[-a.rifai_ultimi:]} if a.rifai_ultimi else set()
    f = scarica if a.cmd == "scarica" else scarica_flussi
    print(json.dumps(f(a.archivio, mesi, os.environ.get("ENTSOE_TOKEN", ""), rifai), ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
