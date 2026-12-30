"""Destratificazione: caso svolto a mano, proprietà, parità con destratificazione.js (node) e plausibilità con i risparmi
misurati in letteratura (fonti in FORMULE_DESTRATIFICAZIONE.md)."""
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
from aria import destratificazione as D  # noqa: E402

NODE = shutil.which("node")
C0 = dict(L=50, W=30, hTrave=8, hColmo=9.5, zr=1.5, zAlto=8, uCopertura=1.0, uLucernari=3, lucernari=10, uPareteAlta=.8, uPareteBassa=.8,
          uPavimento=.25, ricambi=.5, zUscita=6, tb=18, apporti=5)
# caso a mano: tetto piano, niente lucernari, pavimento e ricambio nulli
CM = dict(L=20, W=10, hTrave=6, hColmo=6, zr=1, zAlto=6, uCopertura=1, uLucernari=3, lucernari=0, uPareteAlta=.5, uPareteBassa=.5, uPavimento=0,
          ricambi=0, zUscita=6, tb=20, apporti=0)
ECO = dict(rendimento=.85, pci=9.52, prezzo=.9, prezzoEl=.25, investimento=12000, manutenzione=200, tasso=6, anni=15, co2=.213, co2El=.2)
STRAT = dict(basso=.2, tipico=.5, alto=1.0, dtRif=20, modello="proporzionale")


