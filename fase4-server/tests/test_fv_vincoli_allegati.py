"""Allegati della relazione PDF (decisione di Paolo, 02/12/2026, D9): ogni relazione termina con l'Allegato 1 (nota sulla
legislazione regionale), l'Allegato 2 (verifiche non fatte automaticamente) e l'Allegato 3 (nota sulle licenze), ognuno
su una pagina nuova. Prova sulla rotta (ambiente sintetico di test_fv_vincoli.py, Emilia-Romagna) e sui PDF composti
dagli esiti sintetici di tests/test_allegati.py della fase 18 (Emilia-Romagna, Puglia, Marche senza modulo). Nessuna rete.
"""
from __future__ import annotations

import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "fase18-fv-vincoli" / "tests"))
from test_fv_vincoli import CORPO, _testo_pdf, ambiente  # noqa: E402,F401 - fixture importata
import test_allegati as TA  # noqa: E402

from fv_vincoli import allegati as AL  # noqa: E402
from servizio import fv_vincoli_relazione as RZ, report as R  # noqa: E402


def _pdf_allegati(esito: dict) -> tuple[str, list[str]]:
    esito = {**esito, "allegati": AL.allegati(esito, TA.REG)}
    doc = R.Documento(titolo="Prova allegati", sezioni=RZ.sezioni_allegati(esito))
    b = R.genera(doc, "pdf")
    from pypdf import PdfReader
    pagine = [p.extract_text() for p in PdfReader(io.BytesIO(b)).pages]
    return " ".join(" ".join(pagine).split()), pagine


def _inizi(pagine: list[str]) -> list[int]:
    """Pagine su cui comincia ciascun allegato (il titolo in testa alla pagina)."""
    out = []
    for t in ("Allegato 1 – Nota sulla legislazione regionale", "Allegato 2 – Verifiche non fatte automaticamente",
              "Allegato 3 – Nota sulle licenze"):
        out.append(next(i for i, p in enumerate(pagine) if t in " ".join(p.split()[:40])))
    return out


def test_relazione_dalla_rotta_termina_con_i_tre_allegati(ambiente):  # noqa: F811
    c, _, _ = ambiente
    r = c.post("/api/fv-vincoli/analisi", json=CORPO)
    assert r.status_code == 200
    a = r.json()["allegati"]
    assert a["regione"] == "Emilia-Romagna" and a["legislazione"]["specifica"]
    assert any(x["chi"].startswith("Comune di Rimini") for x in a["verifiche"]["voci"])   # comune del server
    r = c.post("/api/fv-vincoli/relazione?formato=pdf", json=CORPO)
    assert r.status_code == 200
    from pypdf import PdfReader
    pagine = [p.extract_text() for p in PdfReader(io.BytesIO(r.content)).pages]
    t = " ".join(_testo_pdf(r.content).split())
    i1, i2, i3 = _inizi(pagine)
    assert 3 < i1 < i2 < i3                                                   # dopo il corpo, nell'ordine
    corpo = " ".join(" ".join(pagine[:i1]).split())
    assert "Verifiche non fatte da questo controllo" not in corpo             # ora sono nell'Allegato 2
    for x in ("L.R. 29/05/2026 n. 5", "Autorità di bacino distrettuale del fiume Po", "Valore legale delle cartografie",
              "Quadro nazionale", "art. 11-bis", "raggruppate per ufficio o ente da interpellare", "Che cosa e perché", "Cosa chiedere",
              "dati non aperti", "Destinazione urbanistica", "Certificato di destinazione urbanistica (CDU)", "Gasdotti", "Restano da verificare in ogni caso", "Licenza di questa relazione",
              "Dati usati nei calcoli e mai mostrati", "TZ-SAM", "stimati dalla superficie", "quattro allegati",
              "Allegato 4 – Registro dei rischi", "Condizione per procedere", "Ufficio da interpellare"):
        assert x in t, x
    # 10/12/2026: l'Allegato 4 (registro dei rischi) viene dopo il terzo, su una pagina nuova
    i4 = next(i for i, p in enumerate(pagine) if "Allegato 4 – Registro dei rischi" in " ".join(p.split()[:40]))
    assert i4 > i3


