"""Regione Piemonte – SIRI «Derivazioni idriche», uso energetico (20/12/2026).

Scheda RNDT `r_piemon:a95f28fe-3645-4ce2-833e-3c52bd14d845` (Settore Tutela e uso sostenibile delle acque; i dati li
caricano le Province), licenza CC BY 4.0. Il WFS pubblico mostra solo le derivazioni AUTORIZZATE. Tre WFS 2.0 GeoServer
«app-schema» (Complex Feature, EPSG:32632) che danno anche `application/json` (GeoJSON con le proprietà annidate):

* `decsiraogc_derivazioni:Derivazione`: filtro `flgUsoEnergetico='SI'` → 1.052 derivazioni il 20/12/2026 (962 PICCOLA,
  77 GRANDE, 13 «Non definito»); il punto è un **baricentro** sintetico di prese, restituzioni e opere;
* `decsiraogc_operecaptazione:Presa`: le prese vere (4.510 in tutto, 1.361 collegate alle derivazioni energetiche);
* `decsiraogc_derivazioni:Restituzione`: le restituzioni (1.328 in tutto, 983 collegate).
Il legame è nell'elenco `oggettoAssociatoDerivazione` della derivazione (`desTipoOggetto` «Presa» / «Restituzione»,
`idOggetto` = `idPresa` / `idRestituzione`); prese e restituzioni si chiedono per identificativo (`idPresa IN (…)`, a
blocchi). Il 20/12/2026 nessuna presa e nessuna restituzione è condivisa fra due derivazioni energetiche.

Campi usati: `codiceRilievoDeriv` (pratica), `desTipoDeriv`, `desStatoDeriv`, `desAutoritaCompetente` (Provincia),
`portataMaxDeriv`/`portataMedDeriv` (l/s: Fara Novarese 5.120 l/s di media con 451,76 kW; Bognanco 278 l/s e 479 kW),
`dataScadenzaEffettiva`, `usiDerivazione[].datiSpecificiUsoDerivazione.potenzaNmaEner` (potenza nominale media di
concessione, kW, sommata sugli usi energetici), `derivazioniCaptazioni[].denomCidrsupPresa` (corpo idrico della presa),
il comune dell'«Impianto autorizzato» collegato (`comuneStabColl`). Della presa: comune, stato d'esercizio, portate,
tipo di sbarramento; della restituzione: corpo idrico e comune. Il salto non c'è.

**Non si salvano**: il titolare (`titolareDerivazione`: denominazione, codice fiscale, partita IVA, indirizzo),
`denominazioneUso` e `nomeStabColl` (nome dell'impianto: spesso è la ragione sociale e a volte nome e cognome di una
persona, per esempio «CAPPELLI FULVIO»), `denomCaptColl`/`denominazionePresa` (nome della presa, a volte con la ragione
sociale), `localitaRestituzione`, `noteDerivazione`. Per questo i nomi degli elementi si compongono da pratica, corpo
idrico e comune.

Elementi:
* per ogni derivazione una **centrale**: alla (prima) restituzione collegata (`posizione` "restituzione"), altrimenti al
  baricentro della derivazione (`posizione` "baricentro"); `potenza_concessione_kw` (niente `potenza_mw`: è potenza
  di concessione, non installata), `q_media_m3s`, `qmax_m3s`, `corpo_idrico`, `comune`, `provincia`,
  `tipo_derivazione`, `stato_concessione`, `scadenza`;
* una **presa** per ogni presa collegata trovata nello strato delle prese (posizione esatta), `collegato_a` verso valle
  alla centrale; se lo strato non ne dà, nessuna presa inventata;
* le restituzioni in più come elementi `restituzione` collegati alla centrale (verso monte).

Il servizio a volte chiude la connessione: ogni pagina si riprova fino a 4 volte e le pagine già scaricate si tengono in
una cartella accanto al file di destinazione (`<dest>.parti/`), così uno scarico interrotto riprende da dove era.
"""
from __future__ import annotations

import json
import logging
import re
import shutil
import time
import urllib.parse
from collections import Counter, defaultdict
from pathlib import Path

from pyproj import Transformer

from .. import impianti as I

log = logging.getLogger(__name__)

