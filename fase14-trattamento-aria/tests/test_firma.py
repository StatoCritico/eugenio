"""Firma energetica con la temperatura: aria/firma.py, dati sintetici con parametri noti da ritrovare, un caso con ogni tipo di
errore nei dati, controlli indipendenti con scipy e parità con il sito (firma_energetica.js in node, saltata se node manca)."""
from __future__ import annotations

import datetime as dt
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
from aria import firma as F  # noqa: E402

NODE = shutil.which("node")
VERE = Path("/home/claude/lavoro/serie_vere")
ESEMPIO = QUI.parents[1] / "fase5-sito" / "sito" / "esempi" / "curva_firma_esempio_sintetico.csv"
ORA = F.ORA


def meteo(inizio: int, n: int, seme: int = 1) -> dict:
    r = np.random.default_rng(seme)
    g = (inizio / ORA + np.arange(n)) / 24
    an = np.zeros(n // 24 + 2)
    for i in range(1, len(an)):
        an[i] = 0.75 * an[i - 1] + r.normal(0, 1.8)
    t = 14 - 10.5 * np.cos(2 * np.pi * (g - 20) / 365.25) - 4 * np.cos(2 * np.pi * (g % 1 - 0.08)) + np.interp(np.arange(n) / 24, np.arange(len(an)), an)
    return {"inizio": inizio, "t": np.round(t, 1).tolist()}


def righe(inizio: int, v, passo: int = 60) -> list[dict]:
    """serie UTC → righe in ora civile, come le scrive un distributore (le due ore 02 di ottobre una dopo l'altra)."""
    out = []
    for i, x in enumerate(v):
        ms = inizio + i * passo * 60000
        w = ms + F.scarto(ms) * ORA
        d = F._data(w // F.GIORNO)
        out.append({"a": d.year, "mese": d.month, "g": d.day, "min": w % F.GIORNO // 60000, "kwh": None if x is None or x != x else round(float(x), 6)})
    return out


def carico(m: dict, *, base=12.0, festivi=None, sh=0.9, th=15.0, sc=1.3, tc=22.0, rumore=0.0, orario=True, seme=5):
    """Consumo di un'ora: la T che conta è la media del giorno civile, così la firma a giorni e settimane ha parametri noti."""
    r = np.random.default_rng(seme)
    t, h0 = np.array(m["t"]), m["inizio"]
    G = np.array([F.giorno_locale(h0 + i * ORA) for i in range(len(t))])
    H = np.array([F.ora_locale(h0 + i * ORA) for i in range(len(t))])
    _, inv = np.unique(G, return_inverse=True)
    med = np.bincount(inv, t) / np.bincount(inv)
    fest = np.array([F.festivo(int(d)) for d in G])
    y = np.where(fest & (festivi is not None), festivi if festivi is not None else base, base) + sh * np.maximum(0, th - med[inv]) + sc * np.maximum(0, med[inv] - tc)
    if orario:
        y = y + np.where(~fest & (H >= 8) & (H < 18), 7.0, 0.0) - np.where(~fest, 7.0 * 10 / 24, 0.0)
    return y * (1 + r.normal(0, rumore, inv.max() + 1)[inv]) + r.normal(0, rumore, len(t))


DA, A = F.da_civile(2023, 1, 1, 0), F.da_civile(2025, 1, 1, 0)
N = (A - DA) // ORA
M = meteo(DA, N)


def serie(v, m=M, passo=60):
    s = F.serie_oraria(righe(m["inizio"], v, passo), passo)
    return s, F.allinea_meteo(s, m)


def voce(c, k):
    return next(x for x in c if x["id"] == k)


# -------------------------------------------------------------------------------------------------- calendario e ore
def test_calendario():
    from datetime import date
    for a, p in {2023: (4, 10), 2024: (4, 1), 2025: (4, 21), 2026: (4, 6), 2030: (4, 22)}.items():       # Pasquetta
        assert F.festivo((date(a, *p) - F.EPOCA).days)
    g = lambda *x: (date(*x) - F.EPOCA).days                                                              # noqa: E731
    assert not F.festivo(g(2025, 10, 4)) and F.sabato(g(2025, 10, 4)) and F.festivo(g(2027, 10, 4))
    assert F.festivo(g(2025, 6, 2)) and not F.festivo(g(2025, 6, 3)) and F.festivo(g(2025, 6, 8))


def test_ora_legale_contro_zoneinfo():
    zi = pytest.importorskip("zoneinfo")
    try:
        roma = zi.ZoneInfo("Europe/Rome")
    except zi.ZoneInfoNotFoundError:
        pytest.skip("tzdata assente")
    for giorno in (dt.datetime(2024, 3, 31), dt.datetime(2024, 10, 27), dt.datetime(2025, 7, 1), dt.datetime(2026, 1, 15)):
        for q in range(-4, 100):
            u = giorno.replace(tzinfo=dt.timezone.utc) + dt.timedelta(minutes=15 * q)
            assert F.scarto(int(u.timestamp() * 1000)) * 3600 == u.astimezone(roma).utcoffset().total_seconds()
    assert F.da_civile(2024, 3, 31, 150) is None                                                          # 02:30 non esiste
    assert F.da_civile(2024, 10, 27, 150, True) - F.da_civile(2024, 10, 27, 150) == ORA


@pytest.mark.parametrize("passo", [60, 15])
def test_andata_e_ritorno_in_ora_civile(passo):
    n = N * 60 // passo
    v = np.arange(1, n + 1) * 1.0
    s, _ = serie(v, passo=passo)
    assert s["n"] == N and s["inizio"] == DA and s["doppi"] == s["parziali"] == s["inesistenti"] == 0
    assert np.allclose(s["v"], v.reshape(N, -1).sum(1))


def test_ora_doppia_scritta_una_volta_sola():
    r = righe(DA, np.full(N, 3.0))
    una = [x for i, x in enumerate(r) if not (i and x["mese"] == 10 and x["min"] == 120 and r[i - 1]["min"] == 120)]
    assert len(una) == len(r) - 2
    s = F.serie_oraria(una, 60)
    assert np.isnan(s["v"]).sum() == 2                              # 3 kWh, non 6: la seconda ora manca davvero
    for x in una:
        if (x["mese"], x["min"]) == (10, 120) and x["g"] == F._data(F._cambi(x["a"])[1] // F.GIORNO).day:
            x["kwh"] = 6.0
    s = F.serie_oraria(una, 60)
    assert np.allclose(s["v"], 3) and s["sdoppiate"] == 2 and voce(F.coerenza(s, None), "doppioni")["esito"] == "ok"


# -------------------------------------------------------------------------------------------------- parametri noti
VERI = {"entrambi": dict(), "risc": dict(sc=0), "raffr": dict(sh=0), "costante": dict(sh=0, sc=0)}


@pytest.mark.parametrize("modello", VERI)
def test_ritrova_i_parametri_senza_rumore(modello):
    v = carico(M, orario=False, **VERI[modello])
    s, t = serie(v)
    f = F.adatta(F.periodi(s, t, periodo="giorno")["punti"])
    assert f["modello"] == modello
    assert f["base"] == pytest.approx(12, abs=0.01)
    if f["sh"] is not None:
        assert (f["sh"], f["th"]) == (pytest.approx(0.9, abs=0.002), pytest.approx(15, abs=0.011))
    if f["sc"] is not None:
        assert (f["sc"], f["tc"]) == (pytest.approx(1.3, abs=0.003), pytest.approx(22, abs=0.011))
    if modello != "costante":
        assert f["r2"] > 0.9999


@pytest.mark.parametrize("periodo", ["giorno", "settimana"])
def test_ritrova_i_parametri_con_rumore_dentro_gli_intervalli(periodo):
    s, t = serie(carico(M, rumore=0.05, festivi=7.0))
    P = F.periodi(s, t, periodo=periodo, giorni="separati")["punti"]
    for g, base in ((0, 12), (1, 7)):
        f = F.adatta([p for p in P if p["g"] == g])
        assert f["modello"] == "entrambi"
        tol = 1.5 if periodo == "giorno" else 3                      # la media della settimana smussa lo spigolo: un po' di distorsione
        for k, vero in (("base", base), ("sh", 0.9), ("th", 15), ("sc", 1.3), ("tc", 22)):
            assert abs(f[k] - vero) < tol * f["ic"][k], (g, k, f[k], f["ic"][k])


def test_potenza_e_consumo_sono_la_stessa_firma():
    """Mesi di 28 e 31 giorni con carico costante: la potenza media non dipende dalla lunghezza del periodo."""
    s, t = serie(np.full(N, 10.0))
    P = F.periodi(s, t, periodo="mese")["punti"]
    assert len(P) == 24 and all(p["y"] == pytest.approx(10) for p in P) and {p["attese"] for p in P} >= {672, 696, 743, 745, 720, 744}


def test_minimi_quadrati_contro_scipy():
    opt = pytest.importorskip("scipy.optimize")
    s, t = serie(carico(M, rumore=0.08))
    P = F.periodi(s, t, periodo="settimana")["punti"]
    T, y = np.array([p["t"] for p in P]), np.array([p["y"] for p in P])
    f = F.adatta(P, modello="entrambi")
    g = lambda x, b, h, th, c, tc: b + h * np.maximum(0, th - x) + c * np.maximum(0, x - tc)                # noqa: E731
    q, cov = opt.curve_fit(g, T, y, p0=[f["base"], f["sh"], f["th"] + .3, f["sc"], f["tc"] - .3])
    assert f["sse"] <= ((y - g(T, *q)) ** 2).sum() * (1 + 1e-5)
    assert [f[k] for k in ("base", "sh", "th", "sc", "tc")] == pytest.approx(q.tolist(), rel=5e-3)
    se = np.sqrt(np.diag(cov))                                         # senza la correlazione dei residui
    mie = np.array([f["ic"][k] for k in ("base", "sh", "th", "sc", "tc")]) / f["t95"] / math.sqrt(f["allarga"])
    assert mie == pytest.approx(se, rel=0.05)


def test_t_di_student():
    st = pytest.importorskip("scipy.stats")
    for gl in (1, 2, 3.5, 7, 19, 100, 5000):
        assert F.t95(gl) == pytest.approx(st.t.ppf(0.975, gl), abs=1e-7)


@pytest.mark.parametrize("rho", [0.0, 0.6])
def test_intervalli_coprono_circa_il_95_per_cento(rho):
    r = np.random.default_rng(3)
    T = 14 + 10 * np.sin(np.arange(104) / 104 * 4 * np.pi)
    dentro = tot = 0
    for _ in range(150):
        e = r.normal(0, 1, 104)
        for i in range(1, 104):
            e[i] = rho * e[i - 1] + math.sqrt(1 - rho * rho) * e[i]
        P = [{"k": i, "g": 0, "t": float(T[i]), "y": float(20 + 1.1 * max(0, 16 - T[i]) + e[i]), "ore": 168, "attese": 168} for i in range(104)]
        f = F.adatta(P, modello="risc")
        for k, vero in (("base", 20), ("sh", 1.1), ("th", 16)):
            dentro += abs(f[k] - vero) <= f["ic"][k]
            tot += 1
    assert 0.86 < dentro / tot < 0.99, dentro / tot


def test_modello_scelto_dall_utente_e_soglie_fissate():
    s, t = serie(carico(M, rumore=0.05))
    P = F.periodi(s, t, periodo="settimana")["punti"]
    f = F.adatta(P, modello="risc")
    assert f["modello"] == "risc" and f["scelta"] == "utente" and f["sc"] is None
    g = F.adatta(P, modello="entrambi", th=18, tc=20)
    assert (g["th"], g["tc"], g["k"]) == (18, 20, 3) and "th" not in g["ic"] and g["sse"] > F.adatta(P, modello="entrambi")["sse"]


def test_punti_lontani_segnati_e_non_tolti():
    v = carico(M, rumore=0.04)
    i0 = 24 * 100
    v[i0:i0 + 24] *= 2.5
    s, t = serie(v)
    P = F.periodi(s, t, periodo="giorno")["punti"]
    f = F.adatta(P)
    L = F.lontani(P, f)
    assert F.giorno_locale(DA + i0 * ORA) in {P[i]["k"] for i in L} and len(L) < 0.03 * len(P) and f["n"] == len(P)


def test_copertura_del_periodo():
    v = carico(M)
    v[24 * 30:24 * 31] = np.nan
    s, t = serie(v)
    P = F.periodi(s, t, periodo="settimana")
    assert P["scartati"] >= 1
    assert len(F.periodi(s, t, periodo="settimana", copertura=0.5)["punti"]) > len(P["punti"])


# -------------------------------------------------------------------------------------------------- errori nei dati
def test_dati_buoni_senza_segnalazioni():
    s, t = serie(carico(M, rumore=0.03))
    b = [{"mese": f"{p['k'] // 12}-{p['k'] % 12 + 1:02d}", "consumo": p["e"]} for p in F.periodi(s, None, periodo="mese")["punti"]]
    c = F.coerenza(s, t, bollette=b)
    assert {x["id"]: x["esito"] for x in c if x["esito"] != "ok"} == {}
    assert voce(c, "bollette")["dati"]["rapporto"] == pytest.approx(1, abs=1e-6)


def test_ore_mancanti_e_righe_tolte():
    v = carico(M)
    v[1000:1005] = np.nan
    r = righe(DA, v)
    del r[3000:3030]
    s = F.serie_oraria(r, 60)
    d = voce(F.coerenza(s, None), "mancanti")
    assert d["esito"] == "attenzione" and (d["dati"]["ore"], d["dati"]["tratti"], d["dati"]["massimo"]) == (35, 2, 30) and d["dati"]["elenco"][0] == [3000, 3029]


def test_quarto_mancante_non_e_un_ora_bassa():
    v = np.full(4 * N, 1.0)
    v[401] = np.nan
    s, _ = serie(v, passo=15)
    assert s["parziali"] == 1 and math.isnan(s["v"][100]) and s["v"][99] == 4


def test_doppioni():
    r = righe(DA, carico(M))
    r.insert(501, dict(r[500]))
    r.insert(900, {**r[899], "kwh": 99.0})
    s = F.serie_oraria(r, 60)
    d = voce(F.coerenza(s, None), "doppioni")
    assert (d["esito"], d["dati"]["doppi"], d["dati"]["diversi"], d["ore"]) == ("attenzione", 2, 1, [898]) and s["v"][898] == 99


def test_zeri_lunghi_segnalati_e_tenuti():
    v = carico(M)
    v[2000:2100] = 0
    v[4000:4010] = 0                                                  # corto: niente
    s, t = serie(v)
    d = voce(F.coerenza(s, t), "zeri")
    assert (d["dati"]["tratti"], d["dati"]["ore"]) == (1, 100) and s["v"][2050] == 0
    n0 = len(F.periodi(s, t, periodo="giorno")["punti"])
    e = np.zeros(N, bool)
    e[d["ore"]] = True
    assert len(F.periodi(s, t, periodo="giorno", escluse=e)["punti"]) < n0


def test_valori_negativi_fermi_e_picchi():
    v = carico(M, rumore=0.03)
    v[700] = -5
    v[5000:5060] = 13.37
    v[9000] = 900
    s, t = serie(v)
    c = F.coerenza(s, t)
    assert voce(c, "negativi")["ore"] == [700] and voce(c, "anomali")["ore"] == [9000]
    assert voce(c, "fermi")["ore"] == list(range(5000, 5060))


@pytest.mark.parametrize("fattore", [4, 0.25, 1000, 0.001])
def test_salto_di_unita(fattore):
    v = carico(M, rumore=0.03)
    i0 = 24 * 500
    v[i0:] *= fattore
    s, t = serie(v)
    d = voce(F.coerenza(s, t), "unita")
    assert [x["fattore"] for x in d["dati"]["salti"]] == [fattore]
    assert abs(d["dati"]["salti"][0]["i"] - i0) <= 48 and len(d["ore"]) == pytest.approx(N - i0, abs=48)       # si esclude il tratto più corto


def test_inizio_del_riscaldamento_non_e_un_salto_di_unita():
    """Gas che parte di colpo a ottobre: le notti e il fondo non crescono dello stesso rapporto."""
    H = np.array([F.ora_locale(DA + i * ORA) for i in range(N)])
    mese = np.array([F._data(F.giorno_locale(DA + i * ORA)).month for i in range(N)])
    v = 5 + np.where((mese >= 10) | (mese <= 4), np.where((H >= 6) & (H < 21), 22.0, 1.0), 0) + np.random.default_rng(1).normal(0, 0.2, N)
    s, t = serie(v)
    assert voce(F.coerenza(s, t), "unita")["esito"] == "ok"


def _due_forme():
    """Ospedale a Natale: si spengono i carichi del giorno e quelli della notte in proporzioni diverse; i quantili scendono tutti a un quarto."""
    H = np.array([F.ora_locale(DA + i * ORA) for i in range(N)])
    v = np.where(H < 8, 20.0, np.where(H < 16, 80.0, 40.0)) * (1 + np.random.default_rng(3).normal(0, 0.02, N))
    dopo = np.where(H < 8, 20.0, np.where(H < 16, 10.0, 5.0)) * (1 + np.random.default_rng(4).normal(0, 0.02, N))       # stessi valori ÷ 4, in ore diverse
    i0 = 24 * 500
    return np.where(np.arange(N) >= i0, dopo, v)


def test_quantili_a_un_quarto_con_ore_diverse_non_sono_un_salto_di_unita():
    s, t = serie(_due_forme())
    assert voce(F.coerenza(s, t), "unita")["esito"] == "ok"


def _solare(v):
    """file scritto in ora solare tutto l'anno ma letto come ora civile"""
    out = []
    for i, x in enumerate(v):
        w = DA + (i + 1) * ORA
        d = F._data(w // F.GIORNO)
        out.append({"a": d.year, "mese": d.month, "g": d.day, "min": w % F.GIORNO // 60000, "kwh": float(x)})
    return out


def test_sfasamento_di_un_ora():
    v = carico(M, rumore=0.03)
    s = F.serie_oraria(_solare(v), 60)
    d = voce(F.coerenza(s, None), "ora")
    assert (d["esito"], d["dati"]["ore"]) == ("attenzione", -1) and s["inesistenti"] == 2
    s, _ = serie(v)
    assert voce(F.coerenza(s, None), "ora")["esito"] == "ok"


def test_totale_diverso_dalle_bollette():
    s, t = serie(carico(M))
    P = F.periodi(s, None, periodo="mese")["punti"]
    b = lambda q: [{"mese": f"{p['k'] // 12}-{p['k'] % 12 + 1:02d}", "consumo": p["e"] / q} for p in P]                    # noqa: E731
    for q, f in ((4, 4), (1000, 1000), (1.2, None)):
        d = voce(F.coerenza(s, t, bollette=b(q)), "bollette")
        assert d["esito"] == "attenzione" and d["dati"]["rapporto"] == pytest.approx(q) and d["dati"]["fattore"] == f
    assert voce(F.coerenza(s, t, bollette=b(1), stessa_unita=False), "bollette")["esito"] == "non_verificabile"


def test_meteo_non_coperto():
    m = {"inizio": DA + 100 * ORA, "t": M["t"][100:5000]}
    s = F.serie_oraria(righe(DA, carico(M)), 60)
    t = F.allinea_meteo(s, m)
    assert voce(F.coerenza(s, t), "meteo")["dati"]["ore"] == N - 4900 and t[100] == M["t"][100]


# -------------------------------------------------------------------------------------------------- normalizzazione e durata
@pytest.mark.parametrize("periodo,modello_medio", [("giorno", 0.0), ("settimana", 1.5)])
def test_consumo_normalizzato_ritrova_il_risparmio(periodo, modello_medio):
    """−15 % dal secondo anno. A giorni torna entro l'intervallo; a settimane la media smussa gli spigoli della firma e resta un
    errore di modello (qui circa 1 punto) che l'intervallo, fatto di dispersione e parametri, non comprende: limite dichiarato."""
    v = carico(M, rumore=0.05)
    div = F.da_civile(2024, 1, 1, 0)
    i = (div - DA) // ORA
    v[i:] *= 0.85
    s, t = serie(v)
    R, E = (F.periodi(s, t, periodo=periodo, **k)["punti"] for k in (dict(a=div), dict(da=div)))
    f = F.adatta(R)
    c = F.confronta([(f, E)])
    assert c["percento"] == pytest.approx(-15, abs=c["incertezza_percento"] + modello_medio) and c["incertezza_percento"] < 4 and c["significativa"]
    cc = F.confronta([(f, R)])
    assert cc["percento"] == pytest.approx(0, abs=0.01) and not cc["significativa"]
    nr, ne = F.consumo_normale([(f, R + E)]), F.consumo_normale([(F.adatta(E), R + E)])
    assert ne["valore"] / nr["valore"] == pytest.approx(0.85, abs=0.03)


def test_durata_a_mano():
    d = F.durata([1, 5, float("nan"), 3, 3], 2)
    assert (d["n"], d["sopra"], d["percento"], d["energia_sopra"], d["oltre"], d["massimo"], d["mediana"]) == (4, 3, 75, 11, 5, 5, 3)


def test_firma_a_mano():
    """y = 10 + 2·max(0, 10 − T) su otto punti esatti."""
    P = [{"k": i, "g": 0, "t": float(T), "y": 10 + 2 * max(0, 10 - T), "ore": 1, "attese": 1} for i, T in enumerate((0, 4, 6, 8, 12, 14, 18, 20))]
    f = F.adatta(P)
    assert (f["modello"], f["base"], f["sh"], f["th"]) == ("risc", pytest.approx(10), pytest.approx(2), pytest.approx(10))
    assert F.valore(f, 5) == pytest.approx(20)


# -------------------------------------------------------------------------------------------------- parità con il sito
def _uguali(a, b, dove=""):
    if isinstance(a, dict):
        for k in a:
            if k in ("residui",):
                continue
            assert k in b, f"{dove}.{k}"
            _uguali(a[k], b[k], f"{dove}.{k}")
    elif isinstance(a, (list, tuple, np.ndarray)):
        assert len(a) == len(b), (dove, len(a), len(b))
        for i, (x, y) in enumerate(zip(a, b)):
            _uguali(x, y, f"{dove}[{i}]")
    elif isinstance(a, (bool, str)) or a is None:
        assert a == b, (dove, a, b)
    elif a != a:
        assert b is None, (dove, a, b)
    else:
        assert b is not None and abs(a - b) <= 1e-6 * max(1.0, abs(a)), (dove, a, b)


def _node(dati, tmp_path):
    f = tmp_path / "casi.json"
    f.write_text(json.dumps(dati, default=lambda x: x.item()), encoding="utf-8")
    r = subprocess.run([NODE, str(QUI / "firma_node.js"), str(f)], capture_output=True, text=True, encoding="utf-8", timeout=300)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def _python(c, j):
    """gli stessi passi di firma_node.js"""
    s = F.serie_oraria(c.get("righe") or j["righe"], j["passo"])
    t = F.allinea_meteo(s, c["meteo"]) if c.get("meteo") else None
    o = {"serie": s, "coerenza": F.coerenza(s, t, **({"bollette": c["coerenza"]["bollette"]} if c.get("coerenza") else {})), "firme": []}
    esc = None
    if c.get("escludi"):
        esc = np.zeros(s["n"], bool)
        for x in o["coerenza"]:
            if x["id"] in c["escludi"]:
                esc[x["ore"]] = True
    for q in c.get("firme", []):
        k = {("sabato_come" if a == "sabato" else a): b for a, b in q["periodi"].items()}
        P = F.periodi(s, t, escluse=esc, **k)
        x = {"scartati": P["scartati"], "punti": P["punti"], "gruppi": []}
        per = lambda X, g: [p for p in X["punti"] if p["g"] == g]                               # noqa: E731
        for g in (0, 1):
            if per(P, g):
                f = F.adatta(per(P, g), **q.get("modello", {}))
                x["gruppi"].append({"g": g, "f": f, "lontani": F.lontani(per(P, g), f) if f else []})
        if q.get("divisione"):
            R, E = F.periodi(s, t, escluse=esc, a=q["divisione"], **k), F.periodi(s, t, escluse=esc, da=q["divisione"], **k)
            cp = [(f, per(E, g)) for g in (0, 1) if (f := F.adatta(per(R, g), **q.get("modello", {})))]
            x["confronto"], x["normale"] = F.confronta(cp), F.consumo_normale(cp)
        o["firme"].append(x)
    if c.get("bollette"):
        B = F.punti_bollette(c["bollette"], c["meteo"])
        o["bollette"] = {**B, "f": F.adatta(B["punti"])}
    if "soglia" in c:
        o["durata"] = F.durata(s["v"], c["soglia"])
    return o


@pytest.mark.skipif(not NODE, reason="Node non disponibile")
def test_parita_con_il_sito(tmp_path):
    v = carico(M, rumore=0.06, festivi=6.0)
    guasto = v.copy()
    guasto[2000:2080] = 0
    guasto[3000:3010] = np.nan
    guasto[700] = -3
    guasto[5000:5060] = 11.5
    guasto[9000] = 700
    guasto[24 * 600:] *= 4
    div = F.da_civile(2024, 1, 1, 0)
    boll = [{"mese": f"{a}-{m:02d}", "consumo": 9000 - 700 * abs(m - 7) * (-1) ** (m == 7) + 10 * m} for a in (2023, 2024) for m in range(1, 13)]
    tutte = [{"periodi": {"periodo": p, "giorni": g, "sabato": sab}, "divisione": div} for p, g, sab in (
        ("giorno", "insieme", "feriale"), ("giorno", "separati", "festivo"), ("settimana", "insieme", "feriale"), ("settimana", "separati", "feriale"), ("mese", "insieme", "feriale"),
        ("mese", "feriali", "festivo"))]
    dop = righe(DA, v)
    dop.insert(4000, {**dop[3999], "kwh": 77.0})
    casi = [
        {"righe": righe(DA, v), "passo": 60, "meteo": M, "firme": [*tutte, {"periodi": {"periodo": "ora"}}, *({"periodi": {"periodo": "settimana"}, "modello": {"modello": m}} for m in F.MODELLI),
                                                                    {"periodi": {"periodo": "settimana"}, "modello": {"modello": "entrambi", "th": 17, "tc": 21.5}}],
         "bollette": boll, "coerenza": {"bollette": boll}, "soglia": 20},
        {"righe": righe(DA, guasto), "passo": 60, "meteo": M, "firme": tutte[2:4], "escludi": ["zeri", "negativi", "fermi", "anomali", "unita"], "soglia": 15},
        {"righe": _solare(v), "passo": 60, "meteo": M, "firme": tutte[:1]},
        {"righe": dop, "passo": 60, "meteo": {"inizio": DA + 50 * ORA, "t": M["t"][50:9000]}, "firme": tutte[2:3], "escludi": ["doppioni"]},
        {"righe": righe(DA, np.repeat(v / 4, 4), 15), "passo": 15, "meteo": M, "firme": tutte[4:5]},
        {"csv": ESEMPIO.read_text(encoding="utf-8"), "meteo": M, "firme": tutte[2:3], "escludi": ["zeri", "anomali"], "soglia": 25},
    ]
    gl, cal = [1, 2.5, 9, 47, 900], list(range(18000, 24000))
    J = _node({"casi": casi, "gl": gl, "calendario": cal}, tmp_path)
    assert J["calendario"] == [F.festivo(d) for d in cal]
    assert J["t95"] == pytest.approx([F.t95(g) for g in gl], rel=1e-9)
    for i, (c, j) in enumerate(zip(casi, J["casi"])):
        _uguali(_python(c, j), j, f"caso{i}")


@pytest.mark.skipif(not NODE, reason="Node non disponibile")
def test_file_di_esempio_dichiarato_sintetico_e_uguale_al_generatore():
    r = subprocess.run([NODE, "-e", f"process.stdout.write(require({json.dumps(str(ESEMPIO.parents[1] / 'firma_energetica.js'))}).curvaEsempio())"], capture_output=True, text=True, encoding="utf-8")
    assert r.stdout == ESEMPIO.read_text(encoding="utf-8")
    assert "SINTETICI" in r.stdout.splitlines()[0] and len(r.stdout) < 100_000


@pytest.mark.skipif(not VERE.is_dir(), reason="serie vere non presenti")
@pytest.mark.parametrize("istat", ["099014", "015146", "082053", "014037"])
def test_con_il_meteo_vero(istat):
    d = json.loads((VERE / f"{istat}-10.json").read_text())
    i0 = int(dt.datetime.fromisoformat(d["inizio"].replace("Z", "+00:00")).timestamp() * 1000)
    t = [None if x is None else x / 10 for x in d["t"]]
    da = F.da_civile(2023, 1, 1, 0)
    j = (da - i0) // ORA
    m = {"inizio": da, "t": [20.0 if x is None else x for x in t[j:j + N]]}
    s, tt = serie(carico(m, rumore=0.04), m)
    f = F.adatta(F.periodi(s, tt, periodo="giorno")["punti"])
    assert f["sh"] == pytest.approx(0.9, abs=max(0.05, 1.5 * f["ic"]["sh"])) and f["r2"] > 0.8
    assert f["modello"] == ("risc" if istat == "014037" else "entrambi")         # Livigno: il raffrescamento non parte mai
