"""Intensità di carbonio e flussi tra le zone (10/12/2026): lettura della A11 (campione vero), archivio dei flussi,
flow-tracing su casi calcolabili a mano, conservazione dell'energia e delle emissioni, file della pagina."""
import datetime as dt
import json
import random
from pathlib import Path

import pytest

from elettricita import carichi as C
from elettricita import entsoe as E
from elettricita import intensita as I

UTC = dt.timezone.utc
CAMPIONE = Path(__file__).with_name("campioni") / "A11_DK1_GB_vero.xml"
GB, DK1 = "10YGB----------A", "10YDK-1--------W"


# ------------------------------------------------------------------------------------------- lettura A11 (campione vero)
def test_lettura_a11_campione_vero():
    r = E.leggi_flussi_xml(CAMPIONE.read_bytes())
    # tre TimeSeries: 20/12 17:00 → 22/12 08:00 (39 ore), 22/12 09:00 → 11:00 (2), 22/12 13:00 → 16:00 (3)
    assert len(r) == 44
    assert {(d, f) for _, d, f, _ in r} == {(GB, DK1)}                 # entra in GB, esce da DK1
    assert r[0] == (dt.datetime(2023, 12, 20, 17, tzinfo=UTC), GB, DK1, 1362.0)
    assert r[1][3] == 102.0
    ore = [t for t, *_ in r]
    assert ore == sorted(ore) and len(set(ore)) == 44
    assert dt.datetime(2023, 12, 22, 8, tzinfo=UTC) not in ore      # buco tra la prima e la seconda serie
    assert dt.datetime(2023, 12, 22, 12, tzinfo=UTC) not in ore      # buco tra la seconda e la terza
    assert ore[-1] == dt.datetime(2023, 12, 22, 15, tzinfo=UTC)


def test_netti_dai_due_versi():
    andata = E.leggi_flussi_xml(CAMPIONE.read_bytes())               # DK1 → GB
    t0 = andata[0][0]
    ritorno = [(t0, DK1, GB, 300.0), (t0 + dt.timedelta(hours=1), DK1, GB, 500.0), (t0, "ALTRO", GB, 999.0)]
    n = dict(E.netti(andata, ritorno, DK1, GB))
    assert n[t0] == 1362.0 - 300.0                                   # netto da DK1 verso GB
    assert n[t0 + dt.timedelta(hours=1)] == 102.0 - 500.0            # negativo = da GB verso DK1
    assert len(n) == 44                                              # la riga con un dominio diverso è scartata


def test_a11_nessun_dato_e_errore():
    ack = (b"<Acknowledgement_MarketDocument xmlns='urn:iec62325.351:tc57wg16:451-1:acknowledgementdocument:7:0'>"
           b"<Reason><code>999</code><text>No matching data found</text></Reason></Acknowledgement_MarketDocument>")
    assert E.leggi_flussi_xml(ack) == []
    with pytest.raises(E.ErroreEntsoe):
        E.leggi_flussi_xml(ack.replace(b"999", b"A59").replace(b"No matching data found", b"Invalid query"))


# ------------------------------------------------------------------------------------------- scaricamento dei flussi
def _finto_flusso(dati, falliti=()):
    """scarica_flusso finto: dati[(fuori, dentro)] = MW costanti per le prime 2 ore del mese; falliti = collegamenti in
    errore."""
    def f(token, dentro, fuori, a, m, cosa="", tentativi=3):
        if cosa in falliti:
            raise E.ErroreEntsoe(f"ENTSO-E ha risposto 503 per {cosa} {a}-{m:02d}")
        v = dati.get((fuori, dentro))
        t0, _ = E._limiti_mese(a, m)
        return [] if v is None else [(t0 + dt.timedelta(hours=h), dentro, fuori, v) for h in range(2)]
    return f


