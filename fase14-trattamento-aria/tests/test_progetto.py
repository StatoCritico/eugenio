"""Progetto UTA (progetto_uta.js e aria/progetto.py): caso svolto a mano, bilanci di energia e di massa su casi casuali,
scelte della sequenza nei climi secchi e freddi, recuperi per il post-riscaldamento, parità node ↔ Python."""
from __future__ import annotations

import json
import math
import random
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

QUI = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QUI))
from aria import progetto as G  # noqa: E402
from aria import psicro as P  # noqa: E402

MARE = {"quota": 0}


def test_campi_aggiornati():
    assert subprocess.run([sys.executable, str(QUI / "progetto_campi.py"), "--controlla"]).returncode == 0


def test_a_mano_10_kw_circa_3000_m3h():
    """10 kW con ΔT 10 K: x ambiente 26 °C/50 % = 10,5 g/kg → cp = 1,006 + 1,86·0,0105 = 1,0255 kJ/(kg K);
    m = 10/(1,0255·10) = 0,975 kg/s; v a 20 °C = 0,287042·293,15/101,325 = 0,8305 m³/kg → 0,975·3600·0,8305 = 2.915 m³/h."""
    r = G.calcola(MARE)
    assert r["portata"]["V"] == pytest.approx(2915, abs=3) and r["portata"]["comanda"] == "carico_estate"
    assert r["portata"]["ricambi"] == pytest.approx(2915 / 600, abs=0.01)
    e = r["estate"]
    assert e["immissione"]["t"] == pytest.approx(16.0, abs=1e-6)
    # latente 2 kW: Δx = 2/(0,975·2501) = 0,82 g/kg → x di immissione 10,5 − 0,82 = 9,7 g/kg
    assert e["immissione"]["xg"] == pytest.approx(10.51 - 0.82, abs=0.02)


def test_rinnovo_a_mano():
    r = G.calcola({**MARE, "oa_modo": "calcolo"})["portata"]
    # 20 persone × 40 = 800; 1 ricambio × 600 m³ = 600; CO₂: 20 × 20 l/h / (1000 − 420 ppm) = 0,4/0,00058 = 690 m³/h
    assert [round(v) for _, v in r["criteri"]] == [800, 600, 690]
    assert r["VOA"] == 800 and r["comanda"] == "carico_estate"
    r = G.calcola({**MARE, "oa_modo": "calcolo", "persone": 100})["portata"]
    assert r["V"] == r["VOA"] == 4000 and r["comanda"] == "rinnovo_persone"
    assert G.calcola({**MARE, "modo": "primaria", "oa_persona": 0, "oa_ricambi": 0, "co2_max": 0})["errore"] == "rinnovo_nullo"
    assert G.calcola({**MARE, "est_qs": 0, "inv_qs": 0})["errore"] == "carichi_nulli"


def test_batteria_a_mano_aria_primaria():
    """Senza recuperatore e con BF 0: l'aria esce satura alla x di immissione, poi si riscalda fino a neutra."""
    r = G.calcola({**MARE, "modo": "primaria", "rec_eps_s": 0, "bf": 0, "dt_ventilatore": 0, "prim_latente": 0})
    e, m = r["estate"], r["portata"]["m"]
    assert m == pytest.approx(800 / 3600 / 0.83046, rel=1e-4)
    # x = 10,5 g/kg → rugiada 14,8 °C; h esterna 32/50 = 70,5 kJ/kg, h satura a 14,8 = 41,45 kJ/kg
    assert dict((k, s["t"]) for k, s, _ in e["punti"])["C"] == pytest.approx(14.8, abs=0.05)
    assert e["frigo"] == pytest.approx(m * (70.5 - 41.45), rel=0.005)
    assert e["post"] == pytest.approx(m * 1.0255 * (26 - 14.8), rel=0.005)
    assert e["terminali"]["sensibile"] == pytest.approx(10) and e["terminali"]["latente"] == pytest.approx(2)


def test_climi_secchi_e_freddi():
    secco = G.calcola({**MARE, "est_t": 33, "est_ur": 20})["estate"]
    assert secco["modo"] == "sensibile" and secco["frigoLatente"] == pytest.approx(0, abs=1e-9) and secco["post"] == 0
    assert "freddo_sensibile" in secco["motivi"] and secco["urAmbiente"] < 50 and secco["immissione"]["t"] == pytest.approx(16)
    freddo = G.calcola({"quota": 1816, "est_t": 14, "est_ur": 50})["estate"]
    assert freddo["frigo"] == 0 and "freddo_non_serve" in freddo["motivi"] and freddo["possibile"]


