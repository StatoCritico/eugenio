"""Tipi 12–15 (evaporativo diretto, deumidificatore, espansione diretta, ruota essiccante), ventilatore dalle perdite di
carico, g/m³ e portata in volume: bilanci di massa ed energia, casi fatti a mano, limiti e parità psicro.js ↔ psicro.py."""
from __future__ import annotations

import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

QUI = Path(__file__).resolve().parent
sys.path.insert(0, str(QUI.parent))
from aria import psicro as P  # noqa: E402

NODE = shutil.which("node")
SITO = QUI.parents[1] / "fase5-sito" / "sito"
EVA, DEU, DX, RUOTA = P.TIPI[11:15]
PA = 101325.0


def _uno(tipo, t, ur, par, imm_x=0.009, mdot=1.5, p=PA):
    ing = P.stato(t, {"ur": ur}, p)
    amb = P.stato(26, {"ur": 50}, p)
    return ing, P.trasforma(tipo, ing, par, {"p": p, "ambiente": amb, "immissione": {"t": 16, "x": imm_x}, "mdot": mdot, "mtot": mdot})


def test_codici_e_foglio():
    assert len(P.TIPI) == 15 and P.TIPI_FOGLIO == 11 and P.TIPI[10] == "Ventilatore"
    assert [P.codice_tipo(t) for t in (EVA, DEU, DX, RUOTA)] == [12, 13, 14, 15] and P.codice_tipo(16) == 1


@pytest.mark.parametrize("t,ur", [(32, 35), (38, 20), (28, 60), (20, 40)])
@pytest.mark.parametrize("eff", [0.5, 0.85, 1.0])
def test_evaporativo_bilanci(t, ur, eff):
    ing, o = _uno(EVA, t, ur, [eff, None, 3])
    u, tw = o["uscita"], ing["twb"]
    assert u["t"] == pytest.approx(t - eff * (t - tw), abs=1e-9)                       # definizione dell'efficienza
    # energia: l'entalpia cresce solo di quella dell'acqua evaporata, a T bulbo umido
    assert u["h"] - ing["h"] == pytest.approx((u["x"] - ing["x"]) * 4.186 * tw, abs=1e-9)
    assert u["twb"] == pytest.approx(tw, abs=2e-3) and u["ur"] <= 100.05               # bulbo umido costante
    assert o["acqua"] == pytest.approx(1.5 * (u["x"] - ing["x"]) * 3600)
    assert o["consumoAcqua"] == pytest.approx(1.5 * o["acqua"])                        # 3 cicli: C/(C−1) = 1,5
    if eff == 1:
        assert u["ur"] == pytest.approx(100, abs=0.05)


def test_evaporativo_a_mano():
    # 35 °C e 20 % a 101325 Pa: bulbo umido 18,8 °C (tabelle ASHRAE), quindi con 0,80 esce a 35 − 0,8·16,2 = 22,0 °C
    ing, o = _uno(EVA, 35, 20, [0.8])
    assert ing["twb"] == pytest.approx(18.8, abs=0.15) and o["t"] == pytest.approx(22.0, abs=0.15)
    # Δx ≈ cp·ΔT/r(T bulbo umido) = 1,02·12,96/2457 = 5,4 g/kg
    assert (o["x"] - ing["x"]) * 1000 == pytest.approx(5.4, abs=0.12)
    # limite di temperatura e gelo
    assert _uno(EVA, 35, 20, [0.8, 25])[1]["t"] == 25 and "Fermato" in _uno(EVA, 35, 20, [0.8, 25])[1]["nota"]
    ing, o = _uno(EVA, -2, 60, [0.8])
    assert o["t"] == -2 and o["acqua"] == 0 and "non si usa" in o["nota"]


