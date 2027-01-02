"""Lavoro «normativa» del worker: file pubblicato, email, voce nascosta (02/01/2027). Niente rete."""
import json
import sys
from pathlib import Path

import pytest

RADICE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RADICE / "fase21-archivio-normativo"))
httpx = pytest.importorskip("httpx")
from normativa import sorveglia as S  # noqa: E402
from servizio import config as C, normativa_novita as N  # noqa: E402


@pytest.fixture
def prova(tmp_path, monkeypatch):
    sito = tmp_path / "sito"
    (sito / "normativa").mkdir(parents=True)
    (sito / "normativa/archivio.json").write_bytes((RADICE / "fase5-sito/sito/dati/normativa/archivio.json").read_bytes())
    monkeypatch.setattr(C, "SITO_DATI", sito)
    monkeypatch.setattr(C, "NORMATIVA_SITO", sito / "normativa_novita")
    monkeypatch.setattr(C, "NORMATIVA_DATI", tmp_path / "dati")
    monkeypatch.setattr(S.time, "sleep", lambda s: None)
    monkeypatch.setattr(S, "RECENTE_GAZZETTA", 100000)
    posta = []
    monkeypatch.setattr(N.avvisi, "invia", lambda o, t, *a: posta.append((o, t)) or True)
    return posta


def cliente(codice=200):
    gu = (RADICE / "fase21-archivio-normativo/tests/campioni/gazzetta_s3_2026-12-19.xml").read_bytes().replace(
        b"Disposizioni urgenti in materia di dichiarazione", "Disposizioni sulle comunità energetiche e".encode())
    return httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(codice, content=gu if "rss/S3" in str(r.url) else b"<rss/>")))


def test_pubblica_avvisa_e_nasconde(prova):
    e = N.aggiorna(cliente())
    assert e["nuove"] == ["01-legge_regionale-13-2026"]
    p = C.NORMATIVA_SITO / "indice.json"
    assert json.loads(p.read_text())["voci"][0]["ente"] == "01"
    assert len(prova) == 1 and "normativa-nascondi 01-legge_regionale-13-2026" in prova[0][1]
    N.aggiorna(cliente())
    assert len(prova) == 1                                     # niente email se non c'è niente di nuovo
    N.nascondi("01-legge_regionale-13-2026")
    assert json.loads(p.read_text())["voci"] == []
    assert N.aggiorna(cliente())["nuove"] == []


def test_rete_giu_lascia_l_elenco(prova):
    N.aggiorna(cliente())
    prima = (C.NORMATIVA_SITO / "indice.json").read_bytes()
    with pytest.raises(RuntimeError):
        N.aggiorna(cliente(503))
    assert (C.NORMATIVA_SITO / "indice.json").read_bytes() == prima


def test_worker_e_configurazione():
    s = (RADICE / "fase4-server/servizio/worker.py").read_text(encoding="utf-8")
    assert '"normativa": normativa, "normativa-nascondi": normativa_nascondi' in s and "C.NORMATIVA_GIORNI" in s
    assert set(C.NORMATIVA_GIORNI) <= set(range(7)) and 0 <= C.NORMATIVA_ORA <= 23
