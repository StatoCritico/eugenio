"""Report «Obbligo di rinnovabili» e «Dati per le certificazioni ambientali» (26/12/2026): PDF, Excel e ODS dai corpi delle pagine."""
from __future__ import annotations

import io

import pytest

from servizio import report as R
from servizio.report_servizi import CON_FORMATO, TIPI

N199 = "https://www.normattiva.it/uri-res/N2Ls?urn:nir:stato:decreto.legislativo:2021-11-08;199!vig="


def _obbligo(**k):
    regime = lambda chi, q, norma: {"chi": chi, "esito": "sì", "superficie": 1060, "k": 0.05, "kw": 58.3, "kw_minimo": 58.3, "acs": q, "totale": q, "norma": norma, "indirizzo": N199, "dal": "3/8/2026", "al": None}
    return {"titolo": "Obbligo di rinnovabili (D.Lgs. 199/2021)", "comune": "Rimini", "regione": "Emilia-Romagna", "intervento": "nuova costruzione", "data": "26/12/2026", "pubblico": True,
            "superficie": {"usata": 1060, "fonte": "scritta da te"}, "regimi": [regime("Stato", 65, "D.Lgs. 199/2021, Allegato III"), regime("Emilia-Romagna", 88, "DGR Emilia-Romagna 792/2026")],
            "totale_nome": "acqua calda + riscaldamento + raffrescamento", "kw_minimo": 58.3, "millesimi": {"valore": 50, "kw": 2.92}, "potenza": {"prevista": 40, "altra": 3, "totale": 43, "manca": 15.3, "copre": False},
            "quote": [{"chi": "Stato", "voce": "acqua calda sanitaria", "dovuta": 65, "raggiunta": 90, "totale": 1000, "rinnovabile": 900, "ok": True}], "motivi": ["tetto utile insufficiente"],
            "economia": {"kwp": 58.3, "van": -1200, "tir": None, "pbt": 19, "lcoe": 0.123}, "testo": "Primo paragrafo.\n\nSecondo paragrafo.", "da_verificare": ["Una lettura."], "note": ["Una nota."], "letto": "26/12/2026", **k}


def _dati(**k):
    return {"titolo": "Dati per le certificazioni ambientali", "odbl": True, "sagome": "OpenStreetMap", "temi": [{"titolo": "Energia rinnovabile sul posto",
            "risultati": [{"voce": "energia prodotta / consumo elettrico", "valore": 60, "unita": "%", "decimali": 1, "obiettivo": 50, "confronto": "sopra il valore che hai scritto"}],
            "dati": [{"voce": "energia prodotta", "valore": 60000, "unita": "kWh/anno", "decimali": 0, "stato": "scritto a mano", "fonte": "", "data": "26/12/2026", "licenza": "dato dell'utente"},
                     {"voce": "consumo di gas", "valore": None, "unita": "Smc/anno", "stato": "mancante"}]}], **k}


def _testo_pdf(b: bytes) -> str:
    pypdf = pytest.importorskip("pypdf")
    return " ".join(" ".join(p.extract_text() for p in pypdf.PdfReader(io.BytesIO(b)).pages).split())


def _genera(tipo, corpo, formato):
    r = R.genera(TIPI[tipo](corpo, formato=formato), formato)
    return r[0] if isinstance(r, tuple) else r


def test_obbligo_pdf():
    t = _testo_pdf(_genera("obbligo_fer", _obbligo(), "pdf"))
    for x in ("58,3", "DGR Emilia-Romagna 792/2026", "potenza minima non raggiunta", "Norme applicate", "Primo paragrafo.", "tetto utile insufficiente", "non fissa una soglia", "0,123", "normattiva.it"):
        assert x in t, x
    assert "TIR" not in t                                    # un conto che manca non si inventa


@pytest.mark.parametrize("tipo, corpo", [("obbligo_fer", _obbligo()), ("dati_ambientali", _dati())])
def test_fogli_con_numeri(tipo, corpo):
    openpyxl = pytest.importorskip("openpyxl")
    assert tipo in CON_FORMATO
    wb = openpyxl.load_workbook(io.BytesIO(_genera(tipo, corpo, "xlsx")))
    celle = [c.value for ws in wb for r in ws.iter_rows() for c in r if c.value is not None]
    assert (58.3 in celle and 0.05 in celle) if tipo == "obbligo_fer" else (60000 in celle and 50 in celle)
    assert len(_genera(tipo, corpo, "ods")) > 1000


def test_dati_ambientali_pdf():
    t = _testo_pdf(_genera("dati_ambientali", _dati(), "pdf"))
    assert "60.000" in t and "mancante" in t and "ODbL" in t and "sopra" in t and "OpenStreetMap" in t and "CC BY 4.0*" in t
    assert "LEED" not in t and "credito" not in t.lower()
    assert "Open Database" not in _testo_pdf(_genera("dati_ambientali", _dati(odbl=False), "pdf"))


def test_corpi_sbagliati():
    for tipo in ("obbligo_fer", "dati_ambientali"):
        with pytest.raises(ValueError):
            TIPI[tipo]({}, formato="pdf")
    # indirizzo non https e tipi strani: si scartano, il report resta
    c = _obbligo(note="x", quote=[None, 3], aree={"a": 1}, economia=[], potenza=None)
    c["regimi"][0]["indirizzo"] = "javascript:alert(1)"
    assert "javascript" not in _testo_pdf(_genera("obbligo_fer", c, "pdf"))
