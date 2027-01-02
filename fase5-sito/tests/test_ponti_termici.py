"""Ponti termici a metri (edificio_ponti.js, 02/01/2027). I coefficienti di EuGEnio si rifanno qui con un calcolo alle differenze finite
indipendente (numpy e scipy); lunghezze e conto si controllano con casi a mano. Nessuna rete."""
from __future__ import annotations

import pytest

from test_edifici_energia import SITO, node, pytestmark  # noqa: F401

FUORI, DENTRO, DX = -1.0, -2.0, 0.02
TESTA = f"const B = require('{SITO}/edificio_ponti.js');"


def _risolvi(k, rsi):
    """k[x, y]: λ oppure FUORI/DENTRO. Flusso dall'interno (W/m con 1 K) e temperatura minima delle superfici interne (0 fuori, 1 dentro)."""
    np, sp = pytest.importorskip("numpy"), pytest.importorskip("scipy.sparse")
    from scipy.sparse.linalg import spsolve
    sol = k > 0
    n, idx = int(sol.sum()), np.full(k.shape, -1)
    idx[sol] = np.arange(n)
    diag, b, righe, col, val, sup = np.zeros(n), np.zeros(n), [], [], [], []
    for asse in (0, 1):
        m = k.shape[asse]
        a, c, ia, ic = np.take(k, range(m - 1), asse), np.take(k, range(1, m), asse), np.take(idx, range(m - 1), asse), np.take(idx, range(1, m), asse)
        q = (a > 0) & (c > 0)
        g = 1 / (0.5 / a[q] + 0.5 / c[q])
        np.add.at(diag, ia[q], g)
        np.add.at(diag, ic[q], g)
        righe += [ia[q], ic[q]]
        col += [ic[q], ia[q]]
        val += [-g, -g]
        for s, aria, ii in ((a, c, ia), (c, a, ic)):
            for tipo, r in ((FUORI, 0.04), (DENTRO, rsi)):
                q = (s > 0) & (aria == tipo)
                g = DX / (0.5 * DX / s[q] + r)
                np.add.at(diag, ii[q], g)
                if tipo == DENTRO:
                    np.add.at(b, ii[q], g)
                    sup.append((ii[q], g))
    d = np.arange(n)
    t = spsolve(sp.coo_matrix((np.concatenate([*val, diag]), (np.concatenate([*righe, d]), np.concatenate([*col, d]))), shape=(n, n)).tocsc(), b)
    return sum(float((g * (1 - t[i])).sum()) for i, g in sup), min(float((1 - g * (1 - t[i]) * rsi / DX).min()) for i, g in sup if len(i))


def _c(m):
    return round(m / DX)


def _muro(caso, lam):                                                   # strati da fuori a dentro
    st = {"esterno": [(.12, .035), (.30, lam)], "interno": [(.30, lam), (.08, .035)], "intercapedine": [(.12, .6), (.08, .036), (.12, .6)]}.get(caso, [(.30, lam)])
    return [x for d, y in st for x in [y] * _c(d)], 1 / (.17 + sum(d / y for d, y in st))


def _nodo(nome, caso, lam):
    """ψ con le dimensioni esterne e fattore di temperatura."""
    import numpy as np
    p, u = _muro(caso, lam)
    p, s = np.array(p), len(p)
    if nome in ("angolo", "rientrante"):
        n = _c(1.6) + s
        d = np.minimum.outer(np.arange(n), np.arange(n))
        q, oltre, prima = (p, DENTRO, FUORI) if nome == "angolo" else (p[::-1], FUORI, DENTRO)
        k = np.full((n + 1, n + 1), prima)
        k[1:, 1:] = np.where(d < s, q[np.minimum(d, s - 1)], oltre)
        uno = u * 2 * (n if nome == "angolo" else n - s) * DX
    elif nome in ("solaio", "balcone"):
        e, h, t = _c(1.2), _c(1.2), _c(.24)
        k = np.full((e + s + _c(1), 2 * h + t), FUORI)
        k[e + s:] = DENTRO
        k[e:e + s] = p[:, None]
        k[e + s:, h:h + t] = 1.0
        k[e + (_c(.12) if caso == "esterno" and nome == "solaio" else 0):e + s, h:h + t] = 2.0
        if nome == "balcone":
            k[:e + s, h:h + _c(.20)] = 2.0
        uno = u * (2 * h + t) * DX
    else:                                                               # spalla della finestra: telaio di 6 cm in mezzo al muro, U 2,0
        h, w, o, iso = _c(1.4), _c(.10), _c(.3), _c(.12) if caso == "esterno" else 0
        k = np.full((2 * o + s, h + w), FUORI)
        k[o + s:] = DENTRO
        k[o:o + s, :h] = p[:, None]
        x0 = o + iso + (s - iso - (_c(.08) if caso == "interno" else 0)) // 2 - _c(.06) // 2
        k[x0 + _c(.06):, h:] = DENTRO
        k[x0:x0 + _c(.06), h:] = .06 / (.5 - .17)
        uno = u * h * DX + 2.0 * w * DX
    return _risolvi(k, .13)[0] - uno, _risolvi(k, .25)[1], u