def test_scarica_flussi_coppie_vuoti_e_falliti(tmp_path, monkeypatch):
    Z, X = E.EIC, E.EIC_ESTERI
    dati = {(Z["NORD"], Z["CNOR"]): 1000.0, (Z["CNOR"], Z["NORD"]): 200.0,
            (X["AT"], X["IT"]): 300.0}                               # Austria: risponde solo l'Italia intera
    monkeypatch.setattr(E, "scarica_flusso", _finto_flusso(dati, falliti={"CH-NORD"}))
    es = E.scarica_flussi(tmp_path, [(2026, 10)], "token-segreto", pausa=0)
    assert es["falliti"] == ["CH-NORD 2026-10: ENTSO-E ha risposto 503 per CH-NORD 2026-10"]
    assert sorted(es["scaricati"]) == ["AT-NORD 2026-10", "NORD-CNOR 2026-10"]
    d = json.loads((tmp_path / "A11_NORD-CNOR_2026-10.json").read_text())
    assert d["da"] == "NORD" and d["a"] == "CNOR" and [v for _, v in d["righe"]] == [800.0, 800.0]
    at = json.loads((tmp_path / "A11_AT-NORD_2026-10.json").read_text())
    assert at["coppia"] == [X["AT"], X["IT"]] and at["righe"][0][1] == 300.0      # seconda coppia provata
    vuoto = json.loads((tmp_path / "A11_GR-SUD_2026-10.json").read_text())        # mese passato senza dati: scritto vuoto
    assert vuoto["coppia"] is None and vuoto["righe"] == []
    assert not (tmp_path / "A11_CH-NORD_2026-10.json").exists()                   # fallito: si riprova
    assert "token" not in "".join(f.read_text() for f in tmp_path.glob("*.json"))
    # giro dopo: solo il collegamento fallito (2 richieste per ognuna delle sue 2 coppie, se vuote)
    monkeypatch.setattr(E, "scarica_flusso", _finto_flusso(dati))
    es = E.scarica_flussi(tmp_path, [(2026, 10)], "token-segreto", pausa=0)
    assert es["richieste"] == 4 and es["vuoti"] == ["CH-NORD 2026-10"]
    # mese da rifare senza dati: nessun file (si riprova domani)
    es = E.scarica_flussi(tmp_path / "b", [(2026, 12)], "t", rifai={"2026-12"}, pausa=0)
    assert not list((tmp_path / "b").glob("A11_GR-SUD_*")) and "GR-SUD 2026-12" in es["vuoti"]


def test_scarica_flussi_token_e_massimo(tmp_path, monkeypatch):
    with pytest.raises(E.ErroreEntsoe):
        E.scarica_flussi(tmp_path, [(2026, 10)], "")

    def rifiutato(*a, **k):
        raise E.TokenRifiutato("token ENTSO-E rifiutato (401)")
    monkeypatch.setattr(E, "scarica_flusso", rifiutato)
    with pytest.raises(E.TokenRifiutato):
        E.scarica_flussi(tmp_path, [(2026, 10)], "t", pausa=0)
    monkeypatch.setattr(E, "scarica_flusso", _finto_flusso({}))
    es = E.scarica_flussi(tmp_path, [(2026, 10)], "t", pausa=0, massimo=5)
    assert es["interrotto"] and es["richieste"] <= 5


def test_richiesta_a11_senza_token_nei_messaggi(monkeypatch):
    import io
    import urllib.error
    visti = []

    def apri(req, timeout):
        visti.append(req.full_url)
        raise urllib.error.HTTPError(req.full_url, 503, "x", {}, io.BytesIO(b""))
    monkeypatch.setattr(E.urllib.request, "urlopen", apri)
    monkeypatch.setattr(E.time, "sleep", lambda s: None)
    with pytest.raises(E.ErroreEntsoe) as e:
        E.scarica_flusso("segreto", E.EIC["CNOR"], E.EIC["NORD"], 2026, 10, "NORD-CNOR")
    assert "segreto" not in str(e.value) and len(visti) == 3
    assert "documentType=A11" in visti[0] and "in_Domain=10Y1001A1001A70O" in visti[0] and "out_Domain=10Y1001A1001A73I" in visti[0]


# ------------------------------------------------------------------------------------------- fattori
def test_fattori_ispra():
    F = I.fattori()
    assert F["base"] == "netta"
    assert I.fattore(F, "B04", 2024) == 380.0 and I.fattore(F, "B05", 2023) == 1023.2      # Tabella 1.9
    assert I.fattore(F, "B04", 2030) == 380.0 and I.fattore(F, "B04", 2019) == 380.9       # anno più vicino
    L = I.fattori("lorda")
    assert I.fattore(L, "B04", 2024) == 370.6 and I.fattore(L, "B06", 2022) == 536.6       # Tabella 1.8
    for p in ("B01", "B09", "B10", "B11", "B12", "B14", "B15", "B16", "B18", "B19"):
        assert I.fattore(F, p, 2025) == 0.0, p
    assert I.fattore(F, "B25", 2025) is None                                               # accumuli: non produzione
    assert set(F["esteri"]) == {"FR", "CH", "AT", "SI", "GR", "ME", "MT", "COR"}
    assert F["esteri"]["COR"]["g_kwh"] == F["esteri"]["FR"]["g_kwh"]
    assert all(v["fonte"] for v in F["esteri"].values())
    with pytest.raises(ValueError):
        I.fattori("altro")


