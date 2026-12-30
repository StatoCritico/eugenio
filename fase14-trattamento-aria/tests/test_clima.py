"""Clima per il trattamento aria (30/12/2026): aria/clima.py, casi a mano e parità con fase5-sito/sito/clima_aria.js e con
la lettura dell'anno tipo di scelta_aria.js. La parte node si salta se node manca."""
from __future__ import annotations

import datetime as dt
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

QUI = Path(__file__).resolve().parent
sys.path.insert(0, str(QUI.parent))
from aria import clima as K  # noqa: E402
from aria import psicro as P  # noqa: E402

NODE = shutil.which("node")
UTC = dt.timezone.utc
CASI = {
    "istat": "099014", "anni": 3, "fine": "2026-11-01T12:00:00Z", "gruppo": {"da": "01/06", "a": "30/09", "oraDa": 8, "oraA": 18, "giorni": "feriali", "anni": 2},
    "giornate": [{"stagione": "estate", "livello": 1}, {"stagione": "inverno", "livello": 99}, {"stagione": "estate", "livello": 0.4, "giorni": 7},
                 {"stagione": "estate", "livello": 5, "gruppo": True, "giorni": 40}],
    "coppie": [[-1, 80], [-1, 5], [26, 50], [60, 30], [10.5, 99]],
    "tipo": {"istat": "099014", "comune": "Rimini", "quota_m": 9, "inizio": "2025-01-01T00:00:00+01:00", "periodo": "2017-2026",
             "t": [round(12 - 10 * float(np.cos(2 * np.pi * i / 8760)), 1) for i in range(8760)], "ur": [50 + i % 40 for i in range(8760)]},
}


def _serie(t, ur, inizio=dt.datetime(2025, 12, 31, 23, tzinfo=UTC)):
    return {"t": np.asarray(t, np.float32), "ur": np.asarray(ur, np.float32), "p": 101325.0, "inizio": inizio}


# ------------------------------------------------------------------------------------------------ casi a mano
def test_giornata_tipo_a_mano():
    # 10 giorni di gennaio, T = giorno + ora/10 (massima alle 23): livello 0,0001 % → T di progetto = la massima del 10° giorno
    t = [g + o / 10 for g in range(10) for o in range(24)]
    g = K.giornata_tipo(_serie(t, [50] * 240), "estate", 1e-4, giorni=1)
    assert g["tProgetto"] == pytest.approx(11.3, abs=1e-3) and g["giorni"] == ["2026-01-10"] and g["oraPiccoT"] == g["oraPiccoH"] == 23
    assert g["t"] == pytest.approx([9 + o / 10 for o in range(24)], abs=1e-5) and g["ur"] == pytest.approx([50] * 24, abs=1e-3)
    # entro 1 K ci sono due giorni (scarti 0 e 1), ma se ne tengono almeno 5: media dei giorni 6-10
    g = K.giornata_tipo(_serie(t, [50] * 240), "estate", 1e-4)
    assert g["giorniUsati"] == 5 and g["t"][0] == pytest.approx(7, abs=1e-5) and g["scartoMax"] == pytest.approx(4, abs=1e-3)
    # inverno: la minima più vicina, picco all'ora più fredda
    i = K.giornata_tipo(_serie(t, [50] * 240), "inverno", 99.9999, giorni=1)
    assert i["giorni"] == ["2026-01-01"] and i["oraPiccoT"] == 0 and i["h"][0] == min(i["h"])
    # un giorno con un buco non si usa
    t[-1] = np.nan
    assert "2026-01-10" not in K.giornata_tipo(_serie(t, [50] * 240), "estate", 1, giorni=3)["giorni"]
    assert K.giornata_tipo(_serie([1] * 20, [50] * 20), "estate") is None


def test_bin_plausibile_brina_a_mano():
    # quattro ore locali dalle 0 del 01/01: due nella classe [2, 3), una sotto zero, una senza dato
    s = _serie([2.0, 2.9, -0.1, np.nan], [90, 70, 95, 50])
    r = K.bin_tabella(s, fasce=[(0, 2), (2, 4)])
    assert [(q["da"], q["a"], q["mese"], q["fascia"], q["ore"]) for q in r] == [(-1, 0, 1, 1, 1), (2, 3, 1, 0, 2)]
    assert r[1]["ur"] == 80 and r[1]["t"] == pytest.approx(2.45, abs=1e-6)
    assert r[1]["x"] == pytest.approx((P.x_da_ur(2, 90, 101325) + P.x_da_ur(2.9, 70, 101325)) / 2, rel=1e-6)
    b = K.brina_esterna(s)
    assert (b["ore"], b["oreValide"], b["mesi"][0]) == (2, 3, 2)                 # 2,0 °C/90 % e −0,1 °C/95 %
    u = _serie(np.full(1001, 10.0), np.linspace(40, 90, 1001))
    q = K.plausibile(u, 10.5, 41)
    assert q["ok"] and q["urMin"] == pytest.approx(40.25, abs=1e-3) and q["urMax"] == pytest.approx(89.75, abs=1e-3) and q["urTipica"] == pytest.approx(65)
    assert K.plausibile(u, 10, 40)["ok"] is False and K.plausibile(u, 30, 50)["ok"] is None and K.plausibile(u, 30, 50)["fuori"]
    assert K.bin_tabella(s, indici=[3]) == []


