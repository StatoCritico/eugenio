"""Arricchimento degli edifici per le analisi energetiche: categoria del DPR 412/93, epoca e piani, ciascuno con fonte,
licenza e fiducia (31/12/2026). Mappature e pesi in `fonti/arricchimento.toml`.

Solo libreria standard: funzioni pure su dizionari, usabili dall'api e dai comandi per provincia. Il modulo NON scrive nei
GeoPackage e non tocca la rotta; l'innesto è descritto nel rapporto. Le licenze restano separate: ogni valore porta la
sua, `per_licenza` divide le testimonianze da salvare in archivi diversi e la fusione si fa al momento della risposta.

Testimonianza: {"fonte", "categoria", "fiducia", "licenza", "valore"}. Regola quando le fonti si contraddicono
(`fondi_uso`): utente, poi catasto dell'utente; poi le fonti che dicono un uso specifico battono il «residenziale»
predefinito; fra usi specifici diversi vince la fiducia più alta. Il disaccordo abbassa la fiducia e resta scritto.
"""
from __future__ import annotations

import re
import tomllib
from pathlib import Path

FILE_REGOLE = Path(__file__).resolve().parent.parent / "fonti" / "arricchimento.toml"
_regole: dict = {}
LICENZE = {"utente": "dato dell'utente", "catasto": "dato dell'utente", "dbtr": "CC BY 4.0", "dbsn": "ODbL 1.0",
           "osm": "ODbL 1.0", "overture": "ODbL 1.0", "istat21": "CC BY 4.0"}
# fonti con la stessa origine: contano una volta sola negli accordi (il DBSN in Emilia-Romagna viene dal DBTR)
ORIGINE = {"dbtr": "db_topografico", "dbsn": "db_topografico", "osm": "osm", "overture": "osm"}


def regole(file: Path | None = None) -> dict:
    f = Path(file or FILE_REGOLE)
    if str(f) not in _regole:
        _regole[str(f)] = tomllib.loads(f.read_text(encoding="utf-8"))
    return _regole[str(f)]


def _prefisso(cod: str, mappa: dict, passo: int = 2) -> str | None:
    """Voce del prefisso più lungo («030102» → «030102», «0301», «03»)."""
    for n in range(len(cod), 0, -passo):
        if cod[:n] in mappa:
            return mappa[cod[:n]]
    return None


def codice_dbtr(v) -> str | None:
    """CT_USO del DBTR (101, 30102, 5…) → codice a coppie di cifre («0101», «030102», «05»)."""
    s = re.sub(r"\.0+$", "", str(v if v is not None else "").strip())
    return (s.zfill(len(s) + len(s) % 2) if s.isdigit() else None)


def testimonianza(fonte: str, categoria: str | None, valore, R: dict | None = None) -> dict | None:
    if not categoria:
        return None
    R = R or regole()
    f = R["fiducia"][fonte]
    return {"fonte": fonte, "categoria": categoria, "fiducia": float(f.get(categoria, f["base"])),
            "licenza": LICENZE[fonte], "valore": str(valore)}


def uso_dbsn(edi_uso, edi_ty=None, R: dict | None = None) -> dict | None:
    R = R or regole()
    u, t = str(edi_uso or "").strip(), str(edi_ty or "").strip()
    return testimonianza("dbsn", R["dbsn_tipo"].get(t) or _prefisso(u, R["dbsn_uso"]), f"edifc_uso {u}, edifc_ty {t}", R)


def uso_dbtr(ct_uso, R: dict | None = None) -> dict | None:
    R = R or regole()
    c = codice_dbtr(ct_uso)
    return testimonianza("dbtr", _prefisso(c, R["dbtr_uso"]) if c else None, f"CT_USO {c}", R)