@pytest.mark.parametrize("t,ur,xg", [(27, 60, 9.0), (20, 65, 6.5), (30, 70, 14.0)])
@pytest.mark.parametrize("par", [[None, None], [2.0, None], [None, 4.0]])
def test_deumidificatore_bilanci(t, ur, xg, par):
    ing, o = _uno(DEU, t, ur, [xg, *par])
    u, d, m = o["uscita"], o["dettagli"], 1.5
    assert u["x"] == pytest.approx(xg / 1000) and u["t"] > t and u["x"] < ing["x"]      # più calda e più secca
    tolta = m * (ing["x"] - u["x"])
    assert o["acqua"] == pytest.approx(-tolta * 3600)
    # energia dell'involucro intero: aria + condensa in uscita = aria in ingresso + elettricità
    assert m * u["h"] + tolta * d["hAcqua"] == pytest.approx(m * ing["h"] + o["Pel"], abs=1e-9)
    assert d["Qcondensatore"] == pytest.approx(d["Qevaporatore"] + o["Pel"])
    # l'evaporatore da solo è la batteria fredda del foglio con BF 0,10
    fredda = _uno("Raffreddamento con deumidificazione", t, ur, [xg, 0.1])[1]
    assert d["Qevaporatore"] == pytest.approx(-fredda["Qt"] - tolta * d["hAcqua"], abs=1e-9)
    assert d["resa"] == pytest.approx(-o["acqua"] / o["Pel"]) and d["cop"] == pytest.approx(d["Qevaporatore"] / o["Pel"])
    if par[0]:
        assert d["resa"] == pytest.approx(2.0)
    else:
        assert d["cop"] == pytest.approx(par[1] or 3.0)


def test_deumidificatore_a_mano():
    # 1.000 kg/h, tolti 3 g/kg = 3 kg/h; resa 2 kg/kWh → 1,5 kW. ΔT ≈ (latente 3/3600·2501 + 1,5 − condensa)/(ṁ·cp)
    ing, o = _uno(DEU, 27, 60, [P.stato(27, 60)["xg"] - 3, 2.0], mdot=1000 / 3600)
    assert o["acqua"] == pytest.approx(-3.0) and o["Pel"] == pytest.approx(1.5)
    assert o["t"] - 27 == pytest.approx((3 / 3600 * 2501 + 1.5) / (1000 / 3600 * 1.022), abs=0.3)
    assert "poco realistico" in _uno(DEU, 27, 60, [9.0, 20.0])[1]["nota"]
    o = _uno(DEU, 27, 60, [30.0])[1]
    assert o["t"] == 27 and o["Pel"] == 0 and "nessuna deumidificazione" in o["nota"]


def test_espansione_diretta():
    ing, o = _uno(DX, 26, 60, [8, 0.15, 3.2])
    u = o["uscita"]
    assert u["t"] == pytest.approx(8 + 0.15 * 18) and u["x"] == pytest.approx(P.x_sat(8, PA) + 0.15 * (ing["x"] - P.x_sat(8, PA)))
    assert o["Qt"] == pytest.approx(1.5 * (u["h"] - ing["h"])) and o["Pel"] == pytest.approx(-o["Qt"] / 3.2)
    # stessa superficie della batteria fredda con ADP imposto
    f = _uno("Raffreddamento con deumidificazione", 26, 60, [None, 0.15, 8])[1]
    assert (o["t"], o["x"], o["Qt"]) == pytest.approx((f["t"], f["x"], f["Qt"]))
    a = _uno(DX, 26, 60, ["AUTO"], imm_x=0.0095)[1]
    assert a["x"] == pytest.approx(0.0095) and a["dettagli"]["tEvaporazione"] < P.t_rugiada(0.0095, PA)
    secca = _uno(DX, 30, 20, [10])[1]
    assert secca["acqua"] == 0 and secca["t"] == pytest.approx(13) and "secca" in secca["nota"]
    calda = _uno(DX, 6, 60, [8])[1]
    assert calda["t"] == 6 and calda["Pel"] == 0 and "nessun raffreddamento" in calda["nota"]