FONTE = "cat_piemonte"
NOME = "Regione Piemonte – SIRI Derivazioni idriche (uso energetico)"
LICENZA = "CC BY 4.0"
ATTRIBUZIONE = ("Regione Piemonte, Sistema Informativo Risorse Idriche (SIRI) – «Derivazioni idriche», prese e "
                "restituzioni (dati delle Province), CC BY 4.0")
SCHEDA = "RNDT r_piemon:a95f28fe-3645-4ce2-833e-3c52bd14d845 (geoportale.piemonte.it)"
BASE = "https://gisserver.territorio.csi.it/geoserver"
URL = f"{BASE}/decsiraogc_derivazioni/wfs"
URL_PRESE = f"{BASE}/decsiraogc_operecaptazione/wfs"
TIPO_DER = "decsiraogc_derivazioni:Derivazione"
TIPO_RES = "decsiraogc_derivazioni:Restituzione"
TIPO_PRE = "decsiraogc_operecaptazione:Presa"
FILTRO = "flgUsoEnergetico='SI'"
PAGINA = 500                         # derivazioni per richiesta (500 ≈ 2 MB, pochi secondi)
BLOCCO_ID = 100                      # identificativi per richiesta di prese e restituzioni
TIMEOUT = 600

# campi tenuti nel file salvato (le liste annidate solo con le chiavi elencate)
CAMPI_DER = ("idDerivazione", "codiceRilievoDeriv", "desTipoDeriv", "desStatoDeriv", "desAutoritaCompetente",
             "portataMaxDeriv", "portataMedDeriv", "dataScadenzaEffettiva", "dataDecorrenzaConcessione", "numPrese",
             "flgUsoEnergetico", "elencoUsiLegge")
CAMPI_USO = ("desTipoUso",)
CAMPI_CAPT = ("idOperaCapt", "denomCidrsupPresa")
CAMPI_OGG = ("idOggetto", "desTipoOggetto", "nomeWFS", "codiceRilCaptColl", "codiceRilRestColl", "comuneStabColl")
CAMPI_PRE = ("idPresa", "codiceRilievoPresa", "desComunePresa", "desProvinciaPresa", "desStatoPresa",
             "desStatoEserPresa", "qMaxDerivPresa", "qMedDerivPresa", "desTipoPresa", "desTipoSbarrPresa", "flgDMVPresa")
CAMPI_RES = ("idRestituzione", "codiceRilievoRestituzione", "denomCidrsupRestituzione", "desComuneRestituzione",
             "desProvinciaRestituzione", "desStatoRestituzione", "desStatoEserRestituzione")
CAMPI_LEGAME = ("idDerivazione", "flgUsoEnergetico")
# campi che non devono mai arrivare negli elementi (né nel file salvato)
VIETATI = ("titolareDerivazione", "denomTitDeriv", "cfTitDeriv", "pivaTitDeriv", "indirizzoTitDeriv", "denominazioneUso",
           "nomeStabColl", "denomCaptColl", "denominazionePresa", "localitaRestituzione", "noteDerivazione")
# riquadro largo del Piemonte (lon_min, lat_min, lon_max, lat_max)
BBOX = (6.6, 44.05, 9.25, 46.47)


# ------------------------------------------------------------------------------------------------- scarico
def _url(base: str, tipo: str, **q) -> str:
    par = {"service": "WFS", "version": "2.0.0", "request": "GetFeature", "typeNames": tipo,
           "outputFormat": "application/json", **{k: str(v) for k, v in q.items()}}
    return base + "?" + urllib.parse.urlencode(par)


def _json(url: str, parti: Path, nome: str, tentativi: int = 4) -> dict:
    """Una pagina del WFS, ripresa dalla cartella delle parti se c'è già; riprova se la connessione cade."""
    f = parti / f"{nome}.json"
    if f.exists():
        try:
            return json.loads(f.read_text(encoding="utf-8"))
        except ValueError:
            f.unlink()
    for t in range(tentativi):
        try:
            d = json.loads(I._apri(url, timeout=TIMEOUT).decode("utf-8"))
            break
        except Exception as e:                          # noqa: BLE001 (rete instabile: si riprova la pagina)
            if t == tentativi - 1:
                raise
            log.warning("cat_piemonte: %s non letta (%s), riprovo", nome, e)
            time.sleep(10 * (t + 1))
    parti.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    return d


