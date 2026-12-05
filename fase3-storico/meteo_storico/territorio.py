"""Verifica degli aggiornamenti dell'elenco dei comuni (ISTAT) e dei confini (Gramscii).

ISTAT aggiorna l'elenco dei comuni a ogni variazione (fusioni, cambi di provincia, nuovi nomi),
di norma il 1° gennaio e talvolta in corso d'anno. Il comando confronta l'elenco attuale con
quello usato per costruire l'archivio e la revisione Gramscii bloccata con l'ultima pubblicata.
Pensato per girare ogni mese (worker del server) e avvisare l'amministratore.
"""
from __future__ import annotations

import hashlib
import io

import httpx
import pandas as pd

from . import gramscii
from .comuni import ISTAT_ELENCO


def elenco_istat() -> tuple[pd.DataFrame, str]:
    r = httpx.get(ISTAT_ELENCO, timeout=120, follow_redirects=True)
    r.raise_for_status()
    sha = hashlib.sha256(r.content).hexdigest()
    el = pd.read_csv(io.BytesIO(r.content), sep=";", encoding="latin-1", dtype=str, keep_default_na=False, na_values=[""])  # «None» e «NA» restano testi (09/11/2026)
    df = pd.DataFrame({"istat": el.iloc[:, 4].str.zfill(6), "nome": el.iloc[:, 6], "provincia": el.iloc[:, 14],
                       "belfiore": el.iloc[:, 19], "regione_cod": el.iloc[:, 0].str.zfill(2)})
    return df, sha


# Parole che pandas, con i valori predefiniti, legge come «mancante»: un archivio costruito prima della correzione del
# 09/11/2026 ha NaN al posto del comune «None» (TO) e della sigla «NA» (Napoli). Non sono variazioni dell'ISTAT.
PAROLE_NA = {"", "#N/A", "#N/A N/A", "#NA", "-1.#IND", "-1.#QNAN", "-NaN", "-nan", "1.#IND", "1.#QNAN", "<NA>", "N/A",
             "NA", "NULL", "NaN", "None", "n/a", "nan", "null"}
CAMPI = ("nome", "provincia", "belfiore")


def _testo_perso(prima, dopo) -> bool:
    """True se nell'archivio c'è un vuoto dove l'ISTAT ha una parola che pandas legge come vuoto (04/12/2026)."""
    return (prima is None or (isinstance(prima, float) and pd.isna(prima))) and isinstance(dopo, str) and dopo in PAROLE_NA


def verifica(comuni_attuali: pd.DataFrame, nuovo: pd.DataFrame | None = None, sha: str | None = None,
             ultima: dict | None = None) -> dict:
    """Confronto con l'elenco ISTAT e con Gramscii. `nuovo`, `sha` e `ultima` servono alle prove (senza rete).

    Dal 04/12/2026 i «testi persi» (vuoto nell'archivio, «None»/«NA» nell'ISTAT) non sono variazioni: vanno in
    `testi_da_ripristinare` e non fanno scattare `da_aggiornare`; si correggono con `ripara` (lo fa il worker)."""
    if nuovo is None:
        nuovo, sha = elenco_istat()
    if "regione_cod" in comuni_attuali:   # si confrontano solo le regioni presenti nell'archivio
        nuovo = nuovo[nuovo.regione_cod.isin(set(comuni_attuali.regione_cod))]
    a = comuni_attuali.set_index("istat")
    n = nuovo.set_index("istat")
    aggiunti = sorted(set(n.index) - set(a.index))
    soppressi = sorted(set(a.index) - set(n.index))
    comuni_in_comune = sorted(set(a.index) & set(n.index))
    cambi, persi = [], []
    for i in comuni_in_comune:
        for campo in CAMPI:
            if campo in a.columns and str(a.at[i, campo]) != str(n.at[i, campo]):
                if _testo_perso(a.at[i, campo], n.at[i, campo]):
                    persi.append({"istat": i, "campo": campo, "valore": n.at[i, campo]})
                else:
                    cambi.append({"istat": i, "campo": campo, "prima": a.at[i, campo], "dopo": n.at[i, campo]})
    ultima = ultima or gramscii.ultima_revisione()
    return {
        "istat_sha256": sha,
        "comuni_istat": len(nuovo),
        "aggiunti": [{"istat": i, "nome": n.at[i, "nome"]} for i in aggiunti],
        "soppressi": [{"istat": i, "nome": a.at[i, "nome"]} for i in soppressi],
        "modificati": cambi,
        "testi_da_ripristinare": persi,
        "gramscii_bloccata": gramscii.revisione(),
        "gramscii_ultima": ultima["revisione"],
        "gramscii_modificata_il": ultima["modificato"],
        "da_aggiornare": bool(aggiunti or soppressi or cambi or ultima["revisione"] != gramscii.revisione()),
    }


def ripara(df: pd.DataFrame, persi: list[dict]) -> tuple[pd.DataFrame, int]:
    """Rimette nei comuni i testi persi trovati da `verifica` (solo celle vuote; 04/12/2026)."""
    out = df.copy()
    pos = {k: j for j, k in enumerate(out["istat"].astype(str))}
    n = 0
    for p in persi:
        j = pos.get(p["istat"])
        if j is None or p["campo"] not in out.columns:
            continue
        v = out[p["campo"]].iloc[j]
        if v is None or (isinstance(v, float) and pd.isna(v)):
            out.iloc[j, out.columns.get_loc(p["campo"])] = p["valore"]
            n += 1
    return out, n


def ripara_cartella(cartella, persi: list[dict]) -> int:
    """Corregge `comuni.parquet` (e `comuni.json`, se c'è) della cartella; scrittura atomica. Restituisce le celle
    corrette (0 se non c'era niente da fare)."""
    import json
    import os
    from pathlib import Path
    cartella = Path(cartella)
    p = cartella / "comuni.parquet"
    if not p.exists() or not persi:
        return 0
    df, n = ripara(pd.read_parquet(p), persi)
    if not n:
        return 0
    tmp = p.with_suffix(".parquet.tmp")
    df.to_parquet(tmp, index=False)
    os.replace(tmp, p)
    j = cartella / "comuni.json"
    if j.exists():
        righe = json.loads(j.read_text(encoding="utf-8"))
        val = {(x["istat"], x["campo"]): x["valore"] for x in persi}
        for r in righe:
            for campo in CAMPI:
                if r.get(campo) is None and (r.get("istat"), campo) in val:
                    r[campo] = val[(r["istat"], campo)]
        tj = j.with_suffix(".json.tmp")
        tj.write_text(json.dumps(righe, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        os.replace(tj, j)
    return n