@pytest.mark.parametrize("k", [None, 1.0, 1.3])
def test_ruota_bilanci(k):
    ing, o = _uno(RUOTA, 28, 60, [8.0, k, 1.5])
    u, m, kk = o["uscita"], 1.5, k or 1.2
    dx = ing["x"] - u["x"]
    assert u["x"] == pytest.approx(0.008) and u["t"] > 28
    # il calore di adsorbimento va tutto nel sensibile dell'aria: cp umido·ΔT = k·2501·Δx
    assert P.cp_umido(u["x"]) * (u["t"] - 28) == pytest.approx(kk * 2501 * dx)
    # bilancio di entalpia: h_out = h_in − Δx·h_vapore(T_in) + calore di adsorbimento
    assert u["h"] == pytest.approx(ing["h"] - dx * (2501 + 1.86 * 28) + kk * 2501 * dx)
    assert o["Qrig"] == pytest.approx(m * dx * 3600 * 1.5) and o["Qrig"] > kk * 2501 * m * dx
    assert o["acqua"] == pytest.approx(-m * dx * 3600)


def test_sequenza_e_riepilogo():
    est = dict(p=PA, stagione="estate", esterno={"t": 32, "ur": 60}, ambiente={"t": 26, "ur": 50}, Qs=5000, Ql=1500)
    r = P.sequenza({**est, "righe": [[RUOTA, "AUTO"], [DX, 12], [DEU, 7], [EVA]]})
    q, R = r["righe"], r["riepilogo"]
    assert R["frigoTotale"] == pytest.approx(-q[1]["Qt"]) and R["rigenerazione"] == q[0]["Qrig"] and R["adsorbita"] == pytest.approx(-q[0]["acqua"])
    assert R["compressori"] == pytest.approx(q[1]["Pel"] + q[2]["Pel"]) and R["condensa"] == pytest.approx(-q[1]["acqua"] - q[2]["acqua"])
    assert R["umidificazione"] == pytest.approx(q[3]["acqua"]) and R["consumoEvaporativo"] == pytest.approx(1.5 * q[3]["acqua"])
    r = P.sequenza(est)["riepilogo"]
    assert all(r[k] == 0 for k in ("compressori", "rigenerazione", "adsorbita", "consumoEvaporativo"))


def test_ventilatore_a_mano():
    # 3.600 m³/h = 1 m³/s, 1.000 Pa, ηv 0,625, ηm 0,8 → 2 kW, SFP 2.000 W/(m³/s), ΔT = 2/(1,2·1,006) = 1,657 K
    v = P.ventilatore(3600, {"filtri": 250, "batterie": 300, "recuperatore": 200, "canali": 250}, 0.625, 0.8)
    assert v["dPtot"] == 1000 and v["Pel"] == pytest.approx(2) and v["SFP"] == pytest.approx(2000) and v["dT"] == pytest.approx(1.6567, abs=1e-4)
    f = P.ventilatore(3600, [1000], 0.625, 0.8, motoreNelFlusso=False)
    assert f["Pel"] == pytest.approx(2) and f["Qaria"] == pytest.approx(1.6) and f["dT"] == pytest.approx(0.8 * v["dT"])
    for storto in ((0, 100), (3600, []), (3600, [-1]), (3600, [100], 0), (3600, [100], 0.6, 1.2)):
        assert all(math.isnan(x) for x in P.ventilatore(*storto).values()), storto


def test_gm3_e_portata():
    # aria satura a 20 °C: 17,3 g/m³ (tabelle dell'umidità assoluta); 1 kg/s nel punto = 3600·v m³/h
    s = P.stato(20, 100)
    assert P.gm3(20, s["x"], PA) == pytest.approx(17.3, abs=0.05)
    assert P.gm3(20, s["x"], PA) == pytest.approx(s["pw"] / (461.5 * 293.15) * 1000, rel=1e-3)      # gas ideale, Rv = 461,5
    assert P.portata_volume(1, s) == pytest.approx(3600 * s["v"])


