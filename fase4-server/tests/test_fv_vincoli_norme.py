"""Registro normativo FER (decisione di Paolo del 18/12/2026, opzione A): rotta GET /api/fv-vincoli/norme e tabelle degli
estremi nell'Allegato 1 della relazione. L'Allegato 1 deve restare uguale (stessi testi, stesso ordine) con in più le
tabelle «Atti regionali» e «Atti nazionali». Ambiente sintetico di test_fv_vincoli.py; esiti di tests/test_allegati.py
della fase 18. Nessuna rete.
"""
from __future__ import annotations

import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "fase18-fv-vincoli" / "tests"))
from test_fv_vincoli import CORPO, ambiente  # noqa: E402,F401 - fixture importata
import test_allegati as TA  # noqa: E402

from fv_vincoli import allegati as AL  # noqa: E402
from servizio import fv_vincoli_relazione as RZ, report as R  # noqa: E402


def _testo(esito: dict, con_norme: bool) -> str:
    a = AL.allegati(esito, TA.REG)
    if not con_norme:
        a["legislazione"].pop("norme", None)
    doc = R.Documento(titolo="Prova", sezioni=RZ.sezioni_allegati({**esito, "allegati": a})[:1])
    from pypdf import PdfReader
    return " ".join(" ".join(p.extract_text() for p in PdfReader(io.BytesIO(R.genera(doc, "pdf"))).pages).split())


def test_rotta_norme(ambiente):  # noqa: F811
    c, _, _ = ambiente
    r = c.get("/api/fv-vincoli/norme", params={"regione": "Puglia", "scadenze": "true"})
    assert r.status_code == 200
    d = r.json()
    assert d["disponibile"] and d["regione"] == "Puglia"
    assert d["atti"][0]["estremi"] == "L.R. Puglia 24/11/2026 n. 26 (BURP n. 94 del 26/11/2026)"
    assert d["atti"][0]["scadenza"]["data"] == "25/01/2027"
    assert any(x["estremi"].startswith("D.Lgs. 25/11/2024 n. 190") for x in d["nazionali"])
    assert d["scadenze"] and d["scadenze"][0]["data_iso"] <= d["scadenze"][1]["data_iso"]
    d = c.get("/api/fv-vincoli/norme", params={"regione": "Lazio"}).json()
    assert d["atti"] == [] and d["senza_atto"]["regione"] == "Lazio" and "scadenze" not in d


def test_analisi_porta_le_norme(ambiente):  # noqa: F811
    c, _, _ = ambiente
    a = c.post("/api/fv-vincoli/analisi", json=CORPO).json()["allegati"]["legislazione"]
    assert a["norme"]["regione"] == "Emilia-Romagna"
    assert {x["id"] for x in a["norme"]["atti"]} == {"er_lr5_2026", "er_lr15_2026"}


def _blocchi(esito: dict, con_norme: bool) -> list:
    a = AL.allegati(esito, TA.REG)
    if not con_norme:
        a["legislazione"].pop("norme", None)
    return RZ.sezioni_allegati({**esito, "allegati": a})[0].blocchi


def test_allegato1_uguale_piu_gli_estremi():
    for esito in (TA.esito_er(), TA.esito_puglia(), TA.esito_marche()):
        prima, dopo = _blocchi(esito, False), _blocchi(esito, True)
        nuovi = RZ.blocchi_norme(AL.legislazione(esito, TA.REG)["norme"])
        assert len(dopo) == len(prima) + len(nuovi) and nuovi
        # stessi blocchi di prima, nello stesso ordine; le tabelle degli estremi subito dopo «leggi e piani» (e note)
        resto = [b for b in dopo if b not in nuovi]
        assert [b.model_dump() for b in resto] == [b.model_dump() for b in prima], esito.get("regione")
        assert "Atti nazionali: estremi e stato" in _testo(esito, True)
        assert "Atti nazionali: estremi e stato" not in _testo(esito, False)
    t = _testo(TA.esito_puglia(), True)
    for x in ("Atti regionali: estremi, stato e prossima scadenza", "BURP n. 94 del 26/11/2026", "25/01/2027",
              "G.U. Serie generale n. 291 del 12/12/2024", "D.M. 08/09/2026 n. 291"):
        assert x in t, x
    t = _testo(TA.esito_marche(), True)
    assert "in attesa del BUR" in t


def test_blocchi_norme_vuoti():
    assert RZ.blocchi_norme(None) == []
    b = RZ.blocchi_norme({"atti": [], "nazionali": [], "senza_atto": {"nota": "nessuna legge", "verificato": "02/12/2026"}})
    assert len(b) == 1 and "nessuna legge" in b[0].testo