# ------------------------------------------------------------------------------------------- flow-tracing
def _bilancio(nodi, P, e, flussi, c):
    """Emissioni della produzione = emissioni del consumo (consumo = produzione + entrate − uscite)."""
    ent = {n: 0.0 for n in nodi}
    usc = {n: 0.0 for n in nodi}
    for a, b, v in flussi:
        if v < 0:
            a, b, v = b, a, -v
        usc[a] += v
        ent[b] += v
    cons = {n: P.get(n, 0.0) + ent[n] - usc[n] for n in nodi}
    prodotte = sum(P.get(n, 0.0) * e.get(n, 0.0) for n in nodi)
    consumate = sum(cons[n] * (c[n] or 0.0) for n in nodi)
    return cons, prodotte, consumate


def test_traccia_a_mano():
    # A produce 100 MW a 800 g/kWh, B 100 MW a 0; A manda 50 MW a B.
    # c_A = 800; c_B = (100·0 + 50·800) / 150 = 266,67. Consumi: A 50, B 150 → 50·800 + 150·266,67 = 80.000 = 100·800
    nodi, P, e, f = ["A", "B"], {"A": 100.0, "B": 100.0}, {"A": 800.0, "B": 0.0}, [("A", "B", 50.0)]
    c = I.traccia(nodi, P, e, f)
    assert c["A"] == pytest.approx(800.0) and c["B"] == pytest.approx(800 / 3)
    cons, prod, consm = _bilancio(nodi, P, e, f, c)
    assert cons == {"A": 50.0, "B": 150.0} and consm == pytest.approx(prod) == 80000.0
    # stesso caso col verso scritto al contrario (MW negativi)
    assert I.traccia(nodi, P, e, [("B", "A", -50.0)])["B"] == pytest.approx(800 / 3)


def test_traccia_catena_con_estero_e_transito():
    # Estero X (50 g/kWh) manda 300 MW a N; N (produzione 1000 a 400) manda 500 a M; M (200 a 0) manda 100 a S;
    # S non produce. c_N = (1000·400 + 300·50) / 1300 = 319,23; c_M = (500·c_N) / 700; c_S = c_M (solo transito)
    nodi = ["X", "N", "M", "S"]
    P, e = {"X": 300.0, "N": 1000.0, "M": 200.0}, {"X": 50.0, "N": 400.0, "M": 0.0}
    f = [("X", "N", 300.0), ("N", "M", 500.0), ("M", "S", 100.0)]
    c = I.traccia(nodi, P, e, f)
    cn = (1000 * 400 + 300 * 50) / 1300
    assert c["N"] == pytest.approx(cn) and c["M"] == pytest.approx(500 * cn / 700) and c["S"] == pytest.approx(c["M"])
    assert c["X"] == pytest.approx(50.0)
    cons, prod, consm = _bilancio(nodi, P, e, f, c)
    assert cons["X"] == 0 and consm == pytest.approx(prod)


def test_traccia_nodo_senza_entrate_e_anello():
    c = I.traccia(["A", "B", "Z"], {"A": 10.0}, {"A": 100.0}, [("A", "B", 5.0)])
    assert c["Z"] is None and c["B"] == pytest.approx(100.0)
    # anello A → B → C → A: conservazione con flussi qualunque (purché i consumi non siano negativi)
    rnd = random.Random(7)
    for _ in range(50):
        nodi = ["A", "B", "C", "D"]
        P = {n: rnd.uniform(100, 1000) for n in nodi}
        e = {n: rnd.choice([0.0, 380.0, 1000.0, rnd.uniform(0, 900)]) for n in nodi}
        f = [("A", "B", rnd.uniform(-90, 90)), ("B", "C", rnd.uniform(-90, 90)), ("C", "A", rnd.uniform(-90, 90)),
             ("C", "D", rnd.uniform(-90, 90))]
        c = I.traccia(nodi, P, e, f)
        cons, prod, consm = _bilancio(nodi, P, e, f, c)
        assert min(cons.values()) > 0 and consm == pytest.approx(prod, rel=1e-9)
        assert min(e.values()) - 1e-9 <= min(c.values()) and max(c.values()) <= max(e.values()) + 1e-9