@pytest.mark.skipif(not NODE, reason="node non installato")
def test_parita_js():
    R = np.random.default_rng(20261230)

    def f(a, b, d=2):
        return round(float(R.uniform(a, b)), d)
    par = {EVA: lambda: [[None, f(0.3, 1.1)][R.integers(2)], [None, f(15, 30)][R.integers(2)], [None, f(0.5, 6)][R.integers(2)]],
           DEU: lambda: [["AUTO", f(2, 14), None][R.integers(3)], [None, f(-1, 12)][R.integers(2)], [None, f(1, 6)][R.integers(2)]],
           DX: lambda: [["AUTO", f(-5, 20), None][R.integers(3)], [None, f(0, 1.05)][R.integers(2)], [None, f(-0.5, 5)][R.integers(2)]],
           RUOTA: lambda: [["AUTO", f(0.2, 14), None][R.integers(3)], [None, f(0.8, 1.5)][R.integers(2)], [None, f(0.4, 3)][R.integers(2)]],
           "Post-riscaldamento": lambda: ["AUTO"], "Ventilatore": lambda: [None, f(0.2, 3)], "Miscela con ricircolo": lambda: ["AUTO"]}
    seq = []
    for _ in range(400):
        righe = [[t, *(par[t]() + [None, None])[:3]] for t in R.choice(list(par), size=int(R.integers(1, 7)))]
        seq.append({"p": P.pressione(f(0, 1800)), "V": f(500, 20000), "quotaEsterna": float(R.choice([100, 60])), "stagione": str(R.choice(["estate", "inverno"])),
                    "esterno": {"t": f(-8, 40), "ur": f(8, 95)}, "ambiente": {"t": f(20, 27), "ur": f(35, 60)}, "Qs": f(0, 12000), "Ql": f(0, 3000), "righe": righe})
    vent = [[f(500, 30000), [f(20, 300), f(20, 300), f(0, 300)], f(0.4, 0.8), f(0.7, 0.95), bool(R.integers(2)), f(0.9, 1.3)] for _ in range(30)] + [[0, [10], 0.6, 0.8, True, 1.2]]
    prova = r"""
const P = require(process.argv[1] + "/psicro.js"), C = JSON.parse(require("fs").readFileSync(0, "utf8"));
const n = (o) => JSON.parse(JSON.stringify(o, (k, v) => (typeof v === "number" && !Number.isFinite(v) ? null : v)));
console.log(JSON.stringify(n({ tipi: P.TIPI, tipici: P.TIPICI, seq: C.seq.map((o) => { const s = P.sequenza(o); return { riep: s.riepilogo, ragg: s.raggiungibile,
  righe: s.righe.map((r) => ({ t: r.t, x: r.x, Qt: r.Qt, Ql: r.Ql, Qs: r.Qs, acqua: r.acqua, Pel: r.Pel, Qrig: r.Qrig, consumoAcqua: r.consumoAcqua, dettagli: r.dettagli, nota: r.nota,
    g: P.gm3(r.t, r.x, s.p), v: P.portataVolume(r.mdot, r.uscita) })) }; }),
  vent: C.vent.map(([V, dP, etaVent, etaMot, motoreNelFlusso, rho]) => P.ventilatore({ V, dP, etaVent, etaMot, motoreNelFlusso, rho })) })));"""
    js = json.loads(subprocess.run([NODE, "-e", prova, str(SITO)], input=json.dumps({"seq": seq, "vent": vent}), capture_output=True, text=True, encoding="utf-8", check=True).stdout)
    assert js["tipi"] == P.TIPI and js["tipici"] == P.TIPICI

    def uguali(a, b, dove):
        if isinstance(b, dict):
            assert set(a) == set(b), dove
            for k in b:
                uguali(a[k], b[k], (*dove, k))
        elif isinstance(b, (bool, str)) or b is None:
            assert a == b, dove
        elif not math.isfinite(b):
            assert a is None, dove
        else:
            assert a == pytest.approx(b, rel=1e-8, abs=1e-8), dove
    visti = {k: 0 for k in (12, 13, 14, 15)}
    for i, (o, j) in enumerate(zip(seq, js["seq"])):
        s = P.sequenza(o)
        uguali(j["riep"], s["riepilogo"], (i, "riepilogo"))
        assert j["ragg"] == s["raggiungibile"]
        for a, b in zip(j["righe"], s["righe"]):
            for k in a.keys() - {"g", "v"}:
                uguali(a[k], b[k], (i, b["n"], b["tipo"], k))
            uguali(a["g"], P.gm3(b["t"], b["x"], s["p"]), (i, "gm3"))
            uguali(a["v"], P.portata_volume(b["mdot"], b["uscita"]), (i, "m3h"))
            if b["codice"] in visti and (b["Pel"] or b["Qrig"] or b["consumoAcqua"]):
                visti[b["codice"]] += 1
    assert min(visti.values()) > 40, visti                                          # le prove passano davvero per i tipi nuovi
    for a, v in zip(js["vent"], vent):
        uguali(a, P.ventilatore(*v), ("ventilatore", v))


