"""Condensa e muffa, verifica di Glaser: aria/condensa.py e aria/glaser.py contro casi svolti a mano e un'esercitazione
universitaria indipendente, e parità con condensa.js e glaser.js in node.

Fonte indipendente (solo i dati e i risultati numerici, nessun testo): prof. Paolo Zazzini, Università «G. d'Annunzio» di
Chieti-Pescara, «Esercitazione – Verifica dei fenomeni di condensa superficiale ed interstiziale»,
https://elearning.unich.it/mod/resource/view.php?id=26896 (consultata il 30/12/2026)."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

QUI = Path(__file__).resolve().parent
sys.path.insert(0, str(QUI.parent))
from aria import condensa as C  # noqa: E402
from aria import glaser as G  # noqa: E402
from aria import psicro as P  # noqa: E402

NODE = shutil.which("node")
BASE = {"inverno": {"t": 20, "ur": 50}, "estate": {"t": 26, "ur": 50}, "mesiEstate": [6, 7, 8, 9]}


def test_controlli_superficie():
    a, b = C.superficie(20, 50, 0, 0.7), C.superficie(20, 65, 0, 0.7)
    assert a["tMuffa"] == pytest.approx(12.6, abs=0.05) and a["fMuffa"] == pytest.approx(0.63, abs=0.005) and a["esito"] == "tranquillo"
    assert b["tMuffa"] == pytest.approx(16.7, abs=0.05) and b["fMuffa"] == pytest.approx(0.83, abs=0.005) and b["esito"] == "muffa"
    assert C.superficie(20, 65, 0, 0.6)["esito"] == "condensa"          # 12 °C sotto la rugiada di 13,2 °C
    # la superficie al limite sta proprio all'80 %, quella alla rugiada al 100 %
    assert C.superficie(20, 50, 0, a["fMuffa"])["urSup"] == pytest.approx(80, abs=1e-6)
    assert C.superficie(20, 50, 0, a["fCondensa"])["urSup"] == pytest.approx(100, abs=1e-6)


def test_f_rsi_andata_e_ritorno():
    # U 1,4: R = 0,7143 − 0,13 = 0,5843; con Rsi 0,25 fRsi = 0,5843/0,8343 = 0,7003
    assert C.f_rsi_da_u(1.4, 0.25) == pytest.approx(0.7003, abs=1e-4)
    assert C.u_da_f_rsi(C.f_rsi_da_u(1.4, 0.25), 0.25) == pytest.approx(1.4)
    assert C.f_rsi_da_misura(20, 14, 0) == pytest.approx(0.7) and C.f_rsi_da_misura(20, 19, 18) is None


def test_rimedi_bastano_davvero():
    r = C.rimedi(20, 65, 0, 0.7, 0.25)
    pw = r["partenza"]["pw"]
    ti, ur, U = (x["basta"] for x in r["passi"])
    assert C.superficie(ti, pw / P.psat(ti) * 100, 0, 0.7)["urSup"] == pytest.approx(80, abs=1e-6)
    assert C.superficie(20, ur, 0, 0.7)["urSup"] == pytest.approx(80, abs=1e-6)
    assert C.superficie(20, 65, 0, C.f_rsi_da_u(U, 0.25))["urSup"] == pytest.approx(80, abs=1e-6)
    assert C.rimedi(20, 85, 0, 0.7, 0.25)["passi"][2]["basta"] is None   # sopra l'80 % in stanza isolare non basta mai


def test_ricambio_a_mano():
    # 6 kg/giorno in 250 m³, 20 °C e 60 % (x ≈ 8,73 g/kg), fuori 4 g/kg: 0,25 kg/h / 0,00473 ≈ 52,9 kg/h ≈ 44,5 m³/h
    r = C.ricambio(6, 250, 20, 60, 0.004, 101325, 0.1, 1)
    assert r["portata"] == pytest.approx(44.5, abs=0.3) and r["n"] == pytest.approx(0.178, abs=0.002) and r["litri"] == 0 and r["esito"] == "ventilare"
    # aria più umida fuori: i litri sono la produzione più quello che entra; bilancio esatto
    u = C.ricambio(6, 250, 20, 60, 0.012, 101325, 0.1, 1)
    m = 0.1 * 250 / P.volume(20, u["xi"], 101325) * 24
    assert u["n"] is None and u["esito"] == "fuori-umido" and u["litri"] == pytest.approx(6 + m * (0.012 - u["xi"]))
    d = C.ricambio(20, 250, 20, 50, 0.006, 101325, 0.1, 0.3)
    assert d["esito"] == "deumidificare" and 0 < d["litri"] < 20
    assert C.vapore(3, 14, 0.05, 2, 0.5, 3, 0.3, 3, 2)["totale"] == pytest.approx(2.1 + 1 + 0.9 + 6 / 7)


# ------------------------------------------------------------------------------------------------ Glaser a mano
def _tre(sd1=1.0, sd2=1.0):
    """due strati: isolante all'interno (R 2), muro (R 0,83): interfaccia fredda; Rtot = 3 con 0,13 e 0,04"""
    return G.parete([{"d": 0.08, "lambda": 0.04, "sd": sd1}, {"d": 0.083, "lambda": 0.1, "sd": sd2}])


