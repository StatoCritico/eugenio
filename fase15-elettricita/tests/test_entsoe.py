"""ENTSO-E A75 per zona (04/12/2026): lettura dell'XML, archivio e fonti per zona nei file di «Carichi elettrici»."""
import datetime as dt
import json

import pytest

from elettricita import carichi as C
from elettricita import entsoe as E

NS = "urn:iec62325.351:tc57wg16:451-6:generationloaddocument:3:0"


def _ts(psr, valori, inizio="2026-10-31T23:00Z", fine=None, passo="PT15M", out=False, curva="A01", salta=()):
    dom = "outBiddingZone_Domain.mRID" if out else "inBiddingZone_Domain.mRID"
    n = len(valori)
    fine = fine or (dt.datetime.fromisoformat(inizio.replace("Z", "+00:00")) + dt.timedelta(minutes=15 * n)).strftime("%Y-%m-%dT%H:%MZ")
    punti = "".join(f"<Point><position>{i + 1}</position><quantity>{v}</quantity></Point>"
                    for i, v in enumerate(valori) if i + 1 not in salta)
    return (f"<TimeSeries><mRID>1</mRID><{dom} codingScheme='A01'>10Y1001A1001A75E</{dom}><curveType>{curva}</curveType>"
            f"<MktPSRType><psrType>{psr}</psrType></MktPSRType><Period><timeInterval><start>{inizio}</start>"
            f"<end>{fine}</end></timeInterval><resolution>{passo}</resolution>{punti}</Period></TimeSeries>")


def _doc(*ts):
    return f"<GL_MarketDocument xmlns='{NS}'><mRID>x</mRID>{''.join(ts)}</GL_MarketDocument>".encode()


def test_lettura_xml_solo_produzione_e_curva_a03():
    r = E.leggi_xml(_doc(_ts("B16", [10, 20, 30]), _ts("B10", [5, 5, 5], out=True),
                         _ts("B04", [100, 0, 0], curva="A03", salta=(2, 3))))
    assert [(p, v) for _, p, v in r if p == "B16"] == [("B16", 10.0), ("B16", 20.0), ("B16", 30.0)]
    assert not any(p == "B10" for _, p, _ in r)                    # consumo dei pompaggi: fuori
    assert [v for _, p, v in r if p == "B04"] == [100.0, 100.0, 100.0]    # A03: i punti mancanti ripetono
    assert r[0][0] == dt.datetime(2026, 10, 31, 23, 0, tzinfo=dt.timezone.utc)


def test_nessun_dato_e_errori():
    ack = (b"<Acknowledgement_MarketDocument xmlns='urn:iec62325.351:tc57wg16:451-1:acknowledgementdocument:7:0'>"
           b"<Reason><code>999</code><text>No matching data found</text></Reason></Acknowledgement_MarketDocument>")
    assert E.leggi_xml(ack) == []
    with pytest.raises(E.ErroreEntsoe):
        E.leggi_xml(ack.replace(b"999", b"A59").replace(b"No matching data found", b"Invalid query"))


def test_scarica_senza_token(tmp_path):
    with pytest.raises(E.ErroreEntsoe):
        E.scarica(tmp_path, [(2026, 11)], "")


def test_archivio_e_fonti_per_zona(tmp_path, monkeypatch):
    # un mese finto (novembre 2026, 4 quarti d'ora) per la Sicilia: FV 300, eolico 200+100, gas 400, accumuli fuori
    t0, _ = C._griglia(2026, 11)
    ini = t0.strftime("%Y-%m-%dT%H:%MZ")
    xml = _doc(_ts("B16", [300] * 4, ini), _ts("B19", [200] * 4, ini), _ts("B18", [100] * 4, ini),
               _ts("B04", [400] * 4, ini), _ts("B25", [50] * 4, ini))
    monkeypatch.setattr(E, "scarica_mese", lambda token, zona, a, m: E.leggi_xml(xml) if zona == "SICI" else [])
    es = E.scarica(tmp_path / "entsoe", [(2026, 11)], "token-finto", pausa=0)
    assert es["scaricati"] == ["SICI 2026-11"] and len(es["vuoti"]) == 6
    assert "token" not in (tmp_path / "entsoe" / "A75_SICI_2026-11.json").read_text()
    car = {"SICI": [1200.0] * 4 + [None] * 2876}
    fz, passo = C.fonti_zone(tmp_path / "entsoe", "2026-11", t0, 2880, car)
    s = fz["SICI"]
    assert passo == 15 and s["fv"][0] == 300 and s["eol"][0] == 300 and s["termo"][0] == 400 and s["bio"][0] == 0
    assert s["saldo"][0] == 1200 - 1000                         # richiesta meno produzione (accumuli nel saldo)
    assert s["fv"][5] is None