def uso_osm(tag: dict, R: dict | None = None) -> dict | None:
    """Tag dell'edificio OSM. Un'attività in un edificio dichiarato residenziale è un uso misto: vedi `uso_misto`."""
    R = R or regole()
    m = R["osm"]
    b = str(tag.get("building") or "").lower()
    cb = m["building"].get(b)
    if cb == "E.1(1)" and b not in ("dormitory", "monastery"):
        return testimonianza("osm", cb, f"building={b}", R)
    for k in ("amenity", "tourism", "leisure"):
        c = m[k].get(str(tag.get(k) or "").lower())
        if c:
            return testimonianza("osm", c, f"{k}={tag[k]}", R)
    if tag.get("shop") and tag["shop"] not in ("no", "vacant"):
        return testimonianza("osm", "E.5", f"shop={tag['shop']}", R)
    if tag.get("office"):
        return testimonianza("osm", "E.2", f"office={tag['office']}", R)
    return testimonianza("osm", cb, f"building={b}", R)


def uso_overture(subtype=None, classe=None, R: dict | None = None) -> dict | None:
    R = R or regole()
    c = R["osm"]["building"].get(str(classe or "").lower()) or R["overture_subtype"].get(str(subtype or "").lower())
    return testimonianza("overture", c, f"{subtype}/{classe}", R)


def uso_istat21(cod_tipo_s, R: dict | None = None) -> dict | None:
    R = R or regole()
    c = codice = re.sub(r"\.0+$", "", str(cod_tipo_s if cod_tipo_s is not None else "").strip())
    return testimonianza("istat21", R["istat21_tipo"].get(c), f"COD_TIPO_S {codice}", R)


def uso_catasto(categoria, R: dict | None = None) -> dict | None:
    """Categoria catastale («A/2», «a03», «C/1») data dall'utente."""
    R = R or regole()
    m = re.match(r"^\s*([A-Fa-f])\s*/?\s*0*(\d{1,2})\b", str(categoria or ""))
    if not m:
        return None
    k = f"{m[1].upper()}/{int(m[2])}"
    return testimonianza("catasto", R["catasto"].get(k) or R["catasto"].get(m[1].upper()), k, R)


def fondi_uso(prove: list[dict | None], area=None, R: dict | None = None) -> dict:
    """Una categoria sola dalle testimonianze, con fiducia, fonte, licenze usate e contraddizioni."""
    R = R or regole()
    p = [x for x in prove if x]
    vuoto = {"categoria": None, "gruppo": None, "fiducia": 0.0, "fonte": None, "licenze": [], "contraddizioni": [],
             "predefinito": False}
    if not p:
        return vuoto
    rg = R["regole"]
    pre = rg["predefinito"]
    prioritarie = [x for x in p if x["fonte"] in ("utente", "catasto")]

    def ordine(x):
        debole = x["fonte"] == "istat21"
        generico = x["categoria"] == pre and x["fonte"] in ("dbsn", "dbtr")
        return (x["fonte"] == "utente", x["fonte"] == "catasto", not debole and not generico, not debole, x["fiducia"], x["fonte"])
    s = max(prioritarie or p, key=ordine)
    fid = s["fiducia"]
    contro = [x for x in p if x["categoria"] != s["categoria"]]
    if s["fonte"] not in ("utente", "catasto"):
        orig = {ORIGINE.get(s["fonte"], s["fonte"])}
        for x in p:
            o = ORIGINE.get(x["fonte"], x["fonte"])
            if x["categoria"] == s["categoria"] and o not in orig:
                orig.add(o)
                fid += rg["accordo"]
        # il valore predefinito delle basi topografiche e il tipo della sezione non sono vere contraddizioni
        if any(x["fonte"] != "istat21" and not (x["categoria"] == pre and x["fonte"] in ("dbsn", "dbtr")) for x in contro):
            fid -= rg["disaccordo"]
        fid = min(max(fid, 0.05), 0.95)
    generico = s["categoria"] == pre and s["fonte"] in ("dbsn", "dbtr")
    nota = None
    if generico and area is not None and float(area) < rg["area_isolato_nr"]:
        nota = "piccola sagoma senza altre conferme: probabile pertinenza non riscaldata"
        fid = min(fid, 0.4)
    return {"categoria": s["categoria"], "gruppo": R["categorie"][s["categoria"]]["gruppo"], "fiducia": round(fid, 2),
            "fonte": f"{s['fonte']}: {s['valore']}", "licenze": sorted({x["licenza"] for x in p}),
            "contraddizioni": [f"{x['fonte']}: {x['categoria']} ({x['valore']})" for x in contro],
            "predefinito": generico, **({"nota": nota} if nota else {})}


