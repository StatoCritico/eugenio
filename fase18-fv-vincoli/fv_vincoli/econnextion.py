"""Progetti FV in iter di connessione per comune (Terna, Econnextion) → `econnextion.sqlite` (SOLO sul server).

Fonte: Download Center di Terna, «Connessioni» → «FER», vista per Comune (https://dati.terna.it/download-center#/connessioni/fer),
la stessa interfaccia della pagina: `POST https://dati.terna.it/api/sitecore/dati/downloadcenter/recordsv2` con
`{"filterDataset": "FER", "filterViewBy": "Municipality", "db": "enti", "pageSize": …, "pageIndex": …}` (nessuna chiave).
Colonne: Regione, Provincia, Comune, Tipo Impianto, Fonte (Biomasse, Eolico on/off-shore, Geotermico, Idroelettrico,
Solare), Stato Connessione, Potenza (MW). Il 30/11/2026: 2.739 righe, 1.520 del solare (aggiornamento del 31/10/2026).

Stati (dal meno al più avanzato) e pesi indicativi della maturità dell'iter (PESI_STATO, da confermare: non sono
probabilità di realizzazione, servono solo a dare un ordine di grandezza della «pressione» in arrivo):
  STMG da accettare 0,05 · STMG accettate 0,10 · Progetti in valutazione 0,20 · Progetti con nulla osta 0,35 ·
  STMD/Contratti 0,60.

Licenza: i dati Terna si usano **solo per elaborazioni** (decisione del 20/11/2026): l'archivio sta in
`/srv/energia/dati/fv_vincoli/econnextion.sqlite`, mai nel repository, `mostrabile = false`; il radar ne mostra solo
somme sui comuni del cerchio.

L'archivio contiene anche i confini dei comuni (ISTAT 1/1/2026 generalizzati, dai file di mappa del sito) con un R*Tree, per
trovare i comuni toccati dal cerchio del radar e la quota della loro superficie dentro il cerchio.

    python -m fv_vincoli.econnextion [--uscita /srv/energia/dati/fv_vincoli/econnextion.sqlite] [--mappa …/dati/mappa]
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import logging
import os
import re
import sqlite3
import time
import unicodedata
import urllib.request
from pathlib import Path

from shapely import wkb as swkb

from .impianti_fv import MAPPA, comuni_mappa

log = logging.getLogger("fv_vincoli.econnextion")

URL_DC = "https://dati.terna.it/api/sitecore/dati/downloadcenter/recordsv2"
PAGINA_DC = "https://dati.terna.it/download-center#/connessioni/fer"
AGENTE = "EuGEnio (https://eugenio.statocritico.it) - connessioni FER per comune"
ORDINE_STATI = ["STMG da accettare", "STMG accettate", "Progetti in valutazione", "Progetti con nulla osta", "STMD/Contratti"]
PESI_STATO = {"STMG da accettare": 0.05, "STMG accettate": 0.10, "Progetti in valutazione": 0.20,
              "Progetti con nulla osta": 0.35, "STMD/Contratti": 0.60}
PAGINA = 5000
SEMPLIFICA_GRADI = 0.0005       # ~50 m: i confini servono solo per le quote di superficie


def _post(corpo: dict, tentativi: int = 3) -> dict:
    dati = json.dumps(corpo).encode()
    for i in range(tentativi):
        try:
            req = urllib.request.Request(URL_DC, data=dati, headers={"Content-Type": "application/json", "User-Agent": AGENTE})
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.load(r)
        except Exception:      # noqa: BLE001
            if i == tentativi - 1:
                raise
            time.sleep(5 * (i + 1))
    raise RuntimeError("irraggiungibile")


def scarica(post=_post, pausa: float = 1.0) -> dict:
    """Tutte le righe FER per comune, a pagine; {"colonne", "righe", "aggiornamento"}."""
    righe, pagina, colonne, totale, ultimo = [], 0, None, None, None
    while True:
        if pagina:
            time.sleep(pausa)
        d = post({"filterDataset": "FER", "filterViewBy": "Municipality", "pageIndex": str(pagina),
                  "pageSize": str(PAGINA), "db": "enti"})
        colonne = colonne or list((d.get("Columns") or {}).keys())
        totale = int(d.get("Count") or 0) if totale is None else totale
        ultimo = ultimo or d.get("LastDate")
        righe += [dict(zip(colonne, x)) for x in d.get("Data") or []]
        pagina += 1
        if not d.get("Data") or len(righe) >= totale:
            break
    if len(righe) != totale:
        raise RuntimeError(f"Econnextion: {totale} righe dichiarate, ricevute {len(righe)}")
    return {"colonne": colonne, "righe": righe, "aggiornamento": _data_net(ultimo)}


def _data_net(v) -> str:
    m = re.search(r"(-?\d+)", str(v or ""))
    if not m:
        return ""
    return (dt.datetime(1970, 1, 1) + dt.timedelta(milliseconds=int(m.group(1)) + 3600_000)).date().isoformat()


def norm(s: str) -> str:
    s = str(s or "").split("/")[0]
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z]+", " ", s).strip()


def _valore(r: dict, *chiavi):
    for k in r:
        if norm(k) in chiavi:
            return r[k]
    return None


def abbina(righe: list[dict], comuni: list[dict]) -> tuple[list[tuple], list[str]]:
    """Righe Terna → [(regione, provincia, comune, istat, fonte, stato, mw)], [comuni non abbinati]."""
    per_reg, per_nome = {}, {}
    for c in comuni:
        per_reg.setdefault((norm(c["regione_nome"]), norm(c["nome"])), []).append(c["istat"])
        per_nome.setdefault(norm(c["nome"]), []).append(c["istat"])
    out, mancano = [], set()
    for r in righe:
        reg, prov, com = _valore(r, "regione"), _valore(r, "provincia"), _valore(r, "comune")
        fonte, stato = _valore(r, "fonte"), _valore(r, "stato connessione")
        mw = _valore(r, "potenza mw")
        c = per_reg.get((norm(reg), norm(com))) or per_nome.get(norm(com)) or []
        istat = c[0] if len(c) == 1 else None
        if istat is None:
            mancano.add(f"{com} ({prov}, {reg})")
        out.append((reg, prov, com, istat, fonte, stato, float(mw or 0)))
    return out, sorted(mancano)


def costruisci(dati: dict, uscita: Path, mappa: Path = MAPPA) -> dict:
    comuni = comuni_mappa(mappa)
    righe, mancano = abbina(dati["righe"], comuni)
    uscita = Path(uscita)
    uscita.parent.mkdir(parents=True, exist_ok=True)
    tmp = uscita.with_name(uscita.name + f".tmp{os.getpid()}")
    if tmp.exists():
        tmp.unlink()
    con = sqlite3.connect(tmp)
    try:
        con.executescript("""
            CREATE TABLE info (chiave TEXT PRIMARY KEY, valore TEXT);
            CREATE TABLE progetti (regione TEXT, provincia TEXT, comune TEXT, istat TEXT, fonte TEXT, stato TEXT,
                                   potenza_mw REAL);
            CREATE INDEX progetti_istat ON progetti (istat, fonte);
            CREATE TABLE comuni (rid INTEGER PRIMARY KEY, istat TEXT UNIQUE, nome TEXT, prov TEXT, regione TEXT, wkb BLOB);
            CREATE VIRTUAL TABLE comuni_rt USING rtree(id, minx, maxx, miny, maxy);""")
        con.executemany("INSERT INTO progetti VALUES (?,?,?,?,?,?,?)", righe)
        for i, c in enumerate(comuni, 1):
            g = c["geom"].simplify(SEMPLIFICA_GRADI, preserve_topology=True)
            x0, y0, x1, y1 = g.bounds
            con.execute("INSERT INTO comuni VALUES (?,?,?,?,?,?)", (i, c["istat"], c["nome"], c["prov"], c["regione_nome"],
                                                                  swkb.dumps(g)))
            con.execute("INSERT INTO comuni_rt VALUES (?,?,?,?,?)", (i, x0, x1, y0, y1))
        info = {"id": "econnextion", "nome": "Progetti FER in iter di connessione per comune (Econnextion)",
                "fonte": "Terna, Econnextion", "url": PAGINA_DC, "licenza": "dati Terna: solo elaborazioni (non mostrabile)",
                "attribuzione": f"Elaborazione EuGEnio su dati Terna Econnextion (Download Center, connessioni FER per "
                                f"comune, aggiornamento del {dati.get('aggiornamento') or '?'})",
                "anno": (dati.get("aggiornamento") or "")[:4], "edizione": dati.get("aggiornamento") or "",
                "copertura": "nazionale", "data_costruzione": dt.datetime.now().isoformat(timespec="seconds"),
                "n_elementi": str(len(righe)), "versione_formato": "1", "mostrabile": "false",
                "pesi_stato": json.dumps(PESI_STATO, ensure_ascii=False), "non_abbinati": json.dumps(mancano, ensure_ascii=False)}
        con.executemany("INSERT INTO info VALUES (?,?)", list(info.items()))
        con.commit()
    finally:
        con.close()
    os.replace(tmp, uscita)
    sol = [r for r in righe if r[4] == "Solare"]
    return {"righe": len(righe), "solare": len(sol), "solare_mw": round(sum(r[6] for r in sol), 1),
            "comuni_non_abbinati": mancano, "aggiornamento": dati.get("aggiornamento")}


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="python -m fv_vincoli.econnextion", description=__doc__.split("\n")[0])
    ap.add_argument("--uscita", type=Path, default=Path(os.environ.get("FV_VINCOLI_DATI", "/srv/energia/dati/fv_vincoli"))
                    / "econnextion.sqlite")
    ap.add_argument("--mappa", type=Path, default=MAPPA)
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    r = costruisci(scarica(), a.uscita, a.mappa)
    print(json.dumps(r, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