def test_costruisci_carichi_con_entsoe(tmp_path):
    arch = tmp_path / "arch"
    arch.mkdir()
    t0, n = C._griglia(2026, 11)
    loc = [t0 + i * C.QUARTO for i in range(8)]
    dati = [[t.astimezone(C.ROMA).strftime("%Y-%m-%dT%H:%M:%S"), 1000.0 + i, z]
            for i, t in enumerate(loc) for z in ("Sicily", "North")]
    (arch / "TotalLoad_2026-11.json").write_text(json.dumps(
        {"Columns": {"Date": "s", "Total Load [MW]": "n", "Bidding Zone": "s"}, "Data": dati}))
    ent = tmp_path / "entsoe"
    ent.mkdir()
    righe = [[t.strftime("%Y-%m-%dT%H:%MZ"), p, v] for t in loc for p, v in (("B16", 300), ("B04", 500))]
    (ent / "A75_SICI_2026-11.json").write_text(json.dumps({"zona": "SICI", "mese": "2026-11", "righe": righe}))
    out = tmp_path / "out"
    C.costruisci_carichi(arch, out, ent)
    ix = json.loads((out / "indice.json").read_text())
    assert ix["mesi"][0]["fonti_zone"] == ["SICI"] and "ENTSO-E" in ix["fonte_zone"]
    fz = json.loads((out / "fonti_zone_2026-11.json").read_text())
    assert fz["zone"]["SICI"]["fv"][0] == 300 and fz["zone"]["SICI"]["saldo"][0] == 1000 - 800


def test_un_mese_che_non_risponde_non_ferma_gli_altri(tmp_path, monkeypatch):
    # (05/12/2026) «ENTSO-E ha risposto 599 per SICI 2022-01» fermava tutto il giro: ora quel mese resta senza file
    def finto(token, zona, a, m):
        if zona == "SICI" and (a, m) == (2022, 1):
            raise E.ErroreEntsoe("ENTSO-E ha risposto 599 per SICI 2022-01")
        return [(dt.datetime(a, m, 1, tzinfo=dt.timezone.utc), "B16", 1.0)]
    monkeypatch.setattr(E, "scarica_mese", finto)
    es = E.scarica(tmp_path, [(2022, 1), (2022, 2)], "token-finto", pausa=0)
    assert es["falliti"] == ["SICI 2022-01: ENTSO-E ha risposto 599 per SICI 2022-01"]
    assert len(es["scaricati"]) == 13 and not (tmp_path / "A75_SICI_2022-01.json").exists()
    es = E.scarica(tmp_path, [(2022, 1), (2022, 2)], "token-finto", pausa=0)    # giro dopo: solo quello mancante
    assert es["richieste"] == 1 and es["falliti"]


def test_token_rifiutato_e_troppi_errori_di_fila_fermano(tmp_path, monkeypatch):
    def token(*_):
        raise E.TokenRifiutato("token ENTSO-E rifiutato (401)")
    monkeypatch.setattr(E, "scarica_mese", token)
    with pytest.raises(E.TokenRifiutato):
        E.scarica(tmp_path, [(2022, 1)], "token-finto", pausa=0)

    def giu(*_):
        raise E.ErroreEntsoe("ENTSO-E non raggiungibile")
    monkeypatch.setattr(E, "scarica_mese", giu)
    with pytest.raises(E.ErroreEntsoe, match="di fila"):
        E.scarica(tmp_path, [(2022, 1), (2022, 2)], "token-finto", pausa=0)


def test_599_si_riprova(monkeypatch):
    import io
    import urllib.error
    chiamate = []

    def apri(req, timeout):
        chiamate.append(1)
        if len(chiamate) == 1:
            raise urllib.error.HTTPError("u", 599, "x", {}, io.BytesIO(b""))
        return io.BytesIO(_doc(_ts("B16", [1, 2])))
    monkeypatch.setattr(E.urllib.request, "urlopen", apri)
    monkeypatch.setattr(E.time, "sleep", lambda s: None)
    assert len(E.scarica_mese("t", "SICI", 2022, 1)) == 2 and len(chiamate) == 2


def test_tempo_scaduto_nella_lettura_si_riprova_e_poi_mese_fallito(tmp_path, monkeypatch):
    """(19/12/2026) Email delle 06:37 del 19/12 «TimeoutError: The read operation timed out»: il tempo scaduto durante
    la lettura (e connessioni interrotte, risposte troncate) si riprova; se non passa il mese va fra i «falliti» e il giro
    continua con gli altri mesi, senza eccezioni verso il worker (quindi senza email)."""
    import http.client
    import io
    chiamate = []

    class Lento:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self): raise TimeoutError("The read operation timed out")

    def apri(req, timeout):
        chiamate.append(1)
        if len(chiamate) == 1:
            return Lento()
        return io.BytesIO(_doc(_ts("B16", [1, 2])))
    monkeypatch.setattr(E.urllib.request, "urlopen", apri)
    monkeypatch.setattr(E.time, "sleep", lambda s: None)
    assert len(E.scarica_mese("t", "SICI", 2022, 1)) == 2 and len(chiamate) == 2

    for errore in (TimeoutError("lento"), ConnectionResetError("reset"), http.client.IncompleteRead(b"")):
        def sempre(req, timeout, errore=errore):
            raise errore
        monkeypatch.setattr(E.urllib.request, "urlopen", sempre)
        with pytest.raises(E.ErroreEntsoe):
            E.scarica_mese("t", "SICI", 2022, 1)

    def finto(token, zona, a, m):
        if (zona, a, m) == ("SICI", 2022, 1):
            raise E.ErroreEntsoe("ENTSO-E non ha risposto in tempo per produzione 2022-01 (TimeoutError)")
        return []
    monkeypatch.setattr(E, "scarica_mese", finto)
    es = E.scarica(tmp_path, [(2022, 1), (2022, 2)], "t")
    assert any("SICI 2022-01" in f for f in es["falliti"]) and es["interrotto"] is False