def test_coefficienti_rifatti_alle_differenze_finite():
    t = node(TESTA + "console.log(JSON.stringify({ U0: B.U0, SENZA: B.SENZA, CON: B.CON }));")
    for nome in ("angolo", "rientrante", "solaio", "balcone", "spalla"):
        for j, lam in ((2, .4), (4, .9)):
            psi, f, u = _nodo(nome, "nessuno", lam)
            assert (psi, f, u) == pytest.approx((t["SENZA"][nome][0][j], t["SENZA"][nome][1][j], t["U0"][j]), abs=0.011), (nome, lam)
        for caso in ("esterno", "interno", "intercapedine"):
            psi, f, _ = _nodo(nome, caso, .45)
            assert (psi, f) == pytest.approx(t["CON"][caso][nome], abs=0.011), (nome, caso)


def test_lunghezze_e_conto_a_mano():
    r = node(TESTA + """
      const q = (x, y, w, h) => [[x, y], [x + w, y], [x + w, y + h], [x, y + h], [x, y]], c = (id, ring, o = {}) => ({ id, edificio: 1, ring, gronda: 9, colmo: null, tetto: "piano", ...o }), sp = (k, v = []) => B.spigoli(k, E.partiFacciate(k, v));
      const elle = [[0, 0], [20, 0], [20, 10], [10, 10], [10, 20], [0, 20], [0, 0]];
      const L = B.lunghezze({ facciate: 540, interpiano: 3, perimetro: 60, spigoli: { sporgenti: 36, rientranti: 0 }, vetrata: 90, finLarghezza: 1.2, finAltezza: 1.5, balconi: 20 });
      const s = { isolamento: "nessuno", U: 1.09, Utetto: 1.4, zona: "E", sotto: "terreno" };
      console.log(JSON.stringify({ rett: sp([c(1, q(0, 0, 20, 10))]), orario: sp([c(1, q(0, 0, 20, 10).reverse())]), elle: sp([c(1, elle)]), schiera: sp([c(1, q(0, 0, 20, 10))], [c(2, q(20, 0, 20, 10), { edificio: 2 })]), L, oggi: B.conto(L, s), scritto: B.conto(L, s, { balcone: { L: 0 }, solaio: { psi: 1 } }),
        dm: [B.nodo("solaio", { ...s, isolamento: "interno" }), B.nodo("solaio", { ...s, isolamento: "interno", zona: "B" }), B.nodo("spalla", { ...s, isolamento: "esterno", zona: "F" }), B.nodo("spalla", { ...s, isolamento: "esterno", risvolto: true })], terra: ["terreno", "portico", "cantina"].map((sotto) => B.nodo("terra", { ...s, sotto }).psi) }));""")
    assert r["rett"] == pytest.approx({"sporgenti": 36, "rientranti": 0}) == r["orario"]
    assert r["elle"] == pytest.approx({"sporgenti": 45, "rientranti": 9})
    assert r["schiera"] == pytest.approx({"sporgenti": 18, "rientranti": 0})                 # due spigoli stanno contro il vicino
    L = r["L"]                                                                               # 50 finestre; 540/3 − 60 = 120 m di solai, 20 con balcone
    assert (L["solaio"], L["balcone"], L["davanzale"], L["spalla"], L["tetto"]) == pytest.approx((100, 20, 60, 150, 60))
    assert r["oggi"]["totale"] == pytest.approx(36 * -.50 + 100 * .51 + 20 * .49 + 60 * -.40 + 60 * .23 + 150 * .09 + 60 * .79)
    assert r["scritto"]["totale"] == pytest.approx(r["oggi"]["totale"] - 20 * .49 + 100 * .49)
    assert [(x["psi"], x["fonte"][:2]) for x in r["dm"]] == [(.49, "DM"), (.46, "DM"), (.26, "DM"), (.12, "ca")]
    assert r["terra"] == pytest.approx([0, -.40, -.20])
