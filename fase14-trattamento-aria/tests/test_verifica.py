"""Verifica UTA esistente (aria/verifica.py e parte pura di aria_verifica.js): controlli a mano, andata e ritorno, parità in node."""
from __future__ import annotations

import math
import random
import sys
from pathlib import Path

import pytest

QUI = Path(__file__).resolve().parent
sys.path[:0] = [str(QUI.parent), str(QUI)]
from aria import psicro as P  # noqa: E402
from aria import verifica as V  # noqa: E402
from test_batterie import NODE, nel_sito, uguali  # noqa: E402

P0 = 101325.0


def test_ambiente_a_mano_e_ritorno_al_punto_di_immissione():
    r = V.ambiente({"ts": 16, "us": 80, "V": 5000, "Qs": 12000, "Ql": 3000, "p": P0})
    xs = P.x_da_ur(16, 80, P0)
    m = 5000 / 3600 / P.volume(16, xs, P0)
    x = xs + 3 / (m * 2501)
    assert r["m"] == pytest.approx(m) and r["x"] == pytest.approx(x) and r["t"] == pytest.approx(16 + 12 / (m * (1.006 + 1.86 * x)))
    assert 22 < r["t"] < 24 and r["R"] == pytest.approx(0.8)
    # andata e ritorno: dal punto trovato, il punto di immissione dei carichi è di nuovo la mandata
    A = P.stato_tx(r["t"], r["x"], P0)
    I = P.punto_immissione(A, 12000, 3000, m, P0)
    assert I["t"] == pytest.approx(16, abs=1e-9) and I["x"] == pytest.approx(xs, abs=1e-12)
    # misurando proprio quello stato si ritrovano i carichi
    q = V.ambiente({"ts": 16, "us": 80, "V": 5000, "Qs": 1, "Ql": 1, "p": P0, "tm": r["t"], "um": r["ur"]})["reali"]
    assert q["Qs"] == pytest.approx(12000, rel=1e-6) and q["Ql"] == pytest.approx(3000, rel=1e-6)
    assert V.ambiente({"ts": 16, "us": 80, "V": 0, "Qs": 1, "Ql": 1}) is None
    neg = V.ambiente({"ts": 16, "us": 30, "V": 500, "Qs": 100, "Ql": -9000, "p": P0})
    assert neg["t"] is None and neg["ur"] is None and neg["avvisi"]


def test_recuperatore_bilanciato_e_sbilanciato():
    b = V.recuperatore({"te": 0, "tm": 14, "tr": 20, "tx": 6, "Vm": 5000, "Vr": 5000 * P.volume(20, 0.006, P0) / P.volume(14, 0.006, P0), "targa": 75, "p": P0})
    assert b["etaM"] == pytest.approx(70) and b["etaR"] == pytest.approx(70) and b["rap"] == pytest.approx(1)
    assert b["eps"] == pytest.approx(70) and b["etaB"] == pytest.approx(70, abs=1e-6) and abs(b["scarto"]) < 1e-6
    assert b["mancante"] == pytest.approx(b["Qm"] * 5 / 70, rel=1e-6)
    # mandata pari a metà ripresa, NTU = 2 sulla portata minore: ε = (1 − e^−1)/(1 − 0,5·e^−1) = 77,5 %; a portate uguali, con la
    # stessa UA e la portata di mandata, 2/3
    e = (1 - math.exp(-1)) / (1 - 0.5 * math.exp(-1)) * 100
    s = V.recuperatore({"te": 0, "tm": 0.2 * e, "tr": 20, "tx": 20 - 0.1 * e, "Vm": 5000, "Vr": 10000 * P.volume(20, 0.006, P0) / P.volume(0.2 * e, 0.006, P0), "p": P0})
    assert s["rap"] == pytest.approx(0.5) and s["eps"] == pytest.approx(e) and s["etaB"] == pytest.approx(200 / 3, abs=1e-4)
    assert any("sbilanciate" in a for a in s["avvisi"]) and abs(s["scarto"]) < 1e-6
    assert any("solo" in a for a in V.recuperatore({"te": 15, "tm": 18, "tr": 20})["avvisi"])
    assert any("impossibile" in a for a in V.recuperatore({"te": 0, "tm": 22, "tr": 20})["avvisi"])
    assert V.recuperatore({"te": 20, "tm": 20, "tr": 20.2}) is None