def test_anno_tipo_ora_solare():
    s = K.da_anno_tipo(CASI["tipo"])
    C = P.campi_orari(s["inizio"], s["n"])
    assert s["inizio"] == dt.datetime(2024, 12, 31, 23, tzinfo=UTC) and (C["mmgg"][0], C["ora"][0]) == (101, 0)
    assert (C["mmgg"][-1], C["ora"][-1]) == (1231, 23) and C["ora"][181 * 24] == 1       # d'estate l'ora locale è una in più
    with pytest.raises(ValueError):
        K.da_anno_tipo({**CASI["tipo"], "ur": None})


# ------------------------------------------------------------------------------------------------ parità con il sito
@pytest.fixture(scope="module")
def js(tmp_path_factory):
    if not NODE:
        pytest.skip("node non installato")
    f = tmp_path_factory.mktemp("clima") / "casi.json"
    f.write_text(json.dumps(CASI), encoding="utf-8")
    r = subprocess.run([NODE, str(QUI / "clima_node.js"), str(f)], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def _da_js(S):
    f = lambda v: np.array([np.nan if q is None else q for q in v], np.float32)  # noqa: E731
    return {"t": f(S["t"]), "ur": f(S["ur"]), "p": S["p"], "inizio": dt.datetime.fromtimestamp(S["inizio"] / 1000, UTC)}


def _uguali(a, b, dove=""):
    if isinstance(b, dict):
        for k in b:
            _uguali(a[k], b[k], f"{dove}.{k}")
    elif isinstance(b, (list, tuple)):
        assert len(a) == len(b), dove
        for k, (x, y) in enumerate(zip(a, b)):
            _uguali(x, y, f"{dove}[{k}]")
    elif isinstance(b, float):
        assert (a is None and b != b) or a == pytest.approx(b, rel=1e-6, abs=1e-6), dove
    else:
        assert a == b, dove


def test_parita(js):
    s, idx = _da_js(js["serie"]), js["indici"]
    for g, a in zip(CASI["giornate"], js["giornate"]):
        _uguali(a, K.giornata_tipo(s, g["stagione"], g["livello"], g.get("giorni", K.GIORNI), idx if g.get("gruppo") else None), str(g))
    _uguali(js["bin"], K.bin_tabella(s), "bin")
    _uguali(js["binGruppo"], K.bin_tabella(s, idx, 2, [(22, 6), (8, 18)]), "binGruppo")
    assert sum(r["ore"] for r in js["bin"]) == int((np.isfinite(s["t"]) & np.isfinite(s["ur"])).sum())
    for (t, u), a in zip(CASI["coppie"], js["plausibili"]):
        _uguali(a, K.plausibile(s, t, u), f"{t} {u}")
    _uguali(js["brina"], K.brina_esterna(s), "brina")
    _uguali(js["brina2"], K.brina_esterna(s, idx, 0, 20, 70), "brina2")
    T = K.da_anno_tipo(CASI["tipo"])
    _uguali([js["tipo"]["t"], js["tipo"]["ur"]], [T["t"].astype(float).tolist(), T["ur"].astype(float).tolist()], "tipo")


def test_testi_e_fasce(js):
    a = js["avvisi"]
    assert a[0] == a[2] == "" and a[1].startswith("Condizione irreale: a −1 °C, nelle ore vere di Prova") and "nessuna ora a 60 °C" in a[3]
    f = js["fasce"]
    assert f[0]["fasce"] == [[0, 4], [4, 8]] and f[0]["avviso"].startswith("16 ore") and f[1]["fasce"] == [[22, 6]]
    assert all(q["errore"] and not q["fasce"] for q in f[2:6]) and f[6] == {"fasce": [[0, 24]], "errore": "", "avviso": ""}
    t = js["tipo"]
    assert t["inizio"] == dt.datetime(2024, 12, 31, 23, tzinfo=UTC).timestamp() * 1000 and t["annoTipo"] is True and t["n"] == 8760
    assert (t["ora0"], t["giorno0"], t["oraLuglio"], t["ultima"]) == (0, 101, 1, [1231, 23])
    assert js["senza"].startswith("true L'anno tipo sul server non ha ancora l'umidità")
