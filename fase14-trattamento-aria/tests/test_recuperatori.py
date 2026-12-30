"""Recuperatori a confronto (30/12/2026): aria/recuperatori.py contro conti a mano, contro freecooling.py (stessi numeri per
piastre ed entalpico) e parità con fase5-sito/sito/recuperatori.js in node (che si salta se node manca)."""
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
from aria import freecooling as F  # noqa: E402
from aria import psicro as P  # noqa: E402
from aria import recuperatori as R  # noqa: E402

NODE = shutil.which("node")
p0 = 101325.0


def _h(t, x):
    return 1.006 * t + x * (2501 + 1.86 * t)


def _m(t, x, V=3000.0):
    return V / 3600 / (0.287042 * (t + 273.15) * (1 + 1.607858 * x) / 101.325)


def una(tipo, t, ur, o=None, f=1.0):
    K, x = R.prepara(o, p0), P.x_da_ur(t, ur, p0)
    return R.ora(K, tipo, t, x, P.entalpia(t, x), f), x, K


# ------------------------------------------------------------------------------------------------ conti a mano
def test_doppia_batteria_e_pompa():
    r, x, K = una("batteria", 0, 80)
    assert r["rec"] == pytest.approx(_m(0, x) * (_h(13.6, x) - _h(0, x)), rel=1e-9)      # ε 0,68 · 20 K
    # 3.000 m³/h → 1,003 kg/s · 1,006 = 1,01 kW/K; su 3.900 kJ/(m³K) → 0,93 m³/h; 150 kPa e 50 % → 78 W
    assert K["pompa"]["portata"] == pytest.approx(0.932, abs=0.002) and K["pompa"]["kW"] == pytest.approx(0.0777, abs=0.0003)
    assert K["pVent"]["batteria"] == pytest.approx(2 * 3000 / 3600 * 180 / 0.6 / 1000)


def test_antigelo():
    """−12 °C, piastre ε 0,73: l'espulsione andrebbe a −3,4 °C. By-pass: ε = 20/32. Preriscaldo a −5 °C: espulsione a 1,75 °C."""
    r, x, _ = una("piastre", -12, 80)
    m = _m(-12, x)
    assert r["brina"] and r["rec"] == pytest.approx(m * (_h(8, x) - _h(-12, x)), rel=1e-9)
    assert r["nessuno"] == pytest.approx(m * (_h(-12 + 0.73 * 32, x) - _h(-12, x)), rel=1e-9)
    q, *_ = una("piastre", -12, 80, {"antigelo": "preriscaldo", "tPre": -5})
    assert q["pre"] == pytest.approx(m * (_h(-5, x) - _h(-12, x)), rel=1e-9) and not q["residua"]
    assert q["rec"] == pytest.approx(m * (_h(-5 + 0.73 * 25, x) - _h(-5, x)), rel=1e-9)
    # preriscaldo troppo basso: la brina resta e il by-pass fa il resto (stessa T di uscita, 8 °C → con T_pre −10: ε = 20/30)
    b, *_ = una("piastre", -12, 80, {"antigelo": "preriscaldo", "tPre": -10})
    assert b["residua"] and b["rec"] + b["pre"] == pytest.approx(m * (_h(10, x) - _h(-12, x)), rel=1e-9)
    assert R.t_brina(R.opzioni({}, p0), "piastre") == pytest.approx(20 - 20 / 0.73)


def test_evaporativo_indiretto():
    """32 °C/50 %, ripresa 26 °C/50 % (bulbo umido 18,7 °C): bagnata all'80 % scende a 20,2 °C. L'aria trattata non prende umidità."""
    o = {"evaporativo": {"attivo": True}}
    s, x, K = una("piastre", 32, 50)
    b, *_ = una("piastre", 32, 50, o)
    m, t1 = _m(32, x), 26 - 0.8 * (26 - 18.71)
    assert K["tEv"] == pytest.approx(t1, abs=0.01)
    assert s["rec"] == pytest.approx(m * (_h(32, x) - _h(32 - 0.73 * 6, x)), rel=1e-9)
    assert b["rec"] == pytest.approx(m * (_h(32, x) - _h(32 - 0.73 * (32 - K["tEv"]), x)), rel=1e-9) and b["rec"] == pytest.approx(s["rec"] + b["evap"])
    acqua = m * (P.x_da_ht(_h(26, K["xrE"]), K["tEv"]) - K["xrE"]) * 3600
    assert b["acqua"] == pytest.approx(1.5 * acqua, rel=1e-9) and acqua == pytest.approx(0.9465 * 1.0255 * 5.83 / 2550 * 3600, rel=0.01)      # ṁ·cp·ΔT/r ≈ 8 kg/h
    assert una("entalpico", 32, 50, o)[0]["rec"] == una("entalpico", 32, 50)[0]["rec"]     # mai con il rotativo entalpico