# ------------------------------------------------------------------------------------------- mese intero
def _archivio(tmp: Path, ore: int = 3) -> tuple[Path, dt.datetime]:
    """Archivio ENTSO-E finto di novembre 2026 (prime `ore` ore): ogni zona produce 1000 MW di gas (B04, 380 g/kWh netti)
    tranne la Sardegna, 1000 MW di eolico (B19) e il Nord, 500 MW di gas e 500 di fotovoltaico; 400 MW dalla Francia al
    Nord, 200 MW dalla Sardegna al Centro-Sud, gli altri collegamenti a zero. Righe ogni 15 minuti, accumuli (B25) fuori."""
    ent = tmp / "entsoe"
    ent.mkdir(parents=True, exist_ok=True)
    t0, _ = C._griglia(2026, 11)
    quarti = [t0 + dt.timedelta(minutes=15 * k) for k in range(4 * ore)]
    for z in E.EIC:
        mix = {"NORD": [("B04", 500), ("B16", 500)], "SARD": [("B19", 1000)]}.get(z, [("B04", 1000)])
        righe = [[t.strftime("%Y-%m-%dT%H:%MZ"), p, v] for t in quarti for p, v in mix + [("B25", 77)]]
        (ent / f"A75_{z}_2026-11.json").write_text(json.dumps({"zona": z, "mese": "2026-11", "righe": righe}))
    for cid, (da, a, _) in E.COLLEGAMENTI.items():
        v = {"FR-NORD": 400.0, "SARD-CSUD": 200.0}.get(cid, 0.0)
        righe = [[t.strftime("%Y-%m-%dT%H:%MZ"), v] for t in quarti]
        (ent / f"A11_{cid}_2026-11.json").write_text(json.dumps({"collegamento": cid, "da": da, "a": a, "righe": righe}))
    return ent, t0


def test_intensita_mese_a_mano(tmp_path):
    ent, t0 = _archivio(tmp_path)
    r = I.intensita_mese(ent, "2026-11", t0, 720)
    assert r["n"] == 3 and r["ore_flussi_incompleti"] == 0                 # mese tagliato all'ultima ora con dati
    z = r["zone"]
    assert z["CNOR"]["prod"] == [380] * 3 and z["NORD"]["prod"] == [190] * 3 and z["SARD"]["prod"] == [0] * 3
    # Nord: 1000 MW propri a 190 + 400 dalla Francia a 50 → (1000·190 + 400·50) / 1400 = 150
    assert z["NORD"]["cons"][0] == 150
    # Centro-Sud: 1000 a 380 + 200 dalla Sardegna a 0 → 316,67
    assert z["CSUD"]["cons"][0] == round(380000 / 1200)
    assert z["SARD"]["cons"][0] == 0 and z["SICI"]["cons"][0] == 380
    # Italia: produzione 7000 MW, emissioni 500·380 + 5·1000·380 = 2.090.000 → 298,57; consumo con la Francia:
    # (2.090.000 + 400·50) / 7400 = 285,14
    assert z["ITA"]["prod"][0] == round(2090000 / 7000) and z["ITA"]["cons"][0] == round(2110000 / 7400)
    assert r["flussi"]["FR-NORD"] == [400] * 3 and r["flussi"]["SARD-CSUD"] == [200] * 3


