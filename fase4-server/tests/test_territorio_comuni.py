"""Controllo mensile dei comuni ISTAT (fase 3 `territorio.verifica`, lavoro `territorio` del worker).

Falso allarme del 04/12/2026: l'archivio costruito prima del 09/11/2026 aveva NaN al posto del comune «None» (TO) e della
sigla «NA» (Napoli); il controllo li segnalava come 93 comuni modificati. Ora sono «testi da ripristinare»: nessuna email,
e il worker li rimette da solo. Senza rete: l'elenco ISTAT e Gramscii sono passati alla funzione.
"""
from __future__ import annotations

import json
import math

import pandas as pd
import pytest

from meteo_storico import territorio as T

GRAMSCII = {"revisione": "abc", "modificato": "2026-10-12T17:19:02.000Z"}


def _istat(**cambi):
    righe = [{"istat": "001168", "nome": "None", "provincia": "TO", "belfiore": "F931", "regione_cod": "01"},
             {"istat": "063049", "nome": "Napoli", "provincia": "NA", "belfiore": "F839", "regione_cod": "15"},
             {"istat": "037006", "nome": "Bologna", "provincia": "BO", "belfiore": "A944", "regione_cod": "08"}]
    for r in righe:
        r.update(cambi.get(r["istat"], {}))
    return pd.DataFrame(righe)


def _archivio():
    """Come il comuni.parquet del server costruito prima del 09/11/2026: «None» e «NA» diventati vuoti."""
    a = _istat()
    a.loc[a.istat == "001168", "nome"] = float("nan")
    a.loc[a.istat == "063049", "provincia"] = float("nan")
    return a


@pytest.fixture(autouse=True)
def _gramscii_bloccata(monkeypatch):
    monkeypatch.setattr(T.gramscii, "revisione", lambda: "abc")      # revisione bloccata = ultima pubblicata


def _verifica(archivio, nuovo):
    return T.verifica(archivio, nuovo=nuovo, sha="x", ultima=GRAMSCII)


def test_none_e_na_non_sono_variazioni():
    v = _verifica(_archivio(), _istat())
    assert v["modificati"] == [] and v["aggiunti"] == [] and v["soppressi"] == []
    assert v["da_aggiornare"] is False
    assert {(p["istat"], p["campo"], p["valore"]) for p in v["testi_da_ripristinare"]} == {
        ("001168", "nome", "None"), ("063049", "provincia", "NA")}


def test_una_variazione_vera_resta_segnalata():
    v = _verifica(_archivio(), _istat(**{"037006": {"nome": "Bologna nuova"}}))
    assert v["da_aggiornare"] is True
    assert v["modificati"] == [{"istat": "037006", "campo": "nome", "prima": "Bologna", "dopo": "Bologna nuova"}]


def test_ripara_cartella_rimette_i_testi(tmp_path):
    a = _archivio()
    a.to_parquet(tmp_path / "comuni.parquet", index=False)
    (tmp_path / "comuni.json").write_text(json.dumps(
        [{k: (None if isinstance(x, float) and math.isnan(x) else x) for k, x in r.items()}
         for r in a.to_dict(orient="records")]), encoding="utf-8")
    v = _verifica(a, _istat())
    assert T.ripara_cartella(tmp_path, v["testi_da_ripristinare"]) == 2
    df = pd.read_parquet(tmp_path / "comuni.parquet")
    assert df.set_index("istat").at["001168", "nome"] == "None"
    assert df.set_index("istat").at["063049", "provincia"] == "NA"
    js = {r["istat"]: r for r in json.loads((tmp_path / "comuni.json").read_text(encoding="utf-8"))}
    assert js["001168"]["nome"] == "None" and js["063049"]["provincia"] == "NA"
    # dopo la riparazione il controllo è pulito, e una seconda riparazione non cambia niente
    v2 = _verifica(df, _istat())
    assert v2["testi_da_ripristinare"] == [] and v2["da_aggiornare"] is False
    assert T.ripara_cartella(tmp_path, v["testi_da_ripristinare"]) == 0