def _tieni(d: dict | None, campi) -> dict:
    return {k: (d or {}).get(k) for k in campi}


def _snella_der(p: dict) -> dict:
    out = _tieni(p, CAMPI_DER)
    out["usiDerivazione"] = [
        {**_tieni(u, CAMPI_USO),
         "potenzaNmaEner": ((u or {}).get("datiSpecificiUsoDerivazione") or {}).get("potenzaNmaEner",
                                                                                     (u or {}).get("potenzaNmaEner"))}
        for u in p.get("usiDerivazione") or []]
    out["derivazioniCaptazioni"] = [_tieni(c, CAMPI_CAPT) for c in p.get("derivazioniCaptazioni") or []]
    out["oggettoAssociatoDerivazione"] = [_tieni(o, CAMPI_OGG) for o in p.get("oggettoAssociatoDerivazione") or []]
    return out


def _snella_pre(p: dict) -> dict:
    return {**_tieni(p, CAMPI_PRE), "presaDerivazione": [_tieni(x, CAMPI_LEGAME) for x in p.get("presaDerivazione") or []]}


def _snella_res(p: dict) -> dict:
    return {**_tieni(p, CAMPI_RES),
            "restituzioneDerivazione": [_tieni(x, CAMPI_LEGAME) for x in p.get("restituzioneDerivazione") or []]}


def _id_oggetti(derivazioni: list[dict], tipo: str) -> list[int]:
    ids = {int(o["idOggetto"]) for f in derivazioni for o in f["properties"].get("oggettoAssociatoDerivazione") or []
           if o.get("desTipoOggetto") == tipo and I._num(o.get("idOggetto")) is not None}
    return sorted(ids)


def _per_id(base: str, tipo: str, campo: str, ids: list[int], parti: Path, snella) -> list[dict]:
    out = []
    for i in range(0, len(ids), BLOCCO_ID):
        blocco = ids[i:i + BLOCCO_ID]
        d = _json(_url(base, tipo, CQL_FILTER=f"{campo} IN ({','.join(map(str, blocco))})"), parti,
                  f"{campo}_{blocco[0]}_{blocco[-1]}")
        out += [{"type": "Feature", "geometry": f.get("geometry"), "properties": snella(f.get("properties") or {})}
                for f in d.get("features") or []]
    return out


def scarica(dest: Path) -> Path:
    """Derivazioni energetiche a pagine di 500, poi le loro prese e restituzioni per identificativo; solo i campi utili."""
    dest = Path(dest)
    parti = dest.with_name(dest.name + ".parti")
    der, crs, attese = [], None, None
    while True:
        d = _json(_url(URL, TIPO_DER, CQL_FILTER=FILTRO, sortBy="idDerivazione", count=PAGINA, startIndex=len(der)),
                  parti, f"derivazioni_{len(der)}")
        crs = crs or d.get("crs")
        attese = d.get("numberMatched", d.get("totalFeatures")) if attese is None else attese
        nuove = d.get("features") or []
        der += [{"type": "Feature", "geometry": f.get("geometry"), "properties": _snella_der(f.get("properties") or {})}
                for f in nuove]
        if len(nuove) < PAGINA:
            break
    if not der:
        raise RuntimeError("Piemonte: nessuna derivazione a uso energetico nel WFS SIRI")
    if isinstance(attese, int) and attese != len(der):
        raise RuntimeError(f"Piemonte: {len(der)} derivazioni scaricate su {attese}")
    prese = _per_id(URL_PRESE, TIPO_PRE, "idPresa", _id_oggetti(der, "Presa"), parti, _snella_pre)
    rest = _per_id(URL, TIPO_RES, "idRestituzione", _id_oggetti(der, "Restituzione"), parti, _snella_res)
    out = {"url": URL, "scheda": SCHEDA, "filtro": FILTRO, "crs": crs,
           "derivazioni": {"type": "FeatureCollection", "crs": crs, "features": der},
           "prese": {"type": "FeatureCollection", "crs": crs, "features": prese},
           "restituzioni": {"type": "FeatureCollection", "crs": crs, "features": rest}}
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    shutil.rmtree(parti, ignore_errors=True)
    log.info("cat_piemonte: %d derivazioni, %d prese, %d restituzioni", len(der), len(prese), len(rest))
    return dest