def test_recuperi_per_il_post():
    base = {**MARE, "modo": "primaria"}
    n, d, c = (G.calcola({**base, "post_recupero": k})["estate"] for k in ("nessuno", "doppia", "condensazione"))
    assert d["frigo"] < n["frigo"] and d["post"] < n["post"]
    # energia: freddo − caldo comprato non cambia (il calore spostato entra ed esce dalla stessa aria)
    assert d["frigo"] - d["post"] == pytest.approx(n["frigo"] - n["post"], rel=1e-9)
    # il calore spostato è il più piccolo tra efficienza × salto e raffreddamento fino alla rugiada (senza condensare)
    pt = {k: (s, m) for k, s, m in d["punti"]}
    (ing, m), usc = pt["R"], pt["C"][0]
    fino_a_rugiada = m * P.cp_umido(ing["x"]) * (ing["t"] - ing["tdew"])
    assert d["postDoppia"] == pytest.approx(min(0.5 * m * P.cp_umido(usc["x"]) * (ing["t"] - usc["t"]), fino_a_rugiada), rel=1e-6)
    assert pt["P"][0]["ur"] <= 100 + 1e-6
    d = G.calcola({**base, "post_recupero": "doppia", "doppia_eps": 30})["estate"]
    pt = {k: (s, m) for k, s, m in d["punti"]}
    assert d["postDoppia"] == pytest.approx(0.3 * m * P.cp_umido(pt["C"][0]["x"]) * (pt["R"][0]["t"] - pt["C"][0]["t"]), rel=1e-6)
    assert c["frigo"] == n["frigo"] and c["postNetto"] == 0 and c["postCondensazione"] == pytest.approx(n["post"])


def test_confronto_sequenze():
    r = G.calcola({**MARE, "oa_percento": 30})
    a, b = r["confronto"]["A"], r["confronto"]["B"]
    assert a["post"] > 0 and b["post"] == 0 and b["frigo"] == pytest.approx(a["frigo"] - a["post"], rel=1e-9)
    assert a["immissione"]["t"] == pytest.approx(b["immissione"]["t"]) and a["immissione"]["x"] == pytest.approx(b["immissione"]["x"])
    assert "b_impossibile" in G.calcola({**MARE, "oa_percento": 5})["confronto"]["B"]["motivi"]


def casi(n=250, seme=5):
    r = random.Random(seme)
    out = [{}, {"modo": "primaria"}, {"oa_percento": 0}, {"est_t": 33, "est_ur": 20}, {"quota": 1816, "est_t": 14, "est_ur": 50, "inv_t": -18}, {"est_qs": 0, "inv_qs": 0}]
    for _ in range(n):
        out.append({"quota": r.choice([0, 262, 1816]), "est_t": r.uniform(12, 40), "est_ur": r.uniform(15, 90), "inv_t": r.uniform(-20, 19), "inv_ur": r.uniform(30, 100),
                    "est_qs": r.uniform(0, 30), "est_ql": r.uniform(0, 8), "inv_qs": r.uniform(0, 30), "inv_ql": r.uniform(0, 4), "persone": r.randint(0, 100),
                    "modo": r.choice(["tutt_aria", "primaria"]), "terminale": r.choice(["fancoil", "radiante"]), "prim_immissione": r.choice(["neutra", "fredda"]),
                    "prim_latente": r.uniform(0, 100), "oa_modo": r.choice(["percento", "calcolo"]), "oa_percento": r.choice([0, 10, 30, 60, 100]),
                    "est_dt": r.uniform(5, 15), "inv_dt": r.uniform(5, 25), "v_imposta": r.choice([None, None, r.uniform(300, 9000)]), "sequenza": r.choice("AB"),
                    "rec_eps_s": r.choice([0, 50, 73, 90]), "rec_eps_l": r.choice([0, 0, 60]), "bf": r.choice([0, 0.1, 0.25]),
                    "umidificazione": r.choice(["vapore", "adiabatica", "nessuna"]), "post_recupero": r.choice(["nessuno", "doppia", "condensazione"]),
                    "co2_max": r.choice([0, 400, 1000]), "cond_quota": r.choice([20, 100])})
    return out


