"""Ricerca degli atti nuovi (normativa/sorveglia.py). Campioni veri dei feed scaricati il 02/01/2027; niente rete."""
import datetime as dt
import json
import sys
from pathlib import Path

import pytest

QUI = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QUI))
httpx = pytest.importorskip("httpx")
from normativa import sorveglia as S  # noqa: E402

ARCH = json.loads((QUI.parent / "fase5-sito/sito/dati/normativa/archivio.json").read_text(encoding="utf-8"))
OGGI = dt.date(2027, 1, 20)
LOMBARDIA = ('<nav><a href="/x">D.G.R. n. 1 del 5 gennaio 2027 qualità dell\'aria</a></nav><ul><li><a href="/all/DGR%206912.pdf">dgr n. 6912 del 12 ottobre 2026 '
             '"Aggiornamento dello stato di attuazione del Piano Regionale degli Interventi per la qualità dell&#39;Aria (PRIA)"</a></li></ul>')


@pytest.mark.parametrize("testo,atteso", [
    ("LEGGE REGIONALE 11 giugno 2026, n. 13", ("legge_regionale", "13", "2026-06-11")),
    ("L.R. n. 21 del 17/12/2026", ("legge_regionale", "21", "2026-12-17")),
    ("D.G.R. 30 maggio 2016, n. 29-3386", ("dgr", "3386", "2016-05-30")),
    ("Deliberazione della Giunta regionale n. XII/5360 del 17 novembre 2025", ("dgr", "5360", "2025-11-17")),
    ("DGR n. 555/2026", ("dgr", "555", None)),
    ("Regolamento regionale 1° aprile 2026, n. 3", ("regolamento_regionale", "3", "2026-04-01")),
    ("D.D. n. 1020 del 30.11.2023", ("determinazione_regionale", "1020", "2023-11-30")),
])
def test_estremi(testo, atteso):
    a = S.atti_nel_testo(testo + " ")
    assert [(x["t"], x["n"], x["data"]) for x in a] == [atteso]


def test_atti_statali_e_date_impossibili_no():
    assert not S.atti_nel_testo("D.Lgs. 25 novembre 2024, n. 190; decreto ministeriale 21 giugno 2024; decreto legislativo n. 28 del 2011")
    assert not S.atti_nel_testo("D.G.R. n. 4 del 31/02/2026 ")


def test_chiavi_dell_archivio():
    note = S.chiavi_archivio(ARCH)
    assert len(note) > 380 and {"01-dgr-3386-2016", "11-legge_regionale-21-2026"} <= note


def test_feed_veri():
    enti = ARCH["enti"]
    corpo = (QUI / "tests/campioni/gazzetta_s3_2026-12-19.xml").read_bytes()
    voci = S._leggi_feed(corpo)
    assert len(voci) == 9 and [S.ente_da_titolo(v[0], enti) for v in voci] == ["01"] * 3 + ["09"] + ["12"] * 2 + ["13"] * 3
    assert S.da_feed(corpo, None, "GU", enti, OGGI, "https://x.it") == []          # nessuno riguarda gli argomenti
    nuovo = corpo.replace(b"Disposizioni urgenti in materia di dichiarazione", "Disposizioni sulle comunità energetiche e".encode())
    v, = S.da_feed(nuovo, None, "GU", enti, OGGI, "https://x.it")
    assert v["ente"] == "01" and v["arg"] == ["cer"] and v["e"] == "L.R. Piemonte 11 giugno 2026, n. 13" and v["u"].startswith("https://www.gazzettaufficiale.it/eli/")
    # avvisi su singoli impianti (PAS): non sono norme
    assert S.da_feed((QUI / "tests/campioni/burert_2026-12-31.xml").read_bytes(), "08", "BURERT", enti, OGGI, "https://x.it") == []


@pytest.mark.parametrize("nome,cod", [("PROVINCIA AUTONOMA DI BOLZANO", "BZ"), ("REGIONE AUTONOMA TRENTINO-ALTO ADIGE (PROVINCIA DI TRENTO)", "TN"),
                                      ("REGIONE AUTONOMA VALLE D'AOSTA", "02"), ("REGIONE AUTONOMA FRIULI-VENEZIA GIULIA", "06"), ("REGIONE EMILIA-ROMAGNA", "08")])