# ------------------------------------------------------------------------------------------------- lettura
def _trasformatore(crs) -> Transformer:
    nome = ((crs or {}).get("properties") or {}).get("name") or "EPSG:32632"
    m = re.search(r"(\d{4,5})$", nome)
    epsg = m.group(1) if m else "32632"
    return Transformer.from_crs("EPSG:4326" if epsg in ("4326", "84") else f"EPSG:{epsg}", "EPSG:4326", always_xy=True)


def _punti(fc: dict | None, campo: str, t_def: Transformer, snella) -> dict[int, tuple[dict, float, float]]:
    fc = fc or {}
    t = _trasformatore(fc.get("crs")) if fc.get("crs") else t_def
    out = {}
    for f in fc.get("features") or []:
        p, g = f.get("properties") or {}, f.get("geometry") or {}
        co = g.get("coordinates") or []
        k = I._num(p.get(campo))
        if g.get("type") != "Point" or len(co) < 2 or k is None:
            continue
        lon, lat = t.transform(float(co[0]), float(co[1]))
        out[int(k)] = (snella(p), lon, lat)
    return out


def _m3s(v) -> float | None:
    x = I._num(v)
    return round(x / 1000.0, 4) if x and x > 0 else None


def _titolo(v) -> str | None:
    s = I._testo(v)
    return s.title() if s and I.norma(s) not in ("non definito", "n d", "") else None


def _corpo(v) -> str | None:
    """Corpo idrico; «Non definito», «N.D.» e «S.N.» (senza nome) → None."""
    s = I._testo(v)
    return s if s and I.norma(s) not in ("non definito", "n d", "s n", "") else None


def _data(v) -> str | None:
    s = I._testo(v)
    return s[:10] if re.match(r"\d{4}-\d{2}-\d{2}", s) else None


