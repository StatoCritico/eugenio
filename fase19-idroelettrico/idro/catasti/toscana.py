"""Regione Toscana – BDSRI «Banca dati Sottosuolo e Risorsa Idrica», punti idroelettrici (20/12/2026).

Download `bdsri.zip` di Geoscopio (26,3 MB; dentro `bdsri.sqlite`, SpatiaLite di 182 MB in EPSG:3003, versione del
20/11/2020, e `licenza_ccby_40.pdf`: CC BY 4.0, Regione Toscana – SITA). Scheda RNDT
`r_toscan:a04fc55d-0bca-4608-af52-c2613932971d`. `scarica` scarica lo zip, estrae il database in una cartella temporanea,
ne tira fuori con sqlite3 solo i punti con la «Tipologia idroelettrica» (`bdsri_tab_val.sig_tip = 'TID'`) e salva un
JSON piccolo (~20 kB); il database si cancella subito.

Il 20/12/2026: 56 punti, tutti in provincia di Massa-Carrara (le altre ex Province non hanno compilato il campo), tutti
«Derivazione» (cpt 8), «Attivo», dati del 31/10/2007: 46 «Centrale Idroelettrica» e 10 «Mulino». Ogni punto è una
presa; `id_orig` è il codice della pratica («PC0000822», «GD2» = grande derivazione con 12 prese). Attributi (tabella
chiave-valore): `PME` potenza nominale (kW), `SAL` salto (m), `QCO` portata concessa (l/s), `DTM` quota (m), `DMV`,
(unità non indicata: si tiene in `dmv_dichiarato`), `STA`, `USO`, `RHO`. La BDSRI non ha campi di titolari né riferimenti catastali.

Elementi:
* per ogni pratica e potenza nominale (la grande derivazione GD2 ha due impianti, 11.140 kW e 545 kW; la pratica
  PC0000539 due prese con potenze diverse) una **centrale** al punto di presa con la portata concessa maggiore
  (`posizione` "presa": la BDSRI non ha la centrale né la restituzione), con `potenza_concessione_kw`, `salto_m`,
  `q_media_m3s` = somma delle portate concesse delle prese; le prese senza potenza vanno con l'impianto maggiore della
  stessa pratica;
* una **presa** per ogni punto, collegata alla sua centrale;
* i **mulini** (forza motrice, da 1,9 a 13 kW) come un elemento `mulino` per pratica, al punto di presa.

Non usati: una settantina di punti della provincia di Lucca con «KW medi in concessione» o «Salto» ma senza la tipologia
idroelettrica (classificati come pozzi o captazioni, con quote da DTM spesso incoerenti): non si possono distinguere con
sicurezza.
"""
from __future__ import annotations

import json
import logging
import sqlite3
import tempfile
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

from pyproj import Transformer

from .. import impianti as I

log = logging.getLogger(__name__)

FONTE = "cat_toscana"
NOME = "Regione Toscana – BDSRI, derivazioni idroelettriche (Massa-Carrara)"
LICENZA = "CC BY 4.0"
ATTRIBUZIONE = ("Regione Toscana – SITA, «Banca dati Sottosuolo e Risorsa Idrica» (BDSRI, Geoscopio, versione del "
                "20/11/2020, dati 2007), CC BY 4.0")
SCHEDA = "https://www.regione.toscana.it/-/banche-dati-sottosuolo"
URL = "https://www502.regione.toscana.it/geoscopio/download/geologia/bd_sri/bdsri.zip"
TABELLA = "BDSRI bdsri (TID)"
EPSG = 3003

CHIAVI = ("TID", "PME", "SAL", "QCO", "DTM", "DMV", "STA", "USO", "RHO", "KWC")
# bbox larga della provincia di Massa-Carrara
BBOX = (9.6, 43.9, 10.35, 44.5)

QUERY_PUNTI = ("SELECT id_reg, id_orig, cox, coy, pro, cpt, dat FROM bdsri WHERE id_reg IN "
               "(SELECT id_reg FROM bdsri_tab_val WHERE sig_tip = 'TID') ORDER BY id_reg")
QUERY_VALORI = ("SELECT id_reg, sig_tip, des_val, val, uni_mis FROM bdsri_tab_val WHERE id_reg IN "
                "(SELECT id_reg FROM bdsri_tab_val WHERE sig_tip = 'TID') AND sig_tip IN (%s)" % ",".join(
                    f"'{k}'" for k in CHIAVI))


def estrai(db: Path) -> list[dict]:
    """Punti con la tipologia idroelettrica e i loro valori, dal database SpatiaLite della BDSRI (sqlite3 semplice:
    la geometria non serve, ci sono `cox`/`coy` in EPSG:3003)."""
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        punti = {r[0]: {"id_reg": r[0], "id_orig": r[1], "cox": r[2], "coy": r[3], "pro": r[4], "cpt": r[5],
                        "dat": r[6], "valori": {}} for r in con.execute(QUERY_PUNTI)}
        for id_reg, sig, des, val, um in con.execute(QUERY_VALORI):
            punti[id_reg]["valori"][sig] = {"valore": des if des not in (None, "") else val, "unita": um}
    finally:
        con.close()
    return list(punti.values())


