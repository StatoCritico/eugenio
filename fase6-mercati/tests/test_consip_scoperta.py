"""Consip da solo (07/12/2026): l'indirizzo del file «EE22 - Corrispettivi - MMAA» si trova dalla scheda
dell'iniziativa su acquistinretepa.it; se non si trova, si usa l'indirizzo del TOML con un avviso.

Le risposte dei servizi sono campioni VERI presi il 07/12/2026 (tests/campioni/consip_ee22/): se mancano, le prove
che li usano si saltano. Nessuna prova va in rete."""
from __future__ import annotations

import json
import logging
from pathlib import Path

import httpx
import pytest

from mercati_energia import listini

CAMPIONI = Path(__file__).parent / "campioni" / "consip_ee22"
PAGINA = "https://www.acquistinretepa.it/opencms/acquista/scheda_iniziativa.html?idIniziativa=007a516c9f88978f"
CERCA = "EE22 - Corrispettivi"


def _campione(nome: str) -> dict:
    p = CAMPIONI / nome
    if not p.exists():
        pytest.skip(f"manca il campione vero {p.name}: va preso dal browser (strumenti di sviluppo › Rete)")
    return json.loads(p.read_text(encoding="utf-8"))


def _client_finto(risposte: dict, chiamate: list) -> httpx.Client:
    """Client che risponde con i campioni veri, per percorso; registra le chiamate."""
    def gestore(req: httpx.Request) -> httpx.Response:
        chiamate.append((req.method, req.url.path, req.content))
        for prefisso, corpo in risposte.items():
            if req.url.path.startswith(prefisso):
                return httpx.Response(200, json=corpo)
        return httpx.Response(404)
    return httpx.Client(transport=httpx.MockTransport(gestore))


def _risposte() -> dict:
    return {"/vetrineservices/geDettagliotIniziativaDummy/": _campione("dettaglio_iniziativa.json"),
            "/vetrineservices/getLottiFiltered": _campione("lotti.json"),
            "/vetrineservices/getDocumentiLotto/": _campione("documenti_lotto.json")}


def test_campioni_veri_hanno_la_forma_attesa():
    d = _campione("dettaglio_iniziativa.json")["payload"]
    assert d["nmIniziativa"] == "Energia elettrica 22" and d["codiceSigef"] == "2773"
    assert len(_campione("lotti.json")["payload"]["listaLotti"]) == 17


def test_scegli_corrispettivi_dal_campione_vero():
    doc = listini.scegli_corrispettivi(_campione("documenti_lotto.json"), CERCA)
    assert doc == {"nome": "EE22 - Corrispettivi - 1126.xlsx", "link": "/vetrineservices/getDocument?id=bfaeb8e72d571ba1",
                   "mese": "2026-11"}
    assert listini.scegli_corrispettivi(_campione("documenti_lotto.json"), "EE22 - Capitolato") is None


def test_scegli_corrispettivi_il_piu_recente():
    """Sul campione vero si aggiunge un secondo file più vecchio e uno di dicembre: vince il mese più recente."""
    d = _campione("documenti_lotto.json")
    docs = d["payload"]["lotti"][0]["documenti"]
    vero = next(x for x in docs if x["fileName"].startswith(CERCA))
    docs.append({**vero, "fileName": "EE22 - Corrispettivi - 1026.xlsx", "fileLink": "/vetrineservices/getDocument?id=a1"})
    docs.append({**vero, "fileName": "EE22 - Corrispettivi - 1226.xlsx", "fileLink": "/vetrineservices/getDocument?id=b2"})
    assert listini.scegli_corrispettivi(d, CERCA)["mese"] == "2026-12"


def test_trova_consip_con_i_campioni_veri():
    chiamate = []
    with _client_finto(_risposte(), chiamate) as c:
        doc = listini.trova_consip(PAGINA, CERCA, client=c)
    assert doc == {"nome": "EE22 - Corrispettivi - 1126.xlsx", "mese": "2026-11",
                   "url": "https://www.acquistinretepa.it/vetrineservices/getDocument?id=bfaeb8e72d571ba1"}
    assert [p for _, p, _ in chiamate] == ["/vetrineservices/geDettagliotIniziativaDummy/007a516c9f88978f",
                                          "/vetrineservices/getLottiFiltered",
                                          "/vetrineservices/getDocumentiLotto/f58d23644d4ecdb6"]
    assert json.loads(chiamate[1][2])["idIniziativaDummy"] == "20cc10516b3099f0"


def test_trova_consip_rifiuta_link_fuori_dal_sito():
    r = _risposte()
    r["/vetrineservices/getDocumentiLotto/"]["payload"]["lotti"][0]["documenti"][0]["fileLink"] = "https://altro.it/x"
    with _client_finto(r, []) as c, pytest.raises(ValueError):
        listini.trova_consip(PAGINA, CERCA, client=c)


def test_pagina_senza_id():
    with pytest.raises(ValueError):
        listini.trova_consip("https://www.acquistinretepa.it/opencms/acquista/scheda_iniziativa.html", CERCA)


def _fonte() -> dict:
    return {"id": "consip-ee22", "url": "https://www.acquistinretepa.it/vetrineservices/getDocument?id=toml",
            "pagina": PAGINA, "cerca": CERCA}


def test_indirizzo_dalla_scheda(monkeypatch):
    risposte = _risposte()
    monkeypatch.setattr(listini, "_client", lambda **kw: _client_finto(risposte, []))
    url, nome = listini.indirizzo(_fonte())
    assert url.endswith("getDocument?id=bfaeb8e72d571ba1") and nome == "EE22 - Corrispettivi - 1126.xlsx"


def test_indirizzo_ripiego_sul_toml_se_la_scheda_non_risponde(monkeypatch, caplog):
    monkeypatch.setattr(listini, "_client", lambda **kw: _client_finto({}, []))     # tutto 404
    with caplog.at_level(logging.WARNING, logger="mercati_energia.listini"):
        url, nome = listini.indirizzo(_fonte())
    assert url == _fonte()["url"] and nome == "getDocument"
    assert "uso l'indirizzo del TOML" in caplog.text


def test_indirizzo_ripiego_se_nessun_file_del_mese(monkeypatch, caplog):
    r = _risposte()
    r["/vetrineservices/getDocumentiLotto/"]["payload"]["lotti"][0]["documenti"] = []
    monkeypatch.setattr(listini, "_client", lambda **kw: _client_finto(r, []))
    with caplog.at_level(logging.WARNING, logger="mercati_energia.listini"):
        url, _ = listini.indirizzo(_fonte())
    assert url == _fonte()["url"] and "nessun «EE22 - Corrispettivi - MMAA»" in caplog.text


def test_indirizzo_senza_pagina_usa_il_toml():
    assert listini.indirizzo({"id": "x", "url": "https://a/b/listini.zip"}) == ("https://a/b/listini.zip", "listini.zip")


def test_fonti_legge_pagina_e_cerca_dal_toml_vero():
    conv = Path(__file__).resolve().parents[1] / "convenzioni"
    f = next(x for x in listini.fonti(conv) if x["id"] == "consip-ee22")
    assert f["pagina"] == PAGINA and f["cerca"] == CERCA and f["url"].startswith("https://www.acquistinretepa.it/")