def leggi(file: Path) -> list[dict]:
    d = json.loads(Path(file).read_text(encoding="utf-8"))
    t = _trasformatore(d.get("crs") or (d.get("derivazioni") or {}).get("crs"))
    # si rilegge tutto attraverso le funzioni «snella»: anche da un file grezzo i campi vietati non passano
    prese = _punti(d.get("prese"), "idPresa", t, _snella_pre)
    rest = _punti(d.get("restituzioni"), "idRestituzione", t, _snella_res)
    comuni = dict(licenza=LICENZA)
    elementi: dict[str, dict] = {}
    for f in (d.get("derivazioni") or {}).get("features") or []:
        p, g = _snella_der(f.get("properties") or {}), f.get("geometry") or {}
        co = g.get("coordinates") or []
        if I._testo(p.get("flgUsoEnergetico")).upper() not in ("SI", "") or g.get("type") != "Point" or len(co) < 2:
            continue
        lon_b, lat_b = t.transform(float(co[0]), float(co[1]))
        idd = I._num(p.get("idDerivazione"))
        codice = I._pratica(p.get("codiceRilievoDeriv")) or f"ID{int(idd or 0)}"
        oggetti = p.get("oggettoAssociatoDerivazione") or []
        id_pre = [int(o["idOggetto"]) for o in oggetti if o.get("desTipoOggetto") == "Presa" and I._num(o.get("idOggetto")) is not None]
        id_res = sorted(int(o["idOggetto"]) for o in oggetti
                        if o.get("desTipoOggetto") == "Restituzione" and I._num(o.get("idOggetto")) is not None)
        r_trovate = [rest[i] + (i,) for i in id_res if i in rest]
        corpi = {int(c["idOperaCapt"]): _corpo(c.get("denomCidrsupPresa")) for c in p.get("derivazioniCaptazioni") or []
                 if I._num(c.get("idOperaCapt")) is not None}
        corpo = next((c for c in corpi.values() if c), None)
        kw = sum(x for x in (I._num(u.get("potenzaNmaEner")) for u in p.get("usiDerivazione") or []
                             if I.norma(u.get("desTipoUso")) == "energetico") if x and x > 0) or None
        com_imp = next((_titolo(o.get("comuneStabColl")) for o in oggetti
                        if o.get("desTipoOggetto") == "Impianto autorizzato" and _titolo(o.get("comuneStabColl"))), None)
        if r_trovate:
            pr0, lon, lat, _ = r_trovate[0]
            posizione, comune = "restituzione", _titolo(pr0.get("desComuneRestituzione")) or com_imp
        else:
            lon, lat, posizione, comune = lon_b, lat_b, "baricentro", com_imp
        prov = I._testo(p.get("desAutoritaCompetente"))
        idc = f"cen-{int(idd)}" if idd is not None else f"cen-{codice}"
        elementi[idc] = I._elemento(
            FONTE, idc, "centrale", lon, lat,
            f"Derivazione idroelettrica {codice}" + (f" – {corpo}" if corpo else "") + (f" ({comune})" if comune else ""),
            potenza_concessione_kw=round(kw, 2) if kw else None, q_media_m3s=_m3s(p.get("portataMedDeriv")),
            qmax_m3s=_m3s(p.get("portataMaxDeriv")), corpo_idrico=corpo, comune=comune,
            comune_impianto=com_imp if com_imp and com_imp != comune else None,
            provincia=re.sub(r"^(Provincia (di |del |della |dell')?|Città Metropolitana di )", "", prov) or None,
            tipo_derivazione=I._testo(p.get("desTipoDeriv")).lower() if I.norma(p.get("desTipoDeriv")) in ("grande", "piccola") else None,
            stato_concessione=I._testo(p.get("desStatoDeriv")).lower() or None,
            scadenza=_data(p.get("dataScadenzaEffettiva")), usi=I._testo(p.get("elencoUsiLegge")) or None,
            pratica=codice, n_prese=len(id_pre) or None, n_prese_trovate=sum(1 for i in id_pre if i in prese) or None,
            posizione=posizione, tabella=TIPO_DER, **comuni)
        valle, monte = {"verso": "valle", "id": idc}, {"verso": "monte", "id": idc}
        for i in id_pre:
            if i not in prese:
                continue
            pp, lo, la = prese[i]
            k = f"pre-{i}"
            if k in elementi:                           # presa condivisa (oggi non capita): un legame in più
                elementi[k]["attributi"]["collegato_a"].append(valle)
                continue
            fiume = corpi.get(i)
            com = _titolo(pp.get("desComunePresa"))
            elementi[k] = I._elemento(
                FONTE, k, "presa", lo, la,
                f"Presa {codice}" + (f" – {fiume}" if fiume else "") + (f" ({com})" if com else ""),
                collegato_a=[valle], corpo_idrico=fiume, comune=com,
                q_media_m3s=_m3s(pp.get("qMedDerivPresa")), qmax_m3s=_m3s(pp.get("qMaxDerivPresa")),
                stato=I._testo(pp.get("desStatoEserPresa")).lower() if _corpo(pp.get("desStatoEserPresa")) else None,
                stato_concessione=I._testo(pp.get("desStatoPresa")).lower() or None,
                sbarramento=I._testo(pp.get("desTipoSbarrPresa")).lower() if _corpo(pp.get("desTipoSbarrPresa")) else None,
                tipo_presa=I._testo(pp.get("desTipoPresa")) or None, codice=I._testo(pp.get("codiceRilievoPresa")) or None,
                pratica=codice, posizione="esatta", tabella=TIPO_PRE, **comuni)
        for pr, lo, la, i in r_trovate[1:]:
            k = f"res-{i}"
            if k in elementi:
                elementi[k]["attributi"]["collegato_a"].append(monte)
                continue
            elementi[k] = I._elemento(
                FONTE, k, "restituzione", lo, la, f"Restituzione {codice}" + (
                    f" – {_corpo(pr.get('denomCidrsupRestituzione'))}" if _corpo(pr.get("denomCidrsupRestituzione")) else ""),
                collegato_a=[monte], corpo_idrico=_corpo(pr.get("denomCidrsupRestituzione")),
                comune=_titolo(pr.get("desComuneRestituzione")), pratica=codice, posizione="esatta", tabella=TIPO_RES,
                **comuni)
    out = list(elementi.values())
    log.info("cat_piemonte: %s", dict(Counter(e["tipo"] for e in out)))
    return out