# ------------------------------------------------------------------ ADP dalla retta ingresso–uscita
def test_adp_retta_senza_incrocio():
    a = P.stato(32, 30)
    assert P.adp_retta(32, a["x"], 20, a["x"] - 0.0003, PA) is not None                 # quasi sensibile: incrocio vicino alla rugiada
    assert P.adp_retta(32, a["x"], 31, a["x"] - 0.0015, PA) is None                     # troppo ripida: non tocca mai la curva
    assert P.adp_retta(32, a["x"], 32, a["x"] - 0.001, PA) is None and P.adp_retta(32, a["x"], 32, a["x"], PA) is None
    assert P.adp_retta(32, a["x"], 10, P.x_sat(10, PA), PA) is None                     # uscita già satura
    assert P.adp_retta(math.nan, 0.01, 10, 0.008, PA) is None
    r = P.adp_retta(32, a["x"], 20, a["x"], PA)                                         # solo sensibile: T di rugiada
    assert r["t"] == pytest.approx(a["tdew"], abs=1e-6)


def test_adp_retta_ritrova_il_punto():
    """retta costruita da un ADP noto con un BF: la ricerca lo ritrova; anche quando la taglia appena, tra due passi."""
    for t, ur, tadp, bf in [(32, 50, 11, 0.1), (27, 60, 9, 0.3), (35, 35, 12, 0.7), (30, 70, 19, 0.2), (28, 45, 7, 0.15)]:
        i, xa = P.stato(t, ur), P.x_sat(tadp, PA)
        r = P.adp_retta(t, i["x"], tadp + bf * (t - tadp), xa + bf * (i["x"] - xa), PA)
        assert (r["t"], r["x"]) == pytest.approx((tadp, xa), abs=1e-6)
    # tangente alla saturazione a 10 °C, spostata di un milionesimo di kg/kg dentro o fuori dalla curva
    k = (P.x_sat(10.01, PA) - P.x_sat(9.99, PA)) / 0.02
    for d, c_e in ((1e-6, True), (-1e-6, False)):
        def x(t, d=d):
            return P.x_sat(10, PA) + d + k * (t - 10)
        r = P.adp_retta(32, x(32), 25, x(25), PA)
        assert (r is not None) == c_e and (not c_e or r["t"] == pytest.approx(10, abs=0.5)), d


@pytest.mark.skipif(not NODE, reason="node non installato")
def test_adp_retta_parita_js():
    R = np.random.default_rng(99)
    casi = []
    for _ in range(600):
        a = P.stato(float(R.uniform(5, 40)), float(R.uniform(10, 95)))
        casi.append([a["t"], a["x"], a["t"] - float(R.uniform(-3, 20)), a["x"] * float(R.uniform(0.3, 1.05)), P.pressione(float(R.uniform(0, 2000)))])
    prova = 'const P = require(process.argv[1] + "/psicro.js"); console.log(JSON.stringify(JSON.parse(require("fs").readFileSync(0, "utf8")).map((c) => P.adpRetta(...c))));'
    js = json.loads(subprocess.run([NODE, "-e", prova, str(SITO)], input=json.dumps(casi), capture_output=True, text=True, encoding="utf-8", check=True).stdout)
    nulli = 0
    for c, j in zip(casi, js):
        r = P.adp_retta(*c)
        nulli += r is None
        assert (r is None) == (j is None), c
        if r:
            assert (j["t"], j["x"]) == pytest.approx((r["t"], r["x"]), rel=1e-9, abs=1e-9), c
            assert r["x"] >= 0 and -60 <= r["t"] <= 90 and r["x"] == pytest.approx(P.x_sat(r["t"], c[4]), abs=1e-9), c
    assert 50 < nulli < 550
