"""Batterie ad acqua (aria/batterie.py e batterie_aria.js): caso di letteratura, controlli a mano, coerenza e parità in node.

Caso di letteratura: Purdue University, corso ME 418, capitolo supplementare SM 2 «Heat exchangers for cooling and
dehumidification», esempio 2.1 (metodo di Braun): aria 80 °F, bulbo umido 64 °F, 21.000 lb/h; acqua 42 °F, 30.000 lb/h;
conduttanza 18.000 Btu/(h·°F) per lato. Risultati dell'esempio: resa «tutta bagnata» 171.708 Btu/h, acqua in uscita 47,7 °F, aria
51,7 °F, cs = 0,504 Btu/(lb·°F), UA asciutta 9.000 Btu/(h·°F); calcolo esatto parzialmente bagnato 173.983 Btu/h."""
from __future__ import annotations

import json
import math
import random
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

QUI = Path(__file__).resolve().parent
sys.path.insert(0, str(QUI.parent))
from aria import batterie as B  # noqa: E402
from aria import psicro as P  # noqa: E402

NODE = shutil.which("node")
P0 = 101325.0
LB_H, BTU_H = 0.45359237 / 3600, 0.29307107e-3
W = {"glicole": "nessuno"}


def F(t):
    return (t - 32) / 1.8


def _purdue():
    p = 101353.0
    t1 = F(80)
    x1 = P.x_bulbo_umido(t1, F(64), p)
    m, Cw, U = 21000 * LB_H, 30078 * BTU_H * 1.8, 18000 * BTU_H * 1.8
    mod = {"tipo": "fredda", "verso": "controcorrente", "UAe": U, "UAi": U, "m": m, "Cw": Cw, "t": t1, "wIn": F(42)}
    return p, t1, x1, m, B.resa(mod, {"m": m, "t": t1, "x": x1, "p": p, "wIn": F(42), "Cw": Cw})


def test_letteratura_batteria_bagnata():
    p, t1, x1, m, r = _purdue()
    assert r["bagnata"]
    assert r["Q"] / BTU_H == pytest.approx(171708, rel=0.002)
    assert r["Q"] / BTU_H == pytest.approx(173983, rel=0.015)          # calcolo esatto parzialmente bagnato
    assert r["wOut"] * 1.8 + 32 == pytest.approx(47.7, abs=0.1)
    assert r["t"] * 1.8 + 32 == pytest.approx(51.7, abs=0.1)
    assert B.cs_medio(F(42), r["wOut"], p) / 4.1868 == pytest.approx(0.504, abs=0.002)
    # al contrario, dagli stati si ritrova UA (con lo stesso peso delle due resistenze)
    d = B.fredda({"ingresso": {"t": t1, "x": x1}, "uscita": {"t": r["t"], "x": r["x"]}, "m": m, "p": p, "wIn": F(42), "wOut": r["wOut"], "fluido": W, "quotaAria": 0.5})
    assert d["metodo"] == "entalpia" and d["UA"] / BTU_H / 1.8 == pytest.approx(9000, rel=0.003)
    assert d["UAh"] / LB_H == pytest.approx(24039, rel=0.003)
    assert d["Qt"] == pytest.approx(r["Q"], rel=1e-9)