def test_intensita_conservazione_italia(tmp_path):
    # flussi qualunque fra le zone: le emissioni consumate (Σ consumo · c) = prodotte + importate − esportate
    ent, t0 = _archivio(tmp_path, ore=1)
    rnd = random.Random(3)
    flussi = {cid: rnd.uniform(-300, 300) for cid in E.COLLEGAMENTI}
    for cid, (da, a, _) in E.COLLEGAMENTI.items():
        righe = [[(t0 + dt.timedelta(minutes=15 * k)).strftime("%Y-%m-%dT%H:%MZ"), flussi[cid]] for k in range(4)]
        (ent / f"A11_{cid}_2026-11.json").write_text(json.dumps({"righe": righe}))
    F = I.fattori()
    r = I.intensita_mese(ent, "2026-11", t0, 720, F)
    P = {z: 1000.0 for z in E.EIC}
    ent_z = {z: 0.0 for z in E.EIC}
    for cid, (da, a, _) in E.COLLEGAMENTI.items():
        if a in P:
            ent_z[a] += flussi[cid]
        if da in P:
            ent_z[da] -= flussi[cid]
    cons = {z: P[z] + ent_z[z] for z in P}
    assert min(cons.values()) > 0
    # le intensità scritte sono arrotondate: si rifà il conto con traccia() per la conservazione esatta
    e = {"NORD": 190.0, "SARD": 0.0} | {z: 380.0 for z in E.EIC if z not in ("NORD", "SARD")}
    est = sorted({x for da, a, _ in E.COLLEGAMENTI.values() for x in (da, a) if x not in E.EIC})
    bil = {x: 0.0 for x in est}
    archi = [(da, a, flussi[cid]) for cid, (da, a, _) in E.COLLEGAMENTI.items()]
    for da, a, v in archi:
        if da in bil: bil[da] += v
        if a in bil: bil[a] -= v
    Pt = P | {x: max(0.0, bil[x]) for x in est}
    et = e | {x: F["esteri"][x]["g_kwh"] for x in est}
    c = I.traccia(list(E.EIC) + est, Pt, et, archi)
    cons_all, prod, consm = _bilancio(list(E.EIC) + est, Pt, et, archi, c)
    assert consm == pytest.approx(prod)
    for z in E.EIC:
        assert r["zone"][z]["cons"][0] == round(c[z])
    ita = sum(cons[z] * c[z] for z in E.EIC) / sum(cons.values())
    assert r["zone"]["ITA"]["cons"][0] == round(ita)


def test_flussi_mancanti_e_zona_senza_dati(tmp_path):
    ent, t0 = _archivio(tmp_path, ore=2)
    (ent / "A11_CH-NORD_2026-11.json").unlink()                     # un collegamento senza dati: conta zero
    r = I.intensita_mese(ent, "2026-11", t0, 720)
    assert r["ore_flussi_incompleti"] == 2 and "CH-NORD" not in r["flussi"] and r["zone"]["NORD"]["cons"][0] == 150
    (ent / "A75_SICI_2026-11.json").unlink()                        # una zona senza produzione: niente consumo
    r = I.intensita_mese(ent, "2026-11", t0, 720)
    assert r["zone"]["SICI"]["prod"] == [None, None] and r["zone"]["NORD"]["cons"] == [None, None]
    assert r["zone"]["NORD"]["prod"] == [190, 190] and r["zone"]["ITA"]["prod"] == [None, None]
    assert I.intensita_mese(tmp_path / "vuoto", "2026-11", t0, 720) is None


def test_costruisci_carichi_scrive_intensita(tmp_path):
    ent, t0 = _archivio(tmp_path)
    arch = tmp_path / "arch"
    arch.mkdir()
    loc = [t0 + i * C.QUARTO for i in range(12)]
    dati = [[t.astimezone(C.ROMA).strftime("%Y-%m-%dT%H:%M:%S"), 1000.0, z] for t in loc
            for z in ("North", "Centre-North", "Centre-South", "South", "Calabria", "Sicily", "Sardinia")]
    (arch / "TotalLoad_2026-11.json").write_text(json.dumps(
        {"Columns": {"Date": "s", "Total Load [MW]": "n", "Bidding Zone": "s"}, "Data": dati}))
    out = tmp_path / "out"
    C.costruisci_carichi(arch, out, ent)
    ix = json.loads((out / "indice.json").read_text())
    m = ix["mesi"][0]
    assert m["intensita"] == 3 and "FR-NORD" in m["flussi"] and m["ore_flussi_incompleti"] == 0
    assert "ISPRA" in ix["intensita"]["fonte"] and "ENTSO-E/Terna" in ix["intensita"]["fonte"]
    assert {x["id"] for x in ix["intensita"]["esteri"]} >= {"FR", "CH", "AT", "SI", "GR", "ME", "MT"}
    assert len(ix["intensita"]["collegamenti"]) == len(E.COLLEGAMENTI)
    it = json.loads((out / "intensita_2026-11.json").read_text())
    assert it["inizio"] == m["inizio"] and it["zone"]["NORD"]["cons"] == [150] * 3
    # senza archivio ENTSO-E niente intensità
    C.costruisci_carichi(arch, tmp_path / "out2")
    assert "intensita" not in json.loads((tmp_path / "out2" / "indice.json").read_text())