def test_pdf_emilia_romagna():
    t, pagine = _pdf_allegati(TA.esito_er())
    assert _inizi(pagine) == sorted(_inizi(pagine))
    for x in ("Regione del terreno: Emilia-Romagna", "L.R. 27/10/2026 n. 15", "DGR 1018/2026", "PGRA del III ciclo",
              "Adottato, in salvaguardia", "dati con copertura parziale", "Perimetro dei centri abitati", "D13",
              "Comune di Rimini", "Licenza di questa relazione: CC BY-SA 4.0*", "stessa licenza",
              "Dati riportati solo come numeri aggregati", "Terna", "L'asterisco dopo la licenza", "ODbL 1.0"):
        assert x in t, x


def test_pdf_puglia():
    t, pagine = _pdf_allegati(TA.esito_puglia())
    assert len(set(_inizi(pagine))) == 3
    for x in ("Regione del terreno: Puglia", "L.R. 24/11/2026 n. 26", "PPTR", "Appennino meridionale",
              "Coni visuali: fasce A, B, C", "Zona omogenea rurale", "Agrivoltaico negli ulteriori contesti",
              "Comune di Altamura", "Licenza di questa relazione: CC BY 4.0", "SIT Puglia"):
        assert x in t, x
    assert "Perimetro dei centri abitati" not in t and "L.R. 29/05/2026" not in t


def test_pdf_regione_senza_modulo():
    t, pagine = _pdf_allegati(TA.esito_marche())
    assert len(set(_inizi(pagine))) == 3
    for x in ("Regione del terreno: Marche", "EuGEnio non ha ancora strati regionali per Marche",
              "Appennino centrale", "Piano paesaggistico regionale e ulteriori contesti", "PAI e PGRA dell'Autorità di bacino",
              "Fasce di rispetto di strade e ferrovie", "Comune di Tavullia", "Quadro nazionale",
              "Da verificare presso la Regione", "PPAR", "26/05/2026"):
        assert x in t, x
    assert "sono generali e vanno" not in t                    # testi verificati il 02/12/2026
    t, _ = _pdf_allegati({**TA.esito_marche(), "regione": "", "comune": None})
    assert "non ha ancora un testo specifico" in t and "Regione del terreno: non riconosciuta" in t


def test_allegato_2_per_ufficio():
    """Allegato 2 del PDF raggruppato per ufficio o ente da interpellare (decisione di Paolo, 02/12/2026, risposta B):
    una riga per ufficio con le voci, il perché e cosa chiedere; niente più tabelle per categoria; circa metà dello
    spazio rispetto alla tabella per voce."""
    for esito in (TA.esito_er(), TA.esito_puglia(), TA.esito_marche()):
        a = AL.allegati(esito, TA.REG)
        v = a["verifiche"]
        sez = RZ.sezioni_allegati({**esito, "allegati": a})[1]
        tab = [b for b in sez.blocchi if isinstance(b, R.Tabella)]
        assert len(tab) == 1 and tab[0].intestazioni == ["A chi chiedere", "Che cosa e perché", "Cosa chiedere"]
        assert len(tab[0].righe) == len(v["uffici"]) < len(v["voci"])
        t, _ = _pdf_allegati(esito)
        assert "Gestori di reti e infrastrutture" in t and "Gasdotti" in t and "Verifica Perché A chi chiedere" not in t
    # spazio: la vecchia tabella per voce (allegati senza «uffici») è più lunga
    esito = TA.esito_er()
    a = AL.allegati(esito, TA.REG)
    vecchio = {**a, "verifiche": {k: x for k, x in a["verifiche"].items() if k != "uffici"}}
    def altezza(al):
        doc = R.Documento(titolo="x", sezioni=[RZ.sezioni_allegati({**esito, "allegati": al})[1]])
        from pypdf import PdfReader
        return len(PdfReader(io.BytesIO(R.genera(doc, "pdf"))).pages)
    assert altezza(a) < altezza(vecchio)