def test_bagnata_contro_integrazione_a_passi():
    """Batteria tutta bagnata integrata in 4000 fette (temperatura della superficie da un bilancio locale): Δh_lm entro il 3 %
    (qui l'aria è molto umida: la curva di saturazione è trattata come una retta fra le due temperature dell'acqua)."""
    p, n = P0, 4000
    t2, x2, w1, w2, m = 14.0, P.x_da_ur(14, 95, P0), 7.0, 12.0, 3.0
    t1, x1 = 30.0, P.x_da_ur(30, 65, P0)
    d = B.fredda({"ingresso": {"t": t1, "x": x1}, "uscita": {"t": t2, "x": x2}, "m": m, "p": p, "wIn": w1, "wOut": w2, "fluido": W})
    cp, a = P.cp_umido((x1 + x2) / 2), B.QUOTA_ARIA
    UAe, UAi = d["UA"] / a, d["UA"] / (1 - a)
    Cw = d["Qt"] / (w2 - w1)
    h, tw, Q = P.entalpia(t1, x1), w2, 0.0                              # dal lato ingresso aria = uscita acqua
    for _ in range(n):
        lo, hi = tw, tw + 40                                            # superficie: UAe/cp·(h − hs(ts)) = UAi·(ts − tw)
        for _ in range(40):
            ts = (lo + hi) / 2
            if UAe / cp * (h - B.h_sat(ts, p)) > UAi * (ts - tw):
                lo = ts
            else:
                hi = ts
        dq = UAi / n * (ts - tw)
        Q += dq
        h -= dq / m
        tw -= dq / Cw
    assert Q == pytest.approx(d["Qt"], rel=0.03)


def test_calda_a_mano():
    m, x = 3.0, 0.004
    Q = m * (1.006 + 1.86 * x) * 20
    d1, d2 = 60 - 30, 50 - 10
    L = (d2 - d1) / math.log(d2 / d1)
    r = B.calda({"ingresso": {"t": 10, "x": x}, "tOut": 30, "m": m, "p": P0, "wIn": 60, "wOut": 50, "fluido": W, "superficieFrontale": 1.0})
    assert r["Qt"] == pytest.approx(Q) and r["lmtd"] == pytest.approx(L) and r["UA"] == pytest.approx(Q / L)
    # acqua a 55 °C: 985,7 kg/m³ e 4,183 kJ/(kg·K) (tabelle del vapore)
    assert r["portataAcqua"] == pytest.approx(Q / 10 / 4.183 / 985.7 * 3.6e6, rel=0.001)
    assert r["velocita"] == pytest.approx(m * P.volume(10, x, P0))


def test_acqua_e_glicole():
    # acqua: valori tabulati (4 °C, 20 °C, 60 °C, 80 °C)
    for t, rho, cp in ((4, 1000.0, 4.205), (20, 998.2, 4.184), (60, 983.2, 4.185), (80, 971.8, 4.197)):
        w = B.acqua(t, W)
        assert w["rho"] == pytest.approx(rho, abs=0.7) and w["cp"] == pytest.approx(cp, rel=0.002) and w["tGelo"] == 0
    e, pr = B.acqua(20, {"glicole": "etilenico", "percento": 30}), B.acqua(20, {"glicole": "propilenico", "percento": 30})
    assert 1035 < e["rho"] < 1050 and 3.6 < e["cp"] < 3.75 and -17 < e["tGelo"] < -13
    assert 1020 < pr["rho"] < 1035 and 3.75 < pr["cp"] < 3.95 and -15 < pr["tGelo"] < -11
    # continuità al 10 % e allo 0 %
    for g in ("etilenico", "propilenico"):
        assert B.acqua(20, {"glicole": g, "percento": 9.999})["cp"] == pytest.approx(B.acqua(20, {"glicole": g, "percento": 10.001})["cp"], abs=1e-3)
        assert B.acqua(20, {"glicole": g, "percento": 0}) == B.acqua(20, W)


def test_lmtd_e_incroci():
    assert B.lmtd(10, 30, 60, 50) == pytest.approx(10 / math.log(40 / 30))
    assert B.lmtd(10, 30, 60, 50, "equicorrente") == pytest.approx(30 / math.log(50 / 20))
    assert B.lmtd(10, 30, 50, 40) == pytest.approx((30 - 20) / math.log(30 / 20))
    assert B.lmtd(10, 30, 40, 30) == pytest.approx((20 - 10) / math.log(2))
    assert B.lmtd(10, 30, 40, 20) == pytest.approx(10)                  # differenze uguali
    assert B.lmtd(10, 48, 45, 40) is None
    r = B.calda({"ingresso": {"t": 5, "x": 0.004}, "tOut": 48, "m": 3, "p": P0, "wIn": 45, "wOut": 40, "fluido": W})
    assert r["UA"] is None and r["lmtd"] is None and any("incrociano" in a for a in r["avvisi"])