def test_glaser_un_piano_a_mano():
    # Ti 20, Te 0: interfaccia a 20 − 20·2,13/3 = 5,8 °C, psat = 922 Pa; pi 1400, pe 500, Sd 1 + 1
    # g = 2e-10·((1400 − 922)/1 − (922 − 500)/1) = 2e-10·56 kg/(m²s)
    p = _tre()
    assert p["Rtot"] == pytest.approx(3) and p["U"] == pytest.approx(1 / 3)
    n = next(i for i, q in enumerate(p["nodi"]) if q["interfaccia"] and i)
    T = G.temperature(p, 20, 0)
    assert T[n] == pytest.approx(5.8)
    ps = P.psat(5.8)
    M = [0.0] * len(p["nodi"])
    q = G.mese(p, {"ti": 20, "pi": 1400, "te": 0, "pe": 500}, M, 30 * 86400)
    atteso = 2e-10 * ((1400 - ps) - (ps - 500)) * 30 * 86400 * 1000
    assert q["condensata"] == pytest.approx(atteso) and M[n] * 1000 == pytest.approx(atteso) and sum(v > 0 for v in M) == 1
    # senza superare la saturazione: retta, niente condensa
    assert G.mese(p, {"ti": 20, "pi": 1200, "te": 0, "pe": 500}, [0.0] * len(M), 86400)["condensata"] == 0


def test_glaser_asciugatura_divide_il_mese():
    p = _tre()
    n = next(i for i, q in enumerate(p["nodi"]) if q["interfaccia"] and i)
    M = [0.0] * len(p["nodi"])
    M[n] = 0.05                                                     # 50 g/m², condizioni che asciugano
    c = {"ti": 20, "pi": 1000, "te": 15, "pe": 900}
    T = G.temperature(p, 20, 15)[n]
    g = 2e-10 * ((P.psat(T) - 1000) + (P.psat(T) - 900))
    mezzo = 0.05 / g / 2
    M2 = list(M)
    a = G.mese(p, c, M2, mezzo)
    assert M2[n] == pytest.approx(0.025) and a["evaporata"] == pytest.approx(25)
    b = G.mese(p, c, M, mezzo * 10)
    assert M[n] == 0 and b["evaporata"] == pytest.approx(50) and b["condensata"] == 0


