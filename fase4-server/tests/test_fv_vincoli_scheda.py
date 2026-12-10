"""Relazione dei vincoli FV (10/12/2026, richiesta di Paolo): scheda riassuntiva per tema in prima pagina (PDF e Word, celle
colorate con le classi delle aree idonee), pendenza per fasce, producibilità stimata con la nota e Allegato 4 – Registro dei
rischi dopo i tre allegati D9. Ambiente sintetico di test_fv_vincoli.py, nessuna rete."""
from __future__ import annotations

import io
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_fv_vincoli import CORPO, _testo_pdf, ambiente  # noqa: E402,F401 - fixture importata

from servizio import fv_vincoli_relazione as RZ, report as R  # noqa: E402


def _pagine(b: bytes) -> list[str]:
    from pypdf import PdfReader
    return [" ".join(p.extract_text().split()) for p in PdfReader(io.BytesIO(b)).pages]


def test_scheda_in_prima_pagina_e_allegato_4(ambiente):  # noqa: F811
    c, _, _ = ambiente
    r = c.post("/api/fv-vincoli/analisi", json=CORPO)
    assert r.status_code == 200
    d = r.json()
    assert set(d["scheda"]) == {"norma", "prudente"} and len(d["scheda"]["norma"]) == 8
    assert "pendenza" in d and "rischi" in d["allegati"]
    assert d["sole"]["nota"].startswith("Stima indicativa")
    r = c.post("/api/fv-vincoli/relazione?formato=pdf", json=CORPO)
    assert r.status_code == 200
    p = _pagine(r.content)
    assert "Scheda riassuntiva per tema" in p[0]                                  # prima pagina
    for tema in ("Vincoli paesaggistici e culturali", "Aree protette e Natura 2000", "Rischio idrogeologico, alluvioni e frane",
                 "Pendenza del terreno", "Uso del suolo e zona agricola", "Aree idonee", "Rete elettrica e cabina primaria",
                 "Impianti esistenti, concorrenza e cumulo"):
        assert tema in p[0], tema
    t = " ".join(p)
    for x in ("Producibilità stimata", "non sostituisce un calcolo di producibilità", "Pendenza del terreno",
              "Allegato 4 – Registro dei rischi", "Condizione per procedere", "Ufficio da interpellare", "quattro allegati"):
        assert x in t, x
    i3 = next(i for i, x in enumerate(p) if "Allegato 3 – Nota sulle licenze" in " ".join(x.split()[:40]))
    i4 = next(i for i, x in enumerate(p) if "Allegato 4 – Registro dei rischi" in " ".join(x.split()[:40]))
    assert i4 > i3
    # nessun dato di mercato nella relazione
    import re
    assert not re.search(r"\b(PUN|PSV|IGI|TTF|GME|€/MWh)\b", t)


def test_scheda_e_registro_nel_word(ambiente):  # noqa: F811
    import docx
    c, _, _ = ambiente
    r = c.post("/api/fv-vincoli/relazione?formato=docx", json=CORPO)
    assert r.status_code == 200
    d = docx.Document(io.BytesIO(r.content))
    testo = " ".join(p.text for p in d.paragraphs) + " " + " ".join(x.text for tb in d.tables for row in tb.rows for x in row.cells)
    for x in ("Scheda riassuntiva per tema", "Allegato 4 – Registro dei rischi", "Producibilità stimata", "Condizione per procedere"):
        assert x in testo, x
    # celle colorate della scheda (w:shd con il colore della classe)
    xml = d.element.xml
    assert 'w:fill="' in xml and any(c_.lstrip("#").upper() in xml for c_ in ("#a35f00", "#c62828", "#2e7d32", "#616161", "#00796b"))


def test_tabella_colori_validata_e_nel_pdf():
    t = R.Tabella(intestazioni=["Tema", "Esito"], righe=[["a", "idonea"], ["b", "non idonea"]], colori=["#2e7d32", None], colonna_colore=1)
    doc = R.Documento(titolo="Prova colori", sezioni=[R.Sezione(blocchi=[t])])
    assert R.genera(doc, "pdf").startswith(b"%PDF") and R.genera(doc, "docx")[:2] == b"PK"
    assert R.genera(doc, "xlsx")[:2] == b"PK"                                       # gli altri formati ignorano i colori
    with pytest.raises(Exception):
        R.Tabella(intestazioni=["Tema"], righe=[["a"]], colori=["#2e7d32", None])
    with pytest.raises(Exception):
        R.Tabella(intestazioni=["Tema"], righe=[["a"]], colori=["verde"])
    with pytest.raises(Exception):
        R.Tabella(intestazioni=["Tema"], righe=[["a"]], colori=[None], colonna_colore=3)


def test_blocchi_pendenza_e_producibilita():
    esito = {"potenza_kwp": 999, "potenza_installabile_kwp": 1500,
             "pendenza": {"disponibile": True, "quota_media_m": 210, "quota_min_m": 190, "quota_max_m": 240, "pendenza_media_pct": 9.5,
                          "pendenza_p90_pct": 21, "soglia_norma_pct": 20, "soglia_prudente_pct": 15, "soglia_lettura_pct": 15,
                          "oltre_lettura_quota": 0.25, "oltre_lettura_m2": 5000, "attribuzione": "HR-DTM-5m – CNR-IRPI (CC BY 4.0)",
                          "fasce": [{"etichetta": "0–5 %", "da": 0, "quota": 0.5, "ettari": 1.0, "area_m2": 10000, "oltre_lettura": False},
                                    {"etichetta": "oltre 15 %", "da": 15, "quota": 0.25, "ettari": 0.5, "area_m2": 5000, "oltre_lettura": True}]},
             "sole": {"kwh_kwp": 1380, "energia_mwh_riferimento": 1378.6, "energia_mwh_installabile": 2070, "inclinazione": 30,
                      "orientamento": 180, "perdite_pct": 14, "anni": [2016, 2025], "n_anni": 10, "metodo": "prova", "fonte": "ERA5 (prova)",
                      "nota": "Stima indicativa, non sostituisce un calcolo di producibilità."}}
    bp = RZ.blocchi_pendenza(esito, "prudente")
    tab = next(b for b in bp if isinstance(b, R.Tabella))
    assert tab.colori == [None, "#c62828"] and "HR-DTM-5m" in tab.nota
    bs = RZ.blocchi_producibilita(esito)
    voci = {v.chiave: v.valore for v in bs[0].voci}
    assert voci["Producibilità specifica"] == "1.380 kWh/kWp all'anno"
    assert voci["Energia con la potenza di riferimento (999 kWp)"] == "1.378,6 MWh all'anno"
    assert voci["Moduli"] == "fissi, inclinati di 30° verso sud" and voci["Anni del clima"] == "2016–2025 (10 anni)"
    assert "non sostituisce" in bs[1].testo