def _fredda(**k):
    o = {"ingresso": {"t": 28, "x": P.x_da_ur(28, 55, P0)}, "uscita": {"t": 14, "x": P.x_da_ur(14, 92, P0)}, "m": 3.0, "p": P0, "wIn": 7, "wOut": 12, "fluido": W}
    return B.fredda({**o, **k})


def test_avvisi_fredda():
    assert not _fredda(superficieFrontale=1.2)["avvisi"]
    r = _fredda(wIn=13, wOut=18)
    assert any("troppo calda per deumidificare" in a for a in r["avvisi"])
    assert any("separatore di gocce" in a for a in _fredda(superficieFrontale=0.8)["avvisi"])
    assert any("rischio di gelo" in a for a in _fredda(wIn=2, wOut=7)["avvisi"])
    assert not any("gelo" in a for a in _fredda(wIn=2, wOut=7, fluido={"glicole": "etilenico", "percento": 25})["avvisi"])
    assert any("incrociano" in a for a in _fredda(wIn=15, wOut=20)["avvisi"])
    sat = _fredda(uscita={"t": 12, "x": P.x_sat(12, P0)})
    assert sat["tAdp"] == 12 and sat["bf"] == 0 and sat["UA"] > 0
    secca = _fredda(uscita={"t": 20, "x": P.x_da_ur(28, 55, P0)})
    assert not secca["bagnata"] and secca["condensa"] == 0 and secca["UA"] == pytest.approx(secca["Qt"] / secca["lmtd"])


def test_verifica_ridà_le_misure_e_caldaia_pompa_di_calore():
    x = P.x_da_ur(5, 70, P0)
    mis = {"aria": {"t1": 5, "x1": x, "t2": 32, "V": 10000}, "acqua": {"wIn": 70, "wOut": 50, "portata": 3850}, "p": P0, "ranghi": 2, "superficieFrontale": 1.2}
    stesse = B.verifica({"tipo": "calda", "misure": mis, "nuova": {"wIn": 70, "wOut": 50}})
    assert stesse["nuova"]["Q"] == pytest.approx(stesse["attuale"]["Q"], rel=1e-6) and stesse["nuova"]["t2"] == pytest.approx(32, abs=1e-4)
    assert stesse["attuale"]["chiude"] and stesse["servono"]["fattoreV"] == pytest.approx(1, abs=1e-6)
    r = B.verifica({"tipo": "calda", "misure": mis, "nuova": {"wIn": 45, "wOut": 40}})
    n, s = r["nuova"], r["servono"]
    assert 60 < n["quota"] < 90 and n["t2"] < 45 and n["rapportoAcqua"] > 2
    # a mano: ε = Q/(Ca·(45 − 5)) deve dare la stessa Q dell'acqua, Q = Cw·5
    assert n["Q"] == pytest.approx(n["m"] * P.cp_umido(x) * (n["t2"] - 5), rel=1e-9)
    w = B.acqua(42.5, W)
    assert n["Q"] == pytest.approx(B.capacita(n["portataAcqua"], w) * 5, rel=1e-6)
    assert n["Q"] == pytest.approx(n["UA"] * B.lmtd(5, n["t2"], 45, 40), rel=1e-6)
    # con più aria o più ranghi si torna alla potenza di partenza
    piu = B.verifica({"tipo": "calda", "misure": mis, "nuova": {"wIn": 45, "wOut": 40, "V": s["V"]}})
    assert piu["nuova"]["Q"] == pytest.approx(r["attuale"]["Q"], rel=1e-4)
    assert s["ranghi"] >= 3 and s["fattoreUA"] > 1.2
    # con la stessa acqua di oggi rende meno che con 45/40
    q = B.verifica({"tipo": "calda", "misure": mis, "nuova": {"wIn": 45}})["nuova"]
    assert q["Q"] < n["Q"] and q["rapportoAcqua"] == pytest.approx(1)