def test_glaser_due_piani():
    """isolante–muro–isolante–rivestimento chiuso: la spezzata tocca due interfacce, e resta sotto la saturazione"""
    p = G.parete([{"d": 0.06, "lambda": 0.04, "sd": 0.1}, {"d": 0.01, "lambda": 0.2, "sd": 1.0}, {"d": 0.06, "lambda": 0.04, "sd": 0.1},
                  {"d": 0.01, "lambda": 1.0, "sd": 5.0}])
    T = G.temperature(p, 20, -5)
    ps = [P.psat(t) for t in T]
    s = [q["s"] for q in p["nodi"]]
    q = G.pressioni(s, ps, 1400, 320)
    piani = [i for i, g in enumerate(q["g"]) if g > 0]
    assert len(piani) == 2 and all(p["nodi"][i]["interfaccia"] for i in piani)
    assert all(a <= b + 1e-9 for a, b in zip(q["p"], ps))
    # conservazione: entra dall'interno = esce all'esterno + condensa
    entra = G.DELTA0 * (q["p"][0] - q["p"][1]) / (s[1] - s[0])
    esce = G.DELTA0 * (q["p"][-2] - q["p"][-1]) / (s[-1] - s[-2])
    assert entra == pytest.approx(esce + sum(q["g"]))


def test_glaser_anno_bilancio():
    p = _tre()
    mesi = [{"ti": 20, "pi": 1500, "te": 10 - 10 * np.cos(2 * np.pi * k / 12), "pe": 0.8 * P.psat(10 - 10 * np.cos(2 * np.pi * k / 12))} for k in range(12)]
    a = G.anno(p, mesi)
    assert a["condensata"] > 0 and a["condensata"] - a["evaporata"] == pytest.approx(a["residuo"], abs=1e-6)
    freddo = [{"ti": 20, "pi": 1500, "te": -5, "pe": 300}] * 12                                      # condensa sempre: non si asciuga
    b = G.anno(p, freddo)
    assert b["esito"] == "residua" and b["evaporata"] == 0 and b["residuo"] == pytest.approx(b["condensata"])


# ------------------------------------------------------------------------------------------------ superficie interna
FISSI = {"inverno": {"t": 20, "ur": 65}, "estate": {"t": 26, "ur": 50}, "mesiEstate": [6, 7, 8, 9]}


def _condizioni(te, interni=FISSI, ur_fuori=80):
    return G.condizioni([{"mese": k + 1, "t": t, "pw": ur_fuori / 100 * P.psat(t)} for k, t in enumerate(te)], interni)


TE = [0, 2, 7, 11, 16, 20, 23, 22, 18, 13, 7, 2]


def test_superficiale_a_mano():
    # parete con R = 0,7 dalla superficie interna all'esterno e Rsi 0,25: fRsi = 0,7/0,95 = 0,7368; a 0 °C fuori Tsup = 14,74 °C
    # psat(20) = 2.339 Pa, al 65 % 1.520 Pa; psat(14,74) = 1.677 Pa: 90,7 % → muffa. L'80 % sta a 16,7 °C → fRsi 0,833
    p = G.parete([{"d": 0.066, "lambda": 0.1, "sd": 1}])                       # 0,66 + 0,04 = 0,70
    f = G.f_rsi(p)
    assert f == pytest.approx(0.7368, abs=1e-4)
    c = _condizioni(TE)
    r = G.superficiale(c, f, FISSI, R=p["Rtot"] - p["rsi"])
    g = r["mesi"][0]
    assert g["tsup"] == pytest.approx(14.74, abs=0.01) and g["pi"] == pytest.approx(1520, abs=2) and g["urSup"] == pytest.approx(90.7, abs=0.3)
    assert g["fMuffa"] == pytest.approx(0.833, abs=0.003) and r["critico"] == 1 and r["meseFMin"] == 1 and r["esito"] == "muffa" and r["condensa"] == []
    # isolante: R = 0,833·0,25/0,167 = 1,25 m²K/W, ne mancano 0,55 → 1,9 cm con λ 0,035
    i = r["rimedi"]["isolante"]
    assert i["R"] == pytest.approx(0.55, abs=0.03) and i["cm"] == pytest.approx(i["R"] * 3.5)
    f2 = (0.7 + i["R"]) / (0.95 + i["R"])
    assert max(m["urSup"] for m in G.superficiale(c, f2, FISSI)["mesi"]) == pytest.approx(80, abs=1e-6)
    # umidità e temperatura che bastano da sole
    asciutto = {**FISSI, "inverno": {"t": 20, "ur": r["rimedi"]["ur"]}}
    assert max(m["urSup"] for m in G.superficiale(_condizioni(TE, asciutto), f, asciutto)["mesi"]) == pytest.approx(80, abs=1e-6)
    t = r["rimedi"]["ti"]["basta"]
    assert t > 20 and g["pi"] / P.psat(0 + f * t) * 100 == pytest.approx(80, abs=1e-6)
    assert r["rimedi"]["urEstate"] is None and r["rimedi"]["n"] is None