GG = {"estate": {"t": [22 + 6 * math.sin((h - 9) * math.pi / 12) for h in range(24)], "x": [0.012 + 0.0001 * h for h in range(24)]},
      "inverno": {"t": [-2 + 4 * math.sin((h - 9) * math.pi / 12) for h in range(24)], "x": [0.0028] * 24}}


def test_bilanci_su_casi_casuali():
    buoni = 0
    for c in casi():
        r = G.calcola(c)
        if r["errore"]:
            continue
        m, m_oa = r["portata"]["m"], r["portata"]["mOA"]
        for s in (r["confronto"]["A"], r["confronto"]["B"], r["inverno"]):
            if not s["possibile"]:
                continue
            buoni += 1
            E, A, R, V = s["esterno"], s["ambiente"], s["R"], s["immissione"]
            est = s["stagione"] == "estate"
            netta = -(s["frigo"] - s["post"]) if est else s["caldo"] + s["vapore"]
            # energia: aria che entra nella macchina + batterie + vapore + ventilatore = aria immessa
            assert m_oa * R["h"] + (m - m_oa) * A["h"] + netta + s["ventilatore"] == pytest.approx(m * V["h"], abs=1e-6 * max(1, m * 50))
            assert sum(s["origine"].values()) == pytest.approx(-netta if est else netta, abs=1e-6 * max(1, m * 50))
            # acqua: vapore dell'aria in ingresso − condensa + acqua aggiunta = vapore immesso
            acqua = (-s["condensa"] if est else s["acqua"]) / 3600
            assert m_oa * R["x"] + (m - m_oa) * A["x"] + acqua == pytest.approx(m * V["x"], abs=1e-9 * max(1, m))
            # recuperatore: quello che prende l'aria esterna lo cede l'aria espulsa; nessuna aria sovrassatura all'espulsione
            assert s["espulsa"]["h"] - A["h"] == pytest.approx(E["h"] - R["h"], abs=1e-6) and s["espulsa"]["phi"] < 1 + 1e-6
            assert all(b["Qt"] > 0 for b in s["batterie"])
            assert all(q["phi"] < 1.02 for k, q, _ in s["punti"] if k in "CIDH")
            # la macchina arriva all'immissione richiesta, o c'è un motivo scritto
            if abs(V["t"] - s["tImm"]) > 0.101:
                assert {"freddo_non_serve", "inv_troppo_caldo", "x_impossibile"} & set(s["motivi"]), (c, s["motivi"])
            if est and s["modo"] in ("umidita", "temperatura", "sensibile"):
                assert V["x"] <= s["xImm"] + 1e-6
    assert buoni > 500


def uguale(a, b, dove=""):
    if isinstance(b, dict):
        for k in b:
            assert k in a, f"{dove}.{k} manca in JS"
            uguale(a[k], b[k], f"{dove}.{k}")
    elif isinstance(b, (list, tuple)):
        assert len(a) == len(b), dove
        for i, (x, y) in enumerate(zip(a, b)):
            uguale(x, y, f"{dove}[{i}]")
    elif isinstance(b, bool) or b is None or isinstance(b, str):
        assert a == b, (dove, a, b)
    else:
        assert a == pytest.approx(b, rel=1e-8, abs=1e-7), dove


@pytest.mark.skipif(not shutil.which("node"), reason="node manca")
def test_parita_js_python(tmp_path):
    elenco = [[c, GG if i % 25 == 0 else {}] for i, c in enumerate(casi())]
    f = tmp_path / "casi.json"
    f.write_text(json.dumps(elenco))
    js = json.loads(subprocess.run(["node", str(QUI / "tests" / "progetto_node.js"), str(f)], capture_output=True, text=True, check=True).stdout)
    for (c, g), out in zip(elenco, js):
        a, b = out["r"], G.calcola(c, giornate=g)
        assert a["errore"] == b["errore"]
        assert all(t and "undefined" not in t and "NaN" not in t for t in out["testi"]), out["testi"]
        a["portata"]["criteri"] = [[q["nome"], q["V"]] for q in a["portata"]["criteri"]]
        if not b["errore"]:
            for s in (a["estate"], a["inverno"], a["confronto"]["A"], a["confronto"]["B"]):
                s["punti"] = [[q["id"], q["stato"], q["m"]] for q in s["punti"]]
                s["origine"] = {k: v[2] for k, v in s["origine"].items()}
            for k in ("estate", "inverno"):
                if a["giornate"][k]:
                    a["giornate"][k]["ore"] = [o["frigo" if k == "estate" else "caldo"] for o in a["giornate"][k]["ore"]]
        uguale(a, b)