def test_rotativo_entalpico_e_umidita():
    """36 °C/20 %: fuori 7,4 g/kg, dentro 10,5. La ruota porta dentro umidità, quindi rende meno di una sensibile."""
    o = {"economizzatore": "temperatura"}
    e, x, K = una("entalpico", 36, 20, o)
    s, *_ = una("sensibile", 36, 20, o)
    assert e["umida"] and e["kgUmida"] == pytest.approx(_m(36, x) * 0.6 * (K["xrE"] - x) * 3600) and s["rec"] > e["rec"] and not s["umidaSempre"]
    assert una("entalpico", 14, 60)[0]["umidaSempre"] and una("entalpico", 14, 60)[0]["bypass"]


def test_termodinamico():
    r, x, K = una("termo", 0, 80)
    m, q = _m(0, x), _h(20, x) - _h(0, x)
    assert r["rec"] == pytest.approx(m * q, rel=1e-9)
    # bilancio: il calore tolto all'espulsione è il reso meno il compressore, e la T di uscita spiega il COP
    qe = (r["rec"] - r["comp"]) / m
    hx = _h(20, K["xrI"]) - qe
    tx = next(t for t in np.arange(20, -5, -0.001) if _h(t, min(K["xrI"], P.x_sat(t, p0))) <= hx)
    assert r["rec"] / r["comp"] == pytest.approx(0.45 * (28 + 273.15) / (28 - (tx - 8)), rel=2e-3)
    assert 0 < tx < 10
    # curva dell'utente: a −2,5 °C, a metà fra −7 (3) e 2 (3,6), COP 3,3
    c, *_ = una("termo", -2.5, 80, {"tipi": {"termo": {"modo": "curva"}}})
    assert c["rec"] / c["comp"] == pytest.approx(3.3)
    # limiti: T esterna minima, T minima dell'aria espulsa, potenza
    assert una("termo", -16, 80)[0]["fuori"] and una("termo", -16, 80)[0]["rec"] == 0
    lim, xl, Kl = una("termo", -14, 80)
    assert lim["limitato"] and (lim["rec"] - lim["comp"]) / _m(-14, xl) == pytest.approx(Kl["qEvapMax"], rel=1e-3)
    k, *_ = una("termo", 0, 80, {"tipi": {"termo": {"kWmax": 5}}})
    assert k["rec"] == pytest.approx(5) and k["limitato"]
    e, xe, Ke = una("termo", 34, 45)
    tc = 26 + (e["rec"] + e["comp"]) / _m(34, xe) / (1.006 + 1.86 * Ke["xrE"]) + 8
    assert e["rec"] == pytest.approx(_m(34, xe) * (_h(34, xe) - _h(26, xe))) and e["rec"] / e["comp"] == pytest.approx(0.45 * (18 + 273.15) / (tc - 18), rel=1e-4)