def test_superficiale_soglie_e_ponte():
    c = _condizioni(TE)
    assert G.superficiale(c, 0.9, FISSI)["esito"] == "tranquillo" and G.superficiale(c, 0.9, FISSI)["rimedi"] == dict.fromkeys(("ur", "urEstate", "ti", "tiEstate", "n", "isolante"))
    assert G.superficiale(c, 0.9, FISSI, soglia=60)["esito"] == "muffa"
    b = G.superficiale(c, 0.5, FISSI)                                           # angolo: 10 °C sotto la rugiada di 13,2 °C
    assert b["esito"] == "condensa" and 1 in b["condensa"] and b["rimedi"]["isolante"] is None
    assert G.superficiale(c, 0.5, FISSI, sogliaCondensa=130)["condensa"] == []
    # aria della stanza già oltre la soglia: nessuna parete basta
    umido = {**FISSI, "inverno": {"t": 20, "ur": 85}}
    u = G.superficiale(_condizioni(TE, umido), 0.7, umido, R=0.6)
    assert u["rimedi"]["isolante"] == {"R": None, "cm": None} and u["fMin"] > 1


def test_superficiale_ricambio():
    o = {**FISSI, "modo": "produzione", "G": 10, "V": 250, "n": 0.25}
    r = G.superficiale(_condizioni(TE, o), 0.7, o, R=0.6)
    assert r["esito"] != "tranquillo"
    n = r["rimedi"]["n"]["basta"]
    o2 = {**o, "n": n}
    assert n > 0.25 and max(m["urSup"] for m in G.superficiale(_condizioni(TE, o2), 0.7, o2)["mesi"]) == pytest.approx(80, abs=1e-6)
    t = r["rimedi"]["ti"]["basta"]
    o3 = {**o, "inverno": {"t": t, "ur": 50}, "estate": {"t": max(t, 26), "ur": 50}}
    assert max(m["urSup"] for m in G.superficiale(_condizioni(TE, o3), 0.7, o3)["mesi"] if not m["estate"]) == pytest.approx(80, abs=1e-5)