def test_enti(nome, cod):
    assert S.ente_da_titolo(nome + " - LEGGE", ARCH["enti"]) == cod


def test_pagina():
    v, = S.da_pagina(LOMBARDIA, "https://www.regione.lombardia.it/p", "03", "Lombardia", ["emissioni"], "PRIA", OGGI)
    assert v["u"] == "https://www.regione.lombardia.it/all/DGR%206912.pdf" and v["arg"] == ["emissioni"] and v["o"].startswith("Aggiornamento dello stato")
    sporca = '<p><a href="javascript:alert(1)">D.G.R. n. 9 del 5 gennaio 2027</a> comunità energetiche</p>'
    v, = S.da_pagina(sporca, "https://r.it/p", "03", "Lombardia", [], "P", OGGI)
    assert v["u"] == "https://r.it/p"


def cliente(risposte, chiamate=None):
    def f(r):
        if chiamate is not None:
            chiamate.append(str(r.url))
        x = risposte.get(str(r.url), "<html></html>")
        if isinstance(x, int):
            return httpx.Response(x)
        return httpx.Response(200, content=x if isinstance(x, bytes) else x.encode(), headers={"content-type": "text/html; charset=utf-8"})
    return httpx.Client(transport=httpx.MockTransport(f))


PAG = next(u for a in ARCH["argomenti"] if a["id"] == "emissioni" for n, u in a["regioni"]["03"]["p"])
VUOTO = b"<rss><channel></channel></rss>"
FEED = {u: VUOTO for u, _, _ in S.FEED}


def test_giro_pubblica_una_volta_e_assorbe():
    arch, stato = json.loads(json.dumps(ARCH)), {}
    e = S.giro(arch, stato, OGGI, cliente({**FEED, PAG: LOMBARDIA}), 0)
    assert [v["k"] for v in e["nuove"]] == ["03-dgr-6912-2026"] and e["lette"] == e["fonti"]
    d = S.indice(stato, e)
    assert d["controllato"] == "2027-01-20" and d["voci"][0]["e"] == "D.G.R. Lombardia 12 ottobre 2026, n. 6912"
    assert S.giro(arch, stato, OGGI, cliente({**FEED, PAG: LOMBARDIA}), 0)["nuove"] == [] and len(stato["voci"]) == 1
    # l'atto entra nell'archivio controllato: sparisce dalle novità
    arch["atti"]["x-prova"] = {"e": "D.G.R. Lombardia 12 ottobre 2026, n. XII/6912", "t": "dgr", "s": "vigente"}
    next(a for a in arch["argomenti"] if a["id"] == "emissioni")["regioni"]["03"]["a"].append("x-prova")
    S.giro(arch, stato, OGGI, cliente({**FEED, PAG: LOMBARDIA}), 0)
    assert stato["voci"] == {}


def test_giro_nascoste_vecchie_e_fonti_giu():
    stato = {"nascoste": ["03-dgr-6912-2026"]}
    assert S.giro(ARCH, stato, OGGI, cliente({**FEED, PAG: LOMBARDIA}), 0)["nuove"] == []
    vecchia = LOMBARDIA.replace("12 ottobre 2026", "12 ottobre 2025")
    assert S.giro(ARCH, {}, OGGI, cliente({**FEED, PAG: vecchia}), 0)["nuove"] == []
    chiamate = []
    e = S.giro(ARCH, {}, OGGI, cliente({**FEED, PAG: "<title>Radware Captcha Page</title>" + LOMBARDIA}, chiamate), 0)
    assert e["nuove"] == [] and "anti-robot" in e["errori"][PAG] and chiamate.count(PAG) == 1     # non si riprova né si aggira
    assert S.giro(ARCH, {}, OGGI, cliente({**FEED, PAG: 503}), 0)["lette"] == e["fonti"] - 1


def test_solo_anno_non_alla_prima_lettura():
    stato, pag = {}, "<p>DGR n. 7/2027 sulle comunità energetiche rinnovabili</p>"
    assert S.giro(ARCH, stato, OGGI, cliente({**FEED, PAG: pag}), 0)["nuove"] == []
    altra = pag + "<p>DGR n. 8/2027 sulle comunità energetiche rinnovabili</p>"
    assert [v["k"] for v in S.giro(ARCH, stato, OGGI, cliente({**FEED, PAG: altra}), 0)["nuove"]] == ["03-dgr-8-2027"]