def test_verifica_fredda_bagnata():
    x1 = P.x_da_ur(28, 55, P0)
    mis = {"aria": {"t1": 28, "x1": x1, "t2": 15, "x2": P.x_da_ur(15, 92, P0), "V": 10000}, "acqua": {"wIn": 7, "wOut": 12, "portata": 12400}, "p": P0}
    r = B.verifica({"tipo": "fredda", "misure": mis, "nuova": {"wIn": 7, "wOut": 12}})
    assert r["attuale"]["bagnata"] and r["attuale"]["chiude"]
    assert r["nuova"]["Q"] == pytest.approx(r["attuale"]["Q"], rel=1e-4) and r["nuova"]["t2"] == pytest.approx(15, abs=0.1)
    piu = B.verifica({"tipo": "fredda", "misure": mis, "nuova": {"wIn": 12, "wOut": 15}})
    assert piu["nuova"]["Q"] < 0.8 * r["attuale"]["Q"]
    # acqua a 18 °C (soffitti radianti): nessuna deumidificazione
    alta = B.verifica({"tipo": "fredda", "misure": mis, "nuova": {"wIn": 18, "wOut": 21}})
    assert not alta["nuova"]["bagnata"] and alta["nuova"]["condensa"] == 0
    # senza UR in uscita si usa l'acqua, e il bilancio non vale come prova
    del mis["aria"]["x2"]
    s = B.verifica({"tipo": "fredda", "misure": mis})
    assert s["attuale"]["chiude"] is None and s["attuale"]["x2"] < x1


def test_verifica_bilancio_e_misure_impossibili():
    aria = {"t1": 5, "x1": 0.004, "t2": 32, "V": 10000}
    r = B.verifica({"tipo": "calda", "misure": {"aria": aria, "acqua": {"wIn": 70, "wOut": 50, "portata": 6000}, "p": P0}})
    assert r["attuale"]["chiude"] is False and any("non chiude" in a for a in r["avvisi"])
    for w in ({"wIn": 30, "wOut": 25, "portata": 3000}, {"wIn": 50, "wOut": 60}, {"wIn": 70, "wOut": 4}):
        b = B.verifica({"tipo": "calda", "misure": {"aria": aria, "acqua": w, "p": P0}})
        assert not b["ok"] and b["attuale"] is None and b["motivo"]
    n = B.verifica({"tipo": "calda", "misure": {"aria": {**aria, "V": None}, "acqua": {"wIn": 70, "wOut": 50}, "p": P0}})
    assert not n["ok"] and "portata" in n["motivo"]
    f = B.verifica({"tipo": "calda", "misure": {"aria": aria, "acqua": {"wIn": 70, "wOut": 50}, "p": P0}, "nuova": {"wIn": 4, "wOut": 3}})
    assert f["ok"] and f["nuova"] is None


# ---------------------------------------------------------------------------------------------- parità con il sito
def uguali(a, b, dove="", tol=1e-6):
    if isinstance(a, dict):
        assert isinstance(b, dict) and set(a) == set(b), (dove, sorted(set(a) ^ set(b or {})))
        for k in a:
            uguali(a[k], b[k], f"{dove}.{k}", tol)
    elif isinstance(a, (list, tuple)):
        assert len(a) == len(b), (dove, a, b)
        for i, (x, y) in enumerate(zip(a, b)):
            uguali(x, y, f"{dove}[{i}]", tol)
    elif isinstance(a, bool) or a is None or isinstance(a, str):
        assert a == b, (dove, a, b)
    elif not math.isfinite(a):
        assert b is None, (dove, a, b)
    else:
        assert b is not None and abs(a - b) <= tol * max(1, abs(a)), (dove, a, b)