# ------------------------------------------------------------------------------------------------ esempio pubblicato
def test_esercitazione_chieti_pescara():
    """cls 10 cm – isolante 3 cm – cls 15 cm; 18 °C 70 %, −5 °C 80 %; hi 8, he 23"""
    d0 = G.DELTA0
    muro = [{"d": 0.10, "lambda": 0.7, "sd": d0 * 0.10 / 1.3e-12}, {"d": 0.03, "lambda": 0.04, "sd": d0 * 0.03 / 1.8e-12},
            {"d": 0.15, "lambda": 0.7, "sd": d0 * 0.15 / 1.3e-12}]
    p = G.parete(muro, rsi=1 / 8, rse=1 / 23)
    assert p["Rtot"] == pytest.approx(1.28, abs=0.005) and p["U"] == pytest.approx(0.78, abs=0.005)
    nodi = [i for i, q in enumerate(p["nodi"]) if q["interfaccia"]]
    T = [G.temperature(p, 18, -5)[i] for i in nodi]
    assert T == pytest.approx([15.7, 13.2, -0.32, -4.2], abs=0.06)
    pi, pe = 0.7 * P.psat(18), 337.0                                 # 337 Pa: valore usato nell'esercitazione (0,8 × 421)
    assert pi == pytest.approx(1445, abs=2)
    s = [q["s"] for q in p["nodi"]]
    retta = [pi - (pi - pe) * s[i] / s[-1] for i in nodi]
    assert retta[1:3] == pytest.approx([1037, 949], abs=2)          # pressioni prima della tangente
    assert d0 * (pi - pe) / s[-1] == pytest.approx(5.3e-9, abs=0.05e-9)
    ps = [P.psat(t) for t in G.temperature(p, 18, -5)]
    q = G.pressioni(s, ps, pi, pe)
    assert [i for i, g in enumerate(q["g"]) if g > 0] == [nodi[2]]    # condensa solo fra isolante e muro esterno
    # barriera sul lato caldo: al minimo pubblicato 1,9 mm (δ 6,75e-15), non a 1,7 mm

    def condensa(mm):
        b = G.parete([{"d": mm / 1000, "lambda": 1e3, "sd": d0 * mm / 1000 / 6.75e-15}, *muro], rsi=1 / 8, rse=1 / 23)
        return max(G.pressioni([n["s"] for n in b["nodi"]], [P.psat(t) for t in G.temperature(b, 18, -5)], pi, pe)["g"])
    assert condensa(1.7) > 0 and condensa(2.0) == 0


# ------------------------------------------------------------------------------------------------ parità con il sito
CASI = {"istat": "037006", "anni": 3, "fine": "2026-11-01T12:00:00Z", "freddo": -6,
        "superfici": [{"ti": 20, "ur": u, "te": te, "f": f} for u, te, f in ((50, 0, 0.7), (65, -3, 0.55), (85, 8, 0.9), (55, 5, 0.05))],
        "interni": [BASE, {**BASE, "modo": "produzione", "G": 9, "V": 220, "n": 0.35}, {**BASE, "inverno": {"t": 19, "ur": 68}, "soglia": 75, "inerzia": 1}],
        "ricambi": [{"G": 6, "V": 250, "ti": 20, "urMax": 55, "xe": x, "nBase": 0.2, "nMax": 0.5} for x in (0.003, 0.0065, 0.0075, 0.012)],
        "verifiche": [{"k": "muratura", "ponte": 0.45}, {"k": "cappotto", "ponte": 0.7, "soglia": 70, "sogliaCondensa": 95, "rsi": 0.5, "lambda": 0.04}, {"k": "tetto", "ponte": 0.05}],
        "vapore": {"persone": 4, "ore": 13, "kgOra": 0.05, "pasti": 2, "kgPasto": 0.6, "docce": 4, "kgDoccia": 0.3, "bucati": 4, "kgBucato": 2},
        "doppia": [{"d": 0.06, "lambda": 0.04, "sd": 0.1}, {"d": 0.01, "lambda": 0.2, "sd": 1.0}, {"d": 0.06, "lambda": 0.04, "sd": 0.1}, {"d": 0.01, "lambda": 1.0, "sd": 5.0}]}


@pytest.fixture(scope="module")
def js(tmp_path_factory):
    if not NODE:
        pytest.skip("node non installato")
    f = tmp_path_factory.mktemp("pareti") / "casi.json"
    f.write_text(json.dumps(CASI), encoding="utf-8")
    return json.loads(subprocess.run([NODE, str(QUI / "pareti_node.js"), str(f)], capture_output=True, text=True, encoding="utf-8", check=True).stdout)