def test_portata_variabile():
    n = 7 * 24
    d = {"t": [5.0] * n, "p": p0, "mese": [1] * n, "ora": [i % 24 for i in range(n)], "dow": [i // 24 for i in range(n)], "anni": n / 8766}
    x = P.x_da_ur(5, 70, p0)
    d["x"], d["h"] = [x] * n, [P.entalpia(5, x)] * n
    notte = [0.5 if h < 6 or h >= 22 else 1 for h in range(24)]
    a, b, c = (R.confronta(d, {"profilo": {"feriali": notte, "festivi": [0] * 24}, "esponente": e}) for e in (2, 3, 1))
    k = n / 8766
    pieno = 2 * 3000 / 3600 * 800 / 0.6 / 1000
    for r, e in ((a, 2), (b, 3), (c, 1)):
        assert r["comune"]["ventPieno"] * k == pytest.approx(pieno * n) and r["comune"]["ventProfilo"] * k == pytest.approx(pieno * 5 * (16 + 8 * 0.5 ** e))
        assert r["comune"]["ore"] * k == pytest.approx(120) and r["comune"]["portataMedia"] == pytest.approx(20 / 24)
    kwh = a["tipi"]["piastre"]["kwhInverno"] * k
    assert kwh == pytest.approx(100 * _m(5, x) * (_h(5 + 0.73 * 15, x) - _h(5, x))) and a["tipi"]["piastre"]["efficienza"] == pytest.approx(0.73)
    assert a["comune"]["fasce"] == pytest.approx([55 / 120, 25 / 120, 40 / 120])


def test_economia_a_mano():
    q = {"kwhInverno": 30000, "kwhEstate": 2000, "kwhEl": 1800, "acqua": 0, "kwhPre": 1000}
    e = {"caldo": 0.10, "freddo": 0.07, "elettricita": 0.2, "preriscaldo": 0.2, "manutenzione": 200, "investimento": 12000, "tasso": 0.06, "anni": 15}
    r = R.economia(q, e)
    assert r["netto"] == pytest.approx(3000 + 140 - 360 - 100 - 200) and r["rientro"] == pytest.approx(12000 / 2480)
    assert r["van"] == pytest.approx(2480 * 9.712249 - 12000, abs=0.01)                    # fattore di rendita 6 %, 15 anni
    assert R.economia(q, {**e, "caldo": None})["netto"] is None and R.economia(q, {**e, "investimento": None})["van"] is None
    assert R.economia(q, {**e, "tasso": 0})["van"] == pytest.approx(2480 * 15 - 12000)
    assert R.economia(q, {**e, "caldo": 0.001})["rientro"] is None


def test_limite_sfp_del_regolamento():
    assert R.sfp_limite(2018, 3600, False, 0.80) == pytest.approx(1100 + 210 - 150)          # q = 1 m³/s, E = 0,07·3000
    assert R.sfp_limite(2018, 10800, True, 0.70, "medio") == pytest.approx(1300 + 60 - 150)
    assert R.sfp_limite(2016, 3600, True, 0.60, "entrambi") == pytest.approx(1700 - 150 - 360)
    assert R.sfp_limite(2020, 3600, False, 0.9, bidirezionale=False) == 230


# ------------------------------------------------------------------------------------------------ parità
PROFILO = {"feriali": [0.3] * 6 + [1] * 14 + [0.5] * 4, "festivi": [0] * 8 + [0.6] * 10 + [0] * 6}
OPZIONI = [
    {}, {"antigelo": "preriscaldo", "tPre": -3, "profilo": PROFILO, "esponente": 2.4, "riferimento": 1, "evaporativo": {"attivo": True}},
    {"antigelo": "nessuno", "regolaBrina": "soglia", "tSoglia": -1, "economizzatore": "temperatura", "riferimento": 2, "estate": {"t": 25, "ur": 55},
     "tipi": {"termo": {"modo": "curva", "tEstate": 16, "kWmax": 12}, "entalpico": {"epsS": 0.7, "epsL": 0.65}}},
    {"antigelo": "preriscaldo", "tPre": -8, "riferimento": 3, "V": 20000, "tBilancio": 8, "inverno": {"t": 22, "ur": 45},
     "tipi": {"termo": {"rendimento": 0.6, "espMin": 5, "estMin": -5, "espMax": 32, "tEstate": 18}, "batteria": {"epsS": 0.6, "prevalenza": 220}}},
]
FC = [{"V": 10000, "quotaMinima": 30, "epsS": 0.73}, {"V": 3000, "quotaMinima": 100, "epsS": 0.75, "epsL": 0.6, "dP": 130}]
ECONOMIA = [[{"kwhInverno": 30000, "kwhEstate": 2000, "kwhEl": 1800, "acqua": 3, "kwhPre": 500},
             {"caldo": 0.11, "freddo": 0.06, "elettricita": 0.21, "acqua": 2.5, "preriscaldo": 0.21, "manutenzione": 150, "investimento": 9000, "tasso": 0.06, "anni": 20}],
            [{"kwhInverno": 100, "kwhEstate": 0, "kwhEl": 10, "acqua": 0, "kwhPre": 0}, {"caldo": 0.1, "freddo": None, "elettricita": None}]]
REG = [
    {"anno": 2018, "portata": 3600, "direzione": "bi", "tipo": "piastre", "eta": 0.80, "bypass": True, "velocita": True, "dpImm": 300, "dpEst": 250, "etaImm": 0.55, "etaEst": 0.5, "filtri": "completi"},
    {"anno": 2018, "portata": 10800, "direzione": "bi", "tipo": "batteria", "eta": 0.70, "bypass": True, "velocita": None, "dpImm": 500, "dpEst": 400, "etaImm": 0.6, "etaEst": 0.6, "filtri": "medio"},
    {"anno": 2018, "portata": 3600, "direzione": "bi", "tipo": "entalpico", "eta": 0.70, "bypass": False, "velocita": True},
    {"anno": 2017, "portata": 3600, "direzione": "bi", "tipo": "piastre", "eta": 0.70, "bypass": True, "velocita": True, "dpImm": 100, "dpEst": 100, "etaImm": 0.5, "etaEst": 0.5},
    {"anno": 2018, "portata": 200, "tipo": "piastre", "bypass": True, "velocita": True, "sec": -35},
    {"anno": 2018, "portata": 800, "soloResidenziale": True, "tipo": "piastre", "bypass": True, "velocita": True, "sec": -12},
    {"anno": 2018, "portata": 800, "soloResidenziale": False, "tipo": "piastre"}, {"anno": 2018, "portata": 3000, "tipo": "termo"},
    {"anno": 2015, "portata": 3000, "tipo": "piastre"}, {"portata": None}, {"portata": 300, "tipo": "piastre", "watt": 20},
    {"anno": 2018, "portata": 3600, "direzione": "uni", "tipo": "piastre", "velocita": True, "dpImm": 120, "etaImm": 0.5},
]


@pytest.fixture(scope="module")
def sito(tmp_path_factory):
    if not NODE:
        pytest.skip("node non installato")
    g = np.random.default_rng(33)
    n = 8766
    i = np.arange(n)
    t = np.round((11 + 14 * -np.cos(2 * np.pi * (i / 24 - 15) / 365.25) + 6 * np.cos(2 * np.pi * (i % 24 - 14) / 24) + g.normal(0, 4, n)) * 10) / 10
    ur = np.round(np.clip(65 - 20 * np.cos(2 * np.pi * (i % 24 - 14) / 24) + g.normal(0, 15, n), 10, 100))
    t[g.integers(0, n, 30)] = np.nan
    casi = {"serie": {"inizio": "2023-01-01T00:00Z", "p": P.pressione(250), "t": [None if math.isnan(v) else float(v) for v in t], "ur": ur.tolist()},
            "opzioni": OPZIONI, "freecooling": FC, "economia": ECONOMIA, "regolamento": REG}
    f = tmp_path_factory.mktemp("rec") / "casi.json"
    f.write_text(json.dumps(casi), encoding="utf-8")
    js = json.loads(subprocess.run([NODE, str(QUI / "recuperatori_node.js"), str(f)], capture_output=True, text=True, encoding="utf-8", check=True).stdout)
    fl = lambda v: np.array([np.nan if q is None else q for q in v], dtype=float)  # noqa: E731
    tt = np.array([np.nan if q is None else q for q in casi["serie"]["t"]], dtype=np.float32).astype(float)
    return casi, js, {"t": tt, "x": fl(js["x"]), "h": fl(js["h"]), "p": casi["serie"]["p"], "mese": js["mese"], "ora": js["ora"], "dow": js["dow"], "anni": js["anni"]}


def uguali(a, b, dove=""):
    if isinstance(b, dict):
        assert set(a) == set(b), (dove, set(a) ^ set(b))
        for k in b:
            uguali(a[k], b[k], f"{dove}.{k}")
    elif isinstance(b, (list, tuple)):
        assert len(a) == len(b), dove
        for k, (u, v) in enumerate(zip(a, b)):
            uguali(u, v, f"{dove}[{k}]")
    elif b is None or (isinstance(b, float) and math.isnan(b)):
        assert a is None, dove
    elif isinstance(b, (bool, str)):
        assert a == b, dove
    else:
        assert a == pytest.approx(b, rel=1e-9, abs=1e-9), dove


@pytest.mark.parametrize("k", range(len(OPZIONI)))
def test_parita(sito, k):
    casi, js, d = sito
    r = R.confronta(d, casi["opzioni"][k])
    uguali(js["casi"][k], r)
    q = r["tipi"]
    assert q["piastre"]["oreBrina"] > 0 and q["piastre"]["oreBypass"] > 0 and q["entalpico"]["oreUmidaSempre"] > 0      # le prove passano per i casi
    if k == 1:
        assert q["piastre"]["oreEvap"] > 0 and q["piastre"]["acqua"] > 0 and q["entalpico"]["acqua"] == 0 and q["piastre"]["kwhPre"] > 0
    if k >= 2:
        assert q["termo"]["oreLimitate"] > 0


def test_stessi_numeri_di_freecooling(sito):
    """Piastre ed entalpico = freecooling.py (e aria_freecooling.js) a parità di dati, mese per mese."""
    casi, js, d = sito
    for o, tipo, dati, rj in ((FC[0], "piastre", {"V": 3000, "tipi": {"piastre": {"epsS": 0.73, "dP": 150}}}, js["freecooling"][0]),
                              (FC[1], "entalpico", {"V": 3000, "tipi": {"entalpico": {"epsS": 0.75, "epsL": 0.6, "dP": 130, "ausiliari": 0}}}, js["freecooling"][1])):
        a = F.riassumi(F.calcola(d["t"], d["x"], d["h"], d["p"], o), np.arange(len(d["t"])), d["anni"], np.array(d["mese"]))
        b = R.confronta(d, dati, [tipo])["tipi"][tipo]
        for x, y in (("kwhInverno",) * 2, ("kwhEstate",) * 2, ("kwhPerso",) * 2, ("oreBrina",) * 2, ("oreRecupero",) * 2, ("kwhElettrici", "kwhEl"), ("piccoInverno",) * 2, ("piccoEstate",) * 2):
            assert b[y] == pytest.approx(a[x], rel=1e-9) and rj[x] == pytest.approx(a[x], rel=1e-9), (tipo, x)
        for x, y in (("kwhInverno",) * 2, ("kwhEstate",) * 2, ("oreBrina",) * 2, ("kwhElettrici", "kwhEl")):
            assert b["mensile"][y] == pytest.approx(a["mensile"][x], rel=1e-9, abs=1e-9), (tipo, x)


def test_economia_e_regolamento_in_node(sito):
    casi, js, _ = sito
    for (q, e), r in zip(ECONOMIA, js["economia"]):
        uguali(r, R.economia(q, e))
    r = js["regolamento"]
    assert [q["esito"] for q in r] == ["ok", "no", "no", "ok", "ok", "no", "dati", "fuori", "fuori", "dati", "fuori", "no"]
    assert [q["campo"] for q in r[4:7]] == ["residenziale", "residenziale", "non residenziale"]
    sfp = r[0]["righe"][-1]
    assert sfp["valore"] == pytest.approx(300 / 0.55 + 250 / 0.5) and sfp["limite"] == pytest.approx(R.sfp_limite(2018, 3600, False, 0.8))
    assert r[1]["righe"][-1]["limite"] == pytest.approx(R.sfp_limite(2018, 10800, True, 0.7, "medio")) and r[1]["righe"][-1]["esito"] == "no"
    assert r[2]["righe"][2]["esito"] == "no" and r[2]["righe"][1]["esito"] == "no" and r[2]["righe"][-1]["valore"] is None