def nel_sito(casi, tmp_path):
    f = tmp_path / "casi.json"
    f.write_text(json.dumps(casi), encoding="utf-8")
    r = subprocess.run([NODE, str(QUI / "batterie_node.js"), str(f)], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


@pytest.mark.skipif(not NODE, reason="node non disponibile")
def test_parita_con_il_sito(tmp_path):
    g = random.Random(20261230)
    casi, attesi = [], []

    def agg(nome, py, *a):
        casi.append({"modulo": "batterie_aria.js", "f": nome, "a": list(a)})
        attesi.append(py(*a))
    for _ in range(60):
        fl = {"glicole": g.choice(["nessuno", "etilenico", "propilenico"]), "percento": g.uniform(0, 60)}
        agg("acqua", B.acqua, g.uniform(-20, 95), fl)
        agg("lmtd", B.lmtd, *(g.uniform(0, 60) for _ in range(4)), g.choice(["controcorrente", "equicorrente"]))
        p = g.uniform(80000, 102000)
        t1, w1 = g.uniform(22, 36), g.uniform(-3, 16)
        t2 = g.uniform(9, t1 - 1)
        x1 = P.x_da_ur(t1, g.uniform(25, 80), p)
        x2 = min(x1, P.x_da_ur(t2, g.uniform(80, 100), p))
        q = g.choice([None, 0.5, 0.8])
        agg("fredda", B.fredda, {"ingresso": {"t": t1, "x": x1}, "uscita": {"t": t2, "x": x2}, "m": g.uniform(0.5, 8), "p": p, "wIn": w1, "wOut": w1 + g.uniform(-1, 8),
                                 "fluido": fl, "superficieFrontale": g.choice([None, 1.0, 2.0]), "quotaAria": q})
        a1 = g.uniform(-12, 22)
        w = g.uniform(30, 80)
        agg("calda", B.calda, {"ingresso": {"t": a1, "x": 0.002}, "tOut": g.uniform(18, 45), "m": g.uniform(0.5, 8), "p": p, "wIn": w, "wOut": w - g.uniform(-1, 20), "fluido": fl,
                               "superficieFrontale": g.choice([None, 0.5])})
        verso = g.choice(["controcorrente", "incrociato"])
        portata = g.choice([None, g.uniform(1500, 20000)])
        mis = {"p": p, "fluido": fl, "verso": verso, "quotaAria": q, "base": g.choice(["media", "aria", "acqua"]), "ranghi": g.choice([None, 2, 4]), "superficieFrontale": g.choice([None, 1.3])}
        nu = g.choice([None, {"wIn": g.uniform(35, 60)}, {"wIn": 45, "wOut": 40}, {"wIn": 55, "wOut": 45, "V": 14000, "t1": 0}])
        agg("verifica", B.verifica, {"tipo": "calda", "misure": {**mis, "aria": {"t1": a1, "x1": 0.002, "t2": a1 + g.uniform(5, 25), "V": g.uniform(3000, 20000), "rifV": g.choice(["ingresso", "uscita"])},
                                                                "acqua": {"wIn": w, "wOut": w - g.uniform(2, 20), "portata": portata}}, "nuova": nu})
        nf = g.choice([None, {"wIn": g.uniform(5, 18)}, {"wIn": 10, "wOut": 15}, {"wIn": 7, "wOut": 12, "V": 9000, "t1": 32, "x1": 0.014}])
        agg("verifica", B.verifica, {"tipo": "fredda", "misure": {**mis, "aria": {"t1": t1, "x1": x1, "t2": t2, "x2": g.choice([None, x2]), "V": g.uniform(3000, 20000)},
                                                                 "acqua": {"wIn": min(w1, t2 - 1), "wOut": min(w1, t2 - 1) + g.uniform(2, 6), "portata": portata}}, "nuova": nf})
    fuori = nel_sito(casi, tmp_path)
    ver = [a for a, c in zip(attesi, casi) if c["f"] == "verifica"]
    assert sum(1 for a in ver if a["nuova"]) > 20 and any(a["ok"] and a["attuale"]["bagnata"] for a in ver)
    for i, (a, b) in enumerate(zip(attesi, fuori)):
        uguali(a, b, f"{i} {casi[i]['f']}")