def uguali(a, b, dove="", rel=1e-9):
    if isinstance(a, dict):
        assert set(a) == set(b), (dove, set(a) ^ set(b))
        for k in a:
            uguali(a[k], b[k], f"{dove}.{k}", rel)
    elif isinstance(a, (list, tuple)):
        assert len(a) == len(b), dove
        for i, (x, y) in enumerate(zip(a, b)):
            uguali(x, y, f"{dove}[{i}]", rel)
    elif isinstance(a, (int, float)) and not isinstance(a, bool):
        assert a == pytest.approx(b, rel=rel, abs=1e-7), dove
    else:
        assert a == b, dove


def test_parita(js):
    S = js["serie"]
    t, ur = (np.array([np.nan if v is None else v for v in S[k]], dtype=np.float32) for k in ("t", "ur"))
    comune = {"t": t, "ur": ur, "mese": S["mese"], "anni": S["anni"], "p": S["p"]}
    clima = C.clima_mensile(t, ur, S["mese"])
    uguali(clima, js["clima"], "clima")
    uguali([C.superficie(**o) for o in CASI["superfici"]], js["superficie"], "superficie")
    uguali([C.rimedi(**o, rsi=0.25) for o in CASI["superfici"]], js["rimedi"], "rimedi")
    r = [C.rischio({**comune, "f": 0.62, **o}) for o in CASI["interni"]]
    uguali(r, js["rischio"], "rischio")
    assert r[2]["oreMuffa"] > 100 and r[1]["oreMuffa"] != r[0]["oreMuffa"]
    uguali(C.ventilazione({**comune, **BASE}), js["ventilazione"], "ventilazione")
    x = [C.ricambio(o["G"], o["V"], o["ti"], o["urMax"], o["xe"], S["p"], o["nBase"], o["nMax"]) for o in CASI["ricambi"]]
    uguali(x, js["ricambio"], "ricambio")
    assert {q["esito"] for q in x} == {"basta", "ventilare", "deumidificare", "fuori-umido"} or len({q["esito"] for q in x}) >= 3
    uguali(C.vapore(**CASI["vapore"]), js["vapore"], "vapore")
    esiti, i = set(), 0
    for k, strati in js["esempi"].items():
        for o in CASI["interni"]:
            p = G.parete(strati)
            a = G.anno(p, G.condizioni(clima, o))
            q = js["glaser"][i]
            uguali({"k": k, "U": p["U"], "sd": p["sd"], "a": a, "massa": [G.percento_massa(p, z) for z in a["piani"]]}, q, f"glaser.{k}", 1e-7)
            esiti.add(a["esito"])
            i += 1
    assert {"nessuna", "asciuga"} <= esiti
    i, esiti = 0, set()
    for n, o in enumerate(CASI["interni"]):
        for q in CASI["verifiche"]:
            z = {k: v for k, v in q.items() if k not in ("k", "ponte")}
            p = G.parete(js["esempi"][q["k"]])
            c = G.condizioni(clima, o)
            a = G.superficiale(c, G.f_rsi(p, z.get("rsi", 0.25)), o, R=p["Rtot"] - p["rsi"], **z)
            b = G.superficiale(c, q["ponte"], o, **z)
            uguali(a, js["superficiale"][i], f"superficiale.{n}.{q['k']}", 1e-7)
            uguali(b, js["superficiale"][i + 1], f"ponte.{n}.{q['k']}", 1e-7)
            # stessi mesi della pagina Condensa e muffa con lo stesso fRsi e la stessa soglia
            s = C.rischio({**comune, **o, "f": a["f"], "soglia": a["soglia"]})["mesi"]
            assert [m["sup"]["urSup"] for m in s] == pytest.approx([m["urSup"] for m in a["mesi"]], rel=1e-9)
            esiti |= {a["esito"], b["esito"]}
            i += 2
    assert esiti == {"tranquillo", "muffa", "condensa"}
    uguali(G.anno(G.parete(CASI["doppia"]), G.condizioni(clima, CASI["interni"][1])), js["doppia"], "doppia", 1e-7)