def test_aria_esterna():
    r = V.aria_esterna({"tr": 21, "te": 1, "tm": 15, "cr": 900, "ce": 420, "cm": 756, "V": 8000, "persone": 60})
    assert r["fT"] == pytest.approx(30) and r["fC"] == pytest.approx(30) and r["VT"] == pytest.approx(2400) and r["aPersonaT"] == pytest.approx(40)
    assert not r["avvisi"]
    # la miscela di psicro (in massa, su entalpia e umidità) ridà la stessa quota entro mezzo punto
    A, E = P.stato(21, {"ur": 45}, P0), P.stato(1, {"ur": 80}, P0)
    h, x = 0.7 * A["h"] + 0.3 * E["h"], 0.7 * A["x"] + 0.3 * E["x"]
    assert V.aria_esterna({"tr": 21, "te": 1, "tm": P.t_da_hx(h, x)})["fT"] == pytest.approx(30, abs=0.5)
    assert any("non è affidabile" in a for a in V.aria_esterna({"tr": 21, "te": 17, "tm": 20})["avvisi"])
    fuori = V.aria_esterna({"tr": 21, "te": 1, "tm": 22, "V": 8000})
    assert fuori["VT"] is None and any("fuori" in a for a in fuori["avvisi"])


def test_ventilatore():
    r = V.ventilatore({"Pel": 4, "V": 7200, "dp": 1000, "ore": 3000, "sfpRif": 1.5, "p": P0})
    assert r["sfp"] == pytest.approx(2) and r["eta"] == pytest.approx(50) and r["whm3"] == pytest.approx(4 / 7.2) and r["kWh"] == 12000
    assert r["inPiu"] == pytest.approx(1) and r["kWhInPiu"] == pytest.approx(3000)
    assert r["dT"] == pytest.approx(4 / (2 / P.volume(20, 0.007, P0) * P.cp_umido(0.007)))
    assert any("sbagliata" in a for a in V.ventilatore({"Pel": 1, "V": 7200, "dp": 1000})["avvisi"])
    assert V.ventilatore({"Pel": 0, "V": 7200}) is None


def test_incertezza_combinata():
    # f = (tr − tm)/(tr − te): derivate a mano
    def f(v):
        return {"f": V.aria_esterna(v)["fT"]}
    v = {"tr": 21.0, "te": 1.0, "tm": 15.0}
    u = V.propaga(f, v, {"tr": 0.1, "te": 0.1, "tm": 0.1})["f"]
    D = 20
    atteso = 100 * 0.1 * math.sqrt((1 / D) ** 2 + (6 / D ** 2) ** 2 + ((D - 6) / D ** 2) ** 2)
    assert u == pytest.approx(atteso, rel=1e-3)
    # con poca differenza fra ripresa ed esterna l'incertezza esplode
    assert V.propaga(f, {"tr": 21.0, "te": 18.0, "tm": 20.0}, {"tr": 0.5, "te": 0.5, "tm": 0.5})["f"] > 20
    assert V.propaga(lambda v: {"a": None}, {"x": 1}, {"x": 1})["a"] is None


@pytest.mark.skipif(not NODE, reason="node non disponibile")
def test_parita_con_il_sito(tmp_path):
    g = random.Random(3012)
    casi, attesi = [], []

    def agg(nome, py, o):
        casi.append({"modulo": "aria_verifica.js", "f": nome, "a": [o]})
        attesi.append(py(o))

    def forse(v):
        return g.choice([None, v])
    for _ in range(60):
        p = g.uniform(80000, 102000)
        agg("ambiente", V.ambiente, {"ts": g.uniform(12, 35), "us": g.uniform(10, 95), "V": g.uniform(500, 20000), "Qs": g.uniform(-20000, 30000), "Ql": g.uniform(-2000, 9000), "p": p,
                                     "tm": forse(g.uniform(18, 28)), "um": forse(g.uniform(30, 70))})
        te, tr = g.uniform(-10, 36), g.uniform(19, 27)
        agg("recuperatore", V.recuperatore, {"te": te, "tr": tr, "tm": te + (tr - te) * g.uniform(-0.1, 1.05), "tx": forse(tr - (tr - te) * g.uniform(0.2, 0.9)), "ue": forse(70), "um": forse(40),
                                             "ur": forse(45), "ux": forse(80), "Vm": forse(g.uniform(2000, 9000)), "Vr": forse(g.uniform(2000, 9000)), "targa": forse(75), "p": p})
        agg("ariaEsterna", V.aria_esterna, {"tr": forse(tr), "te": te, "tm": te + (tr - te) * g.uniform(-0.1, 1.1), "cr": forse(g.uniform(500, 1200)), "ce": 420, "cm": g.uniform(400, 1000),
                                            "V": forse(8000), "persone": forse(50)})
        agg("ventilatore", V.ventilatore, {"Pel": g.uniform(0, 12), "V": g.uniform(1000, 20000), "dp": forse(g.uniform(200, 1500)), "ore": forse(3000), "sfpRif": forse(1.8), "t": forse(15), "p": p})
    for i, (a, b) in enumerate(zip(attesi, nel_sito(casi, tmp_path))):
        uguali(a, b, f"{i} {casi[i]['f']}")
