"""Testi sugli anni tipo del CTI dopo la risposta del CTI (04/12/2026): indicatori sintetici pubblicati con
l'attribuzione obbligatoria (CTI e https://try.cti2000.it/), non CC BY; nessun dato degli anni tipo consultabile."""
from pathlib import Path

SITO = Path(__file__).resolve().parents[1] / "sito"
FILE = ["cti_legge10.js", "metodo.html", "faq.html", "licenza.html", "sitografia.html", "EUGENIO_PER_AGENTI.md"]


def test_niente_piu_attesa_della_risposta_del_cti():
    for nome in FILE:
        t = (SITO / nome).read_text(encoding="utf-8")
        assert "finché il CTI non risponde" not in t, nome
        assert "solo citazione" not in t.lower(), nome


def test_attribuzione_obbligatoria_con_indirizzo():
    for nome in FILE:
        t = (SITO / nome).read_text(encoding="utf-8")
        assert "https://try.cti2000.it/" in t, nome
        assert "ttribuzione obbligatoria" in t, nome


def test_nessun_dato_degli_anni_tipo_nei_file_della_pagina():
    js = (SITO / "cti_legge10.js").read_text(encoding="utf-8")
    assert "nel CSV né nel report" in js and "Questi valori non" in js