def scarica(dest: Path) -> Path:
    dati = I._apri(URL, timeout=600)
    with tempfile.TemporaryDirectory() as tmp:
        z = Path(tmp) / "bdsri.zip"
        z.write_bytes(dati)
        del dati
        with zipfile.ZipFile(z) as zf:
            nome = next((n for n in zf.namelist() if n.endswith("bdsri.sqlite")), None)
            if not nome:
                raise RuntimeError("Toscana: bdsri.sqlite non trovato nello zip della BDSRI")
            db = Path(zf.extract(nome, tmp))
        punti = estrai(db)
    if not punti:
        raise RuntimeError("Toscana: nessun punto con la tipologia idroelettrica nella BDSRI")
    out = {"url": URL, "scheda": SCHEDA, "epsg": EPSG, "punti": punti}
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    log.info("cat_toscana: %d punti idroelettrici", len(punti))
    return dest


def _v(p: dict, chiave: str):
    return ((p.get("valori") or {}).get(chiave) or {}).get("valore")


def _pos(x) -> float | None:
    n = I._num(x)
    return n if n and n > 0 else None


def leggi(file: Path) -> list[dict]:
    d = json.loads(Path(file).read_text(encoding="utf-8"))
    trasf = Transformer.from_crs(f"EPSG:{d.get('epsg') or EPSG}", "EPSG:4326", always_xy=True)
    pratiche: dict[str, list] = defaultdict(list)
    for p in d.get("punti") or []:
        x, y = I._num(p.get("cox")), I._num(p.get("coy"))
        if x is None or y is None or not _v(p, "TID"):
            continue
        lon, lat = trasf.transform(x, y)
        pratiche[I._pratica(p.get("id_orig")) or f"R{p['id_reg']}"].append(dict(p, lon=lon, lat=lat))
    out = []
    comuni = dict(licenza=LICENZA, tabella=TABELLA)
    for pratica, punti in pratiche.items():
        mulini = [p for p in punti if "mulino" in I.norma(_v(p, "TID"))]
        centr = [p for p in punti if p not in mulini]
        if mulini:
            m = max(mulini, key=lambda p: _pos(_v(p, "PME")) or 0)
            out.append(I._elemento(
                FONTE, f"mul-{m['id_reg']}", "mulino", m["lon"], m["lat"], f"Mulino {pratica}",
                potenza_concessione_kw=_pos(_v(m, "PME")), salto_m=_pos(_v(m, "SAL")),
                q_media_m3s=round(_pos(_v(m, "QCO")) / 1000.0, 4) if _pos(_v(m, "QCO")) else None,
                quota_m=I._num(_v(m, "DTM")), pratica=pratica, stato=I._testo(_v(m, "STA")).lower() or None,
                data=I._testo(m.get("dat")) or None, posizione="presa", **comuni))
        # impianti della pratica: uno per potenza nominale; le prese senza potenza con l'impianto maggiore
        gruppi: dict[float | None, list] = defaultdict(list)
        for p in centr:
            gruppi[_pos(_v(p, "PME"))].append(p)
        if None in gruppi and len(gruppi) > 1:
            gruppi[max(k for k in gruppi if k is not None)] += gruppi.pop(None)
        for i, (kw, prese) in enumerate(sorted(gruppi.items(), key=lambda kv: -(kv[0] or 0))):
            princ = max(prese, key=lambda p: _pos(_v(p, "QCO")) or 0)
            q = sum(_pos(_v(p, "QCO")) or 0 for p in prese)
            idc = f"cen-{princ['id_reg']}"
            dmv = _pos(_v(princ, "DMV"))
            out.append(I._elemento(
                FONTE, idc, "centrale", princ["lon"], princ["lat"],
                f"Derivazione {pratica}" + (f" ({i + 1})" if len(gruppi) > 1 else ""),
                potenza_concessione_kw=kw, salto_m=_pos(_v(princ, "SAL")),
                q_media_m3s=round(q / 1000.0, 4) if q else None, dmv_dichiarato=dmv, quota_m=I._num(_v(princ, "DTM")),
                pratica=pratica, stato=I._testo(_v(princ, "STA")).lower() or None, n_prese=len(prese),
                data=I._testo(princ.get("dat")) or None, posizione="presa", **comuni))
            for p in prese:
                out.append(I._elemento(
                    FONTE, f"pre-{p['id_reg']}", "presa", p["lon"], p["lat"], f"Presa {pratica}",
                    collegato_a=[{"verso": "valle", "id": idc}], pratica=pratica, salto_m=_pos(_v(p, "SAL")),
                    q_media_m3s=round(_pos(_v(p, "QCO")) / 1000.0, 4) if _pos(_v(p, "QCO")) else None,
                    quota_m=I._num(_v(p, "DTM")), posizione="esatta", **comuni))
    log.info("cat_toscana: %s", dict(Counter(e["tipo"] for e in out)))
    return out
