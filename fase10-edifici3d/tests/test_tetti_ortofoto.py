"""Indizi dei tetti dall'ortofoto (tetti_ortofoto.py, 31/12/2026) su foto sintetiche."""
import math

import numpy as np
import pytest

pytest.importorskip("rasterio")
from shapely import affinity  # noqa: E402
from shapely.geometry import box  # noqa: E402

from edifici3d import tetti_ortofoto as O  # noqa: E402

X0, Y1, PASSO, LATO = 1000.0, 5000.0, 0.2, 200
TEGOLA_SOLE, TEGOLA_OMBRA, GRIGIO, PRATO = (205, 140, 105), (150, 95, 75), (150, 150, 152), (95, 125, 70)


def _foto(tetti, seme=0):
    """tetti = [(sagoma nella foto, colore, colore dell'altra falda o None, asse)]"""
    n = int(LATO / PASSO)
    rgb = np.empty((n, n, 3))
    rgb[:] = PRATO
    X, Y = np.meshgrid(X0 + (np.arange(n) + 0.5) * PASSO, Y1 - (np.arange(n) + 0.5) * PASSO)
    for g, c1, c2, asse in tetti:
        a, b, c, d = g.bounds
        m = (X > a) & (X < c) & (Y > b) & (Y < d)
        rgb[m] = c1
        if c2:
            rgb[m & ((Y > (b + d) / 2) if asse == "x" else (X > (a + c) / 2))] = c2
    rgb += np.random.default_rng(seme).normal(0, 6, rgb.shape)
    return O.Foto(O.rgb_in_lab(rgb.clip(0, 255)), X0, Y1, PASSO)


def _quartiere():
    """16 case con altezze diverse, posate in cartografia."""
    out = []
    for i in range(16):
        x, y = X0 + 12 + 46 * (i % 4), Y1 - 34 - 46 * (i // 4)
        out.append((box(x, y, x + 18, y + 10), 6.0 + (i * 7) % 13))
    return out


def test_solo_agea():
    """Decisione di Paolo del 31/12/2026: solo le tessere AGEA; RER e Toscana «da confermare» restano fuori."""
    R = O.regole()
    assert R["fonti_ammesse"] == ["agea"] and R["ipotesi"]["attiva"] is False


def test_lab():
    lab = O.rgb_in_lab(np.array([[255, 255, 255], [0, 0, 0], [255, 0, 0]]))
    assert lab[0] == pytest.approx([100, 0, 0], abs=0.1) and lab[1] == pytest.approx([0, 0, 0], abs=0.1)
    assert lab[2] == pytest.approx([53.2, 80.1, 67.2], abs=0.3)


def test_scarto_proporzionale_all_altezza():
    k = (0.20, -0.12)
    case = _quartiere()
    foto = _foto([(affinity.translate(g, h * k[0], h * k[1]), TEGOLA_SOLE, None, "x") for g, h in case])
    z = O.scarto_zona(foto, [g for g, _h in case], [h for _g, h in case])
    assert z["valido"] and z["kx"] == pytest.approx(k[0], abs=0.03) and z["ky"] == pytest.approx(k[1], abs=0.03)


def test_pochi_edifici_o_senza_altezza_zona_non_valida():
    case = _quartiere()[:3]
    foto = _foto([(g, GRIGIO, None, "x") for g, _h in case])
    z = O.scarto_zona(foto, [g for g, _h in case], [None, 8.0, 9.0])
    assert not z["valido"] and O.indizi(foto, case[1][0], 8.0, z) is None


@pytest.mark.parametrize("asse,atteso,lato", [("x", 90.0, "lungo"), ("y", 0.0, "corto")])
def test_tegole_e_colmo(asse, atteso, lato):
    """Il colmo si legge dal contrasto anche quando corre lungo il lato corto (la sola sagoma direbbe il contrario)."""
    g = box(X0 + 50, Y1 - 70, X0 + 68, Y1 - 60)
    foto = _foto([(g, TEGOLA_SOLE, TEGOLA_OMBRA, asse)])
    i = O.indizi(foto, g, 8.0, {"kx": 0.0, "ky": 0.0, "valido": True})
    assert i["materiale"] == "tegole_coppi" and i["falde_probabili"] is True
    assert i["colmo"]["asse"] == lato
    assert abs((i["colmo"]["azimut"] - atteso + 90) % 180 - 90) < 2


def test_grigio_non_dice_piano():
    g = box(X0 + 50, Y1 - 70, X0 + 68, Y1 - 60)
    i = O.indizi(_foto([(g, GRIGIO, None, "x")]), g, 8.0, {"kx": 0.0, "ky": 0.0, "valido": True})
    assert i["materiale"] == "grigio" and "falde_probabili" not in i and "colmo" not in i


def test_ipotesi_solo_se_accesa():
    g = box(0, 0, 18, 10)
    ind = {"falde_probabili": True, "colmo": {"asse": "corto", "azimut": 0.0, "forza": 0.6}}
    assert O.ipotesi(g, ind) is None
    R = {**O.regole(), "ipotesi": {**O.regole()["ipotesi"], "attiva": True}}
    h = O.ipotesi(g, ind, R)
    assert h["stima"] is True and h["salita"] == pytest.approx(9 * math.tan(math.radians(20)), abs=0.01)
    assert O.ipotesi(g, {"materiale": "grigio"}, R) is None