def serie(media=6.0, amp=9.0, n=8760):
    """Anno sintetico: ciclo annuale e giornaliero; mese approssimato."""
    h = np.arange(n)
    te = media + 7 - amp * np.cos(2 * np.pi * h / 8760) - 4 * np.cos(2 * np.pi * (h % 24 - 3) / 24)
    return te, np.minimum(12, h // 730 + 1)


def test_caso_a_mano():
    """Tetto 200 m² · 1 = 200 W/K; pareti 60 m di perimetro: 60·6·0,5 = 180 W/K; H = 380 W/K.
    K: tetto 200·(6 − 1) = 1000; pareti alte 60·5·0,5 = 150 W/K a 2,5 m sopra la quota: 375; K = 1375 W·m/K.
    Te = 0: calore uniforme 380·20 = 7,6 kW; gradiente 0,8 → +1,1 kW = 8,7; con residuo 0,2 → 7,875 kW."""
    k = D.coefficienti(CM, 101325)
    assert (k["H"]["totale"], k["K"]["totale"]) == pytest.approx((380, 1375))
    strat = dict(g=.8, dtRif=20, modello="proporzionale")
    e = D.energia([0.0], [1], 1, CM, 101325, strat, dict(gRes=.2, soglia=2, kW=.1))
    assert (e["uniforme"], e["stratificato"], e["dopo"], e["elettrici"]) == pytest.approx((7.6, 8.7, 7.875, .1))
    # Te = 10: gradiente dimezzato (0,4): 380·10 + 1375·0,4 = 4,35 kW; salto 0,4·5 = 2 °C, appena alla soglia
    e = D.energia([10.0], [1], 1, CM, 101325, strat, dict(gRes=.2, soglia=2, kW=.1))
    assert (e["stratificato"], e["dopo"]) == pytest.approx((4.35, 4.075))
    e = D.energia([10.0], [1], 1, CM, 101325, strat, dict(gRes=.2, soglia=2.01, kW=.1))
    assert e["risparmio"] == e["elettrici"] == 0
    r = D.convenienza(dict(risparmio=8500, elettrici=400), dict(ECO, pci=10, prezzo=1, manutenzione=100, investimento=5000, tasso=0, anni=10))
    assert (r["combustibile"], r["netto"], r["van"]) == pytest.approx((1000, 800, 3000)) and r["rientro"] == pytest.approx(6.25)


def test_volume_e_tetto_a_falde():
    q = D.geometria(C0)
    assert q["volume"] == pytest.approx(50 * 30 * 8.75)
    assert q["copertura"] == pytest.approx(2 * 50 * math.sqrt(15 ** 2 + 1.5 ** 2))


def test_ventilatori_portata_distanza_e_corrente():
    m = D.MACCHINE["piccoli"]
    v = D.ventilatori(C0, m, 3, .5)
    assert v["nPasso"] == 4 * 3 and v["nPortata"] == math.ceil(3 * 13125 / 5000) and v["n"] == 12
    assert v["passoL"] <= m["passo"] and v["passoW"] <= m["passo"] and len(v["punti"]) == v["n"]
    assert D.ventilatori(C0, m, 10, .5)["n"] >= 27                       # comanda la portata
    h = D.ventilatori(C0, D.MACCHINE["hvls"], 3, .5)
    assert "corrente" in h["avvisi"] and 100 < h["pUno"] < 160            # Toronto: circa 150 W medi se 4.000 ore (stima)
    su = D.ventilatori(C0, dict(D.MACCHINE["hvls"], verso="su"), 3, .5)
    assert su["vSotto"] is None and su["gRes"] == .25 and "corrente" not in su["avvisi"]
    assert "macchina-impossibile" in D.ventilatori(C0, dict(m, P=5), 3, .5)["avvisi"]
    assert "non-arriva" in D.ventilatori(dict(C0, hTrave=20, hColmo=20), dict(m, Q=1500, h=19), 3, 1)["avvisi"]


def test_mai_zero_e_monotono():
    te, mese = serie()
    v = dict(gRes=.1, soglia=1.5, kW=1)
    prima = -1
    for g in (.3, .5, 1, 2):
        e = D.energia(te, mese, 1, C0, 101325, dict(g=g, dtRif=20, modello="proporzionale"), v)
        assert e["uniforme"] < e["dopo"] <= e["stratificato"] and e["risparmio"] >= prima
        assert sum(e["parti"].values()) == pytest.approx(e["eccesso"])
        prima = e["risparmio"]


def test_plausibile_con_le_misure():
    """Hangar canadesi: fino al 38 % di calore in più con 8 °C fra pavimento e tetto; tetto poco isolato, freddo continuo.
    Magazzino di Toronto: 19,3 % di gas in meno con 4 °C in meno al tetto e 1,5 °C in più in basso (parte coperta)."""
    hangar = dict(C0, L=80, W=60, hTrave=12, hColmo=12, zr=1, zAlto=12, zUscita=12, uCopertura=.6, lucernari=0, uPareteAlta=.6, ricambi=.5, apporti=0)
    e = D.energia([-4.0], [1], 1, hangar, 101325, dict(g=8 / 11, dtRif=20, modello="costante"), None)
    assert .15 < e["quotaEccesso"] < .38
    toronto = dict(C0, L=120, W=72, hTrave=8.4, hColmo=8.4, zAlto=8.4, zUscita=8.4, uCopertura=.5, lucernari=0, tb=23, apporti=0)
    e = D.energia([-2.0], [1], 1, toronto, 101325, dict(g=6 / 6.9, dtRif=20, modello="costante"), dict(gRes=.06, soglia=1, kW=0))
    assert .10 < e["quota"] < .22                                       # non oltre 6 °C su 25


def test_ordine_di_grandezza_della_scheda_francese():
    """7.200 kWh cumulati per kW di riscaldamento ad aria, 15 anni al 4 %: 623 kWh/anno per kW. Riscaldamento continuo,
    gradiente alto: il modello deve stare fra un quinto e una volta e mezza (è più prudente)."""
    te, mese = serie(4)
    anno = 7200 / sum(1.04 ** -k for k in range(15))
    assert anno == pytest.approx(623, abs=1)
    e = D.energia(te, mese, 1, C0, 101325, dict(g=1.0, dtRif=20, modello="proporzionale"), dict(gRes=.1, soglia=1.5, kW=1))
    assert .2 * anno < e["risparmio"] / e["picco"] < 1.5 * anno


def confronta(a, b, dove=""):
    if isinstance(a, dict):
        assert set(a) == set(b), dove
        for k in a:
            confronta(a[k], b[k], f"{dove}.{k}")
    elif isinstance(a, (list, tuple)):
        assert len(a) == len(b), dove
        for i, (x, y) in enumerate(zip(a, b)):
            confronta(x, y, f"{dove}[{i}]")
    elif isinstance(a, float) and math.isinf(a):
        assert b == "inf", dove
    elif isinstance(a, (int, float)) and not isinstance(a, bool):
        assert b == pytest.approx(a, rel=1e-9, abs=1e-6), dove
    else:
        assert a == b, dove


@pytest.mark.skipif(not NODE, reason="node non disponibile")
def test_parita_js(tmp_path):
    te, mese = serie()
    te[100:110] = np.nan
    imp, casi = dict(ricambi=3, soglia=1.5), []
    for c in (C0, CM, dict(C0, tb=15, apporti=25, zUscita=1)):
        for m in D.MACCHINE.values():
            for s in (STRAT, dict(STRAT, modello="costante")):
                casi.append(dict(c=c, p=99761, strat=s, mac=m, imp=imp, eco=ECO))
    casi += [dict(casi[0], eco=dict(ECO, prezzo=None, co2=None)), dict(casi[0], eco=dict(ECO, tasso=0, investimento=1e9)),
             dict(casi[2], mac=dict(D.MACCHINE["hvls"], verso="su")), dict(casi[0], imp=dict(ricambi=14, soglia=1.5))]
    mis = dict(tAlto=24, tBasso=18, zAlto=8, zBasso=1.5, tEsterna=3)
    f = tmp_path / "casi.json"
    f.write_text(json.dumps(dict(te=[None if math.isnan(x) else x for x in te], mese=mese.tolist(), anni=1.5, casi=casi, misura=mis)))
    js = json.loads(subprocess.run([NODE, str(QUI / "destratificazione_node.js"), str(f)], capture_output=True, text=True, check=True).stdout)
    confronta(D.geometria(C0), js["geometria"])
    confronta(D.da_misura(mis), js["misura"])
    confronta({k: list(v) for k, v in D.SISTEMI.items()}, js["sistemi"])
    for k, m in D.MACCHINE.items():
        assert {n: js["macchine"][k][n] for n in m} == m
    for i, x in enumerate(casi):
        confronta(D.analisi(te, mese, 1.5, x["c"], x["p"], x["strat"], x["mac"], x["imp"], x["eco"]), js["casi"][i], str(i))