def uso_misto(principale: str | None, quote: dict | None = None, attivita_al_piede: str | None = None, piani=None,
              R: dict | None = None) -> list[dict]:
    """Parti di un edificio a uso misto (il DPR 412/93, art. 3 c. 2, le considera separatamente).
    `quote`: {categoria: quota del volume} da visure o anagrafe; altrimenti, con un'attività nota in un residenziale di
    almeno due piani, il piano terra va all'attività (ipotesi dichiarata); altrimenti una parte sola."""
    if quote:
        q = {k: float(v) for k, v in quote.items() if float(v) > 0}
        t = sum(q.values())
        if t > 0:
            return [{"categoria": k, "quota": round(v / t, 3), "ipotesi": False}
                    for k, v in sorted(q.items(), key=lambda kv: (-kv[1], kv[0]))]
    if not principale:
        return []
    n = int(piani) if piani else 0
    if attivita_al_piede and attivita_al_piede != principale and principale.startswith("E.1(1") and n >= 2:
        return [{"categoria": principale, "quota": round(1 - 1 / n, 3), "ipotesi": True},
                {"categoria": attivita_al_piede, "quota": round(1 / n, 3), "ipotesi": True}]
    return [{"categoria": principale, "quota": 1.0, "ipotesi": not bool(quote)}]


def epoca(conteggi: dict | None, anno=None, fonte_anno: str | None = None, licenza_anno: str | None = None,
          R: dict | None = None) -> dict:
    """Epoca di costruzione: anno dell'edificio se noto, altrimenti la classe più frequente fra gli edifici residenziali
    della sezione ISTAT 2011 ({E8: n, … E16: n}); fiducia = quota di quella classe (probabilità, non certezza)."""
    R = R or regole()
    e = R["epoca"]
    m = re.match(r"^\s*(\d{4})", str(anno or ""))
    if m and 1000 <= int(m[1]) <= 2100:
        a = int(m[1])
        return {"da": a, "a": a, "classe": str(a), "fiducia": 0.8, "fonte": fonte_anno or "anno dell'edificio",
                "licenza": licenza_anno, "livello": "edificio", "probabilita": None}
    c = [(k, da, a, int((conteggi or {}).get(k) or 0)) for k, da, a in e["classi"]]
    tot = sum(x[3] for x in c)
    if tot < e["minimo_edifici"]:
        return {"da": None, "a": None, "classe": None, "fiducia": 0.0, "fonte": None, "licenza": None, "livello": None,
                "probabilita": None}
    k = max(c, key=lambda x: x[3])
    nome = f"prima del {k[2] + 1}" if not k[1] else f"{k[1]}–{k[2]}" if k[0] != "E16" else "dopo il 2005"
    return {"da": k[1] or None, "a": k[2], "classe": nome, "fiducia": round(k[3] / tot, 2), "fonte": e["attribuzione"],
            "licenza": "CC BY 4.0", "livello": "sezione", "probabilita": {x[0]: round(x[3] / tot, 3) for x in c}}


def piani(p: dict, piani_utente=None, interpiano_sezione=None) -> dict:
    """Piani con le regole attive di `piani.py`. Fiducia: 1 utente, 0,85 OSM, 0,5 stima (intervallo ±1 dichiarato)."""
    from . import piani as PI
    e = PI.piani_corpo(p, piani_utente, interpiano_sezione)
    n = e["piani"]
    f = str(e.get("fonte") or "")
    fid = 0.0 if n is None else 1.0 if "utente" in f else 0.85 if f.startswith("OpenStreetMap") else 0.5
    return {**e, "fiducia": fid, "min": None if n is None else n if fid > 0.5 else max(1, n - 1),
            "max": None if n is None else n if fid > 0.5 else n + 1}


def per_licenza(prove: list[dict | None]) -> dict[str, list[dict]]:
    """Testimonianze divise per licenza, da salvare in archivi separati."""
    out: dict[str, list[dict]] = {}
    for x in prove:
        if x:
            out.setdefault(x["licenza"], []).append(x)
    return out
