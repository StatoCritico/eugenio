"""Cogenerazione › lettura dei consumi (chp_consumi.js) e formati nuovi di leggiCurve (cer_fv_calcolo.js), 25/12/2026.

Con Node, senza browser; tutti i file sono sintetici e scritti dalla prova:
- curve elettriche: portale di e-distribuzione (96 colonne, due righe il giorno di ottobre, zeri a marzo), file orario della
  skill load-curve (data;ORA;kWh), lungo con ora ripetuta o con lo scarto dal tempo universale, largo con più prelievi;
- 29 febbraio, cambio dell'ora, kW e kWh, segno decimale, copertura dichiarata, righe ripetute, più anni;
- gas giornaliero e mensile, 12 mesi × F1/F2/F3;
- leggiCurve della CER: niente più «un edificio per ogni quarto d'ora», e i formati di prima letti come prima.
"""
from __future__ import annotations

import datetime as dt
import json
import shutil
import subprocess
from pathlib import Path

import pytest

SITO = Path(__file__).resolve().parents[1] / "sito"
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(not NODE, reason="Node non disponibile")
q = pytest.approx

PROLOGO = r"""
const S = process.argv[1], C = require(S + "/chp_consumi.js"), F = require(S + "/cer_fv_calcolo.js"), M = require(S + "/chp_calcolo.js");
const ing = JSON.parse(require("fs").readFileSync(0, "utf8"));
const prova = (f) => { try { return f(); } catch (e) { return { errore: e.message }; } };
const curve = (t, o) => prova(() => { const r = F.leggiCurve(t, o); return { ...r, copertura: Object.fromEntries(r.copertura), serie: Object.fromEntries([...r.serie].map(([k, v]) => [k, Array.from(v)])) }; });
"""


def node(codice, ing):
    r = subprocess.run([NODE, "-e", PROLOGO + f"console.log(JSON.stringify({codice}));", str(SITO)], input=json.dumps(ing), capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-2000:]
    return json.loads(r.stdout)


def elettrico(testo, **o):
    return node("prova(() => C.leggiElettrico(ing.t, ing.o))", dict(t=testo, o=o))


def gas(testo, **o):
    return node("prova(() => C.leggiGas(ing.t, ing.o))", dict(t=testo, o=o))


# ---------------------------------------------------------------------------------------------- file sintetici
def domenica(anno, mese):
    d = dt.date(anno, mese, 31)
    return d - dt.timedelta((d.weekday() + 1) % 7)


def ora_kwh(h):
    return 4 + h * 0.4                                         # kWh dell'ora civile h, uguale ogni giorno


def it(x):
    return f"{x:.3f}".rstrip("0").rstrip(".").replace(".", ",")


def giorni(anno):
    d = dt.date(anno, 1, 1)
    while d.year == anno:
        yield d
        d += dt.timedelta(1)


ORARI = [f"{i * 15 // 60:02d}:{i * 15 % 60:02d}-{(i + 1) * 15 // 60 % 24:02d}:{(i + 1) * 15 % 60:02d}" for i in range(96)]


def portale(anno, da=None, a=None, pod=None):
    """Come l'esportazione del portale: ottobre su due righe (ora legale fino alle 3, poi ora solare dalle 2), marzo a zero."""
    righe = [("POD;" if pod else "") + "Giorno;" + ";".join(ORARI)]
    for d in giorni(anno):
        if (da and d < da) or (a and d > a):
            continue

        def riga(ok):
            righe.append((f'"{pod}";' if pod else "") + f'"{d:%d/%m/%Y}";' + ";".join(f'"{it(ora_kwh(i // 4) / 4) if ok(i) else 0}"' for i in range(96)) + ";")
        if d == domenica(anno, 10):
            riga(lambda i: i < 12)
            riga(lambda i: i >= 8)
        elif d == domenica(anno, 3):
            riga(lambda i: not 8 <= i < 12)
        else:
            riga(lambda i: True)
    return "\n".join(righe) + "\n"


def load_curve(anno):
    """Il file orario della skill: ORA da 1 a 24, l'ora 3 di ottobre contiene due ore, quella di marzo è zero."""
    righe = ["data;ORA;kWh"]
    for d in giorni(anno):
        for h in range(24):
            k = 2 if d == domenica(anno, 10) and h == 2 else 0 if d == domenica(anno, 3) and h == 2 else 1
            righe.append(f"{d:%d/%m/%Y} 00:00;{h + 1};{it(k * ora_kwh(h))}")
    return "\n".join(righe) + "\n"


GIORNO = sum(ora_kwh(h) for h in range(24))


def indice(anno, d):
    return (d - dt.date(anno, 1, 1)).days * 24


# ---------------------------------------------------------------------------------------------- curve elettriche
@pytest.mark.parametrize("anno", [2024, 2025])
@pytest.mark.parametrize("scrivi,formato,passo", [(portale, "portale", 15), (load_curve, "load-curve", 60)])
def test_portale_e_load_curve(anno, scrivi, formato, passo):
    r = elettrico(scrivi(anno))
    n = 366 if anno == 2024 else 365
    assert (r["formato"], r["passoMinuti"], r["anno"], r["copertura"], r["unita"], r["unitaDubbia"]) == (formato, passo, anno, 1, "kWh", False)
    assert r["totale"] == q(n * GIORNO) and r["energiaFile"] == q(n * GIORNO) and len(r["ore"]) == 8784
    # ogni giorno uguale, anche i due del cambio dell'ora e il 29 febbraio
    for d in (dt.date(anno, 1, 1), domenica(anno, 3), domenica(anno, 10), dt.date(anno, 12, 31)) + ((dt.date(2024, 2, 29),) if n == 366 else ()):
        i = indice(anno, d)
        assert r["ore"][i:i + 24] == q([ora_kwh(h) for h in range(24)]), d
    if n == 365:
        assert r["ore"][8760:] == [None] * 24
    assert sum(map(sum, r["mesiFasce"])) == q(r["totale"]) and r["avvisi"] == []


def test_cambio_ora_somma():
    """Con «somma» l'energia resta dov'è scritta: due ore in quella di ottobre, zero in quella di marzo."""
    r = elettrico(portale(2025), cambioOra="somma")
    o, m = indice(2025, domenica(2025, 10)) + 2, indice(2025, domenica(2025, 3)) + 2
    assert r["ore"][o] == q(2 * ora_kwh(2)) and r["ore"][m] == 0 and r["totale"] == q(r["energiaFile"])


def test_portale_con_pod_ripetizioni_e_copertura():
    a = portale(2025, a=dt.date(2025, 6, 30), pod="IT001E00000001")
    # lo stesso mese scaricato due volte, la seconda con un valore rettificato
    doppio = portale(2025, da=dt.date(2025, 6, 1), a=dt.date(2025, 6, 30), pod="IT001E00000001").split("\n")[1:-1]
    doppio[0] = doppio[0].replace('"1";', '"5";', 1)
    r = elettrico(a + "\n".join(doppio))
    assert r["pod"] == "IT001E00000001" and r["copertura"] == q(181 / 365) and r["oreMancanti"] == 184 * 24
    assert r["ore"][indice(2025, dt.date(2025, 6, 1))] == q(ora_kwh(0) + 4) and r["ore"][indice(2025, dt.date(2025, 7, 1))] is None
    assert any("30 righe ripetute" in x for x in r["avvisi"]) and any("copertura 49,6 %" in x for x in r["avvisi"])


def lungo(anno, passo, valore, titolo, ripeti=True, ore_fine=False, fuso=None):
    righe = [titolo]
    t, fine = dt.datetime(anno, 1, 1), dt.datetime(anno + 1, 1, 1)
    if fuso:                                                   # istanti veri in tempo universale
        t, fine = t - dt.timedelta(hours=1), fine - dt.timedelta(hours=1)
    mar, ott = domenica(anno, 3), domenica(anno, 10)
    while t < fine:
        volte = 1
        if not fuso and ripeti and t.hour == 2 and t.date() == mar:
            volte = 0
        if not fuso and ripeti and t.hour == 2 and t.date() == ott:
            volte = 2
        s = t + dt.timedelta(minutes=passo if ore_fine else 0)
        righe += [f"{s:%Y-%m-%d %H:%M}{'Z' if fuso else ''};{valore}"] * volte
        t += dt.timedelta(minutes=passo)
    return "\n".join(righe)


def test_lungo_unita_e_ora_legale():
    # 10 kW ogni quarto d'ora → 10 kWh all'ora, anche quando l'ora di ottobre è scritta due volte e quella di marzo manca
    r = elettrico(lungo(2025, 15, "10", "data_ora;kW"))
    assert (r["formato"], r["unita"], r["passoMinuti"], r["copertura"]) == ("lungo", "kW", 15, 1) and set(r["ore"][:8760]) == {10}
    assert r["energiaFile"] == q(87600) and r["avvisi"] == []
    # stesso risultato con gli istanti in tempo universale
    u = elettrico(lungo(2025, 60, "10", "inizio;kwh", fuso="Z"))
    assert u["copertura"] == 1 and set(u["ore"][:8760]) == {10}
    # etichetta di fine intervallo: 01:00 è l'ora 0, la prima ora dell'anno dopo è l'ultima di questo
    f = elettrico(lungo(2025, 60, "3", "data_ora;MWh", ripeti=False, ore_fine=True), etichetta="fine")
    assert f["anno"] == 2025 and f["copertura"] == 1 and f["ore"][0] == 3000 and f["ore"][8759] == 3000
    # senza unità: kWh con dubbio dichiarato; indicata a mano: kW
    t = lungo(2025, 15, "10", "data_ora;valore")
    d = elettrico(t)
    assert d["unitaDubbia"] and d["ore"][5] == 40 and any("kW" in x for x in d["avvisi"])
    assert elettrico(t, unita="kW")["ore"][5] == 10


def test_segno_decimale():
    for testo, atteso in (("0.125", 0.125), ("0,125", 0.125), ("1.250,5", 1250.5), ("1,250.5", 1250.5)):
        assert elettrico(lungo(2025, 60, testo, "data_ora;kWh"))["ore"][0] == q(atteso), testo
    r = elettrico(lungo(2025, 60, "1.250", "data_ora;kWh"))
    assert r["ore"][0] == 1250 and any("migliaia" in x for x in r["avvisi"])
    assert elettrico(lungo(2025, 60, "1.250", "data_ora;kWh"), decimalePunto=True)["ore"][0] == 1.25


def test_largo_buchi_e_piu_anni():
    righe = ["data_ora;P1;P2"]
    for anno in (2024, 2025):
        t = dt.datetime(anno, 1, 1)
        while t.year == anno and not (anno == 2025 and t.month > 3):
            righe.append(f"{t:%d/%m/%Y %H:%M};{anno - 2023};{'' if t.hour == 5 else 10}")
            t += dt.timedelta(hours=1)
    t = "\n".join(righe)
    r = elettrico(t)
    # 2024 intero ma con un'ora su 24 vuota in P2: la somma vale solo dove ci sono tutti e due
    assert r["formato"] == "largo" and r["elencoPod"] == ["P1", "P2"] and r["anno"] == 2024 and r["copertura"] == q(23 / 24, abs=1e-4)
    assert r["ore"][4] == 11 and r["ore"][5] is None and any("2 prelievi" in x for x in r["avvisi"])
    assert elettrico(t, pod="P1")["copertura"] == 1 and elettrico(t, pod="P1", anno=2025)["ore"][0] == 2
    assert [x["anno"] for x in r["anni"]] == [2024, 2025]
    assert "anni presenti" in elettrico(t, anno=2023)["errore"] and "non trovato" in elettrico(t, pod="P9")["errore"]


def test_curva_nel_motore():
    """La curva letta si passa al motore come ElMis: le ore mancanti si ricostruiscono, il resto è quello del file."""
    r = node("""(() => { const c = C.leggiElettrico(ing.t), cal = M.calendario(2025), un = Array.from({ length: 24 }, () => [1, 1, 1]);
      const L = M.carichi({ Categorie: ["c"], CatTermico: "c", CatElettrico: "c", CatFrigo: "c", Prof_termico: un, Prof_elettrico: un, ElMis: c.ore, ElFattMF: Array.from({ length: 12 }, () => [2300, 1700, 3900]),
        ZeriMancanti: "No", MoltEl: 1, MoltTh: 1, EtaCaldaie: 0.9, PCI: 10, GasFattM: Array(12).fill(0), FrigoMese: Array(12).fill(0), QuotaBaseGas: 0 }, cal, {});
      return { mis: L.oreMisurate, stim: L.oreStimate, a: L.el[10], b: L.el[8000], atteso: [2300, 1700, 3900][cal.fascia[8000]] / cal.oreMF[cal.mese[8000] * 3 + cal.fascia[8000]] }; })()""", dict(t=portale(2025, a=dt.date(2025, 6, 30))))
    assert r["mis"] == 181 * 24 and r["stim"] == 184 * 24 and r["a"] == q(ora_kwh(10)) and r["b"] == q(r["atteso"])


def test_errori_chiari():
    assert "manca la colonna della data" in elettrico("a;b\n1;2\n")["errore"]
    assert "data non valida" in elettrico("data_ora;kwh\n31/02/2025 00:00;1\n01/03/2025 00:00;1\n")["errore"]
    assert "ora non valida" in elettrico("data;ORA;kWh\n01/01/2025;26;1\n01/01/2025;2;1\n")["errore"]
    assert "righe di dati" in elettrico("data;kwh")["errore"]


# ---------------------------------------------------------------------------------------------- gas
def test_gas_giornaliero():
    t = "\n".join(["Data;Smc"] + [f"{d:%d/%m/%Y};{it(100 + d.month)}" for d in giorni(2024) if d != dt.date(2024, 5, 7)])
    r = gas(t)
    assert (r["tipo"], r["anno"]) == ("giornaliero", 2024) and len(r["giorni"]) == 366 and r["giorni"][59] == 102      # 29 febbraio
    assert r["copertura"] == q(365 / 366) and r["mesi"][1] == q(29 * 102) and r["mesi"][4] is None and r["giorni"][127] is None
    assert any("Mancano 1 giorni" in x for x in r["avvisi"])


def test_gas_mensile_e_unita():
    nomi = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre"]
    r = gas("Mese;Gas Sm³\n" + "\n".join(f"{n};{1000 * (i + 1)}" for i, n in enumerate(nomi)))
    assert r["tipo"] == "mensile" and r["mesi"] == [1000 * i for i in range(1, 13)] and r["copertura"] == 1 and r["avvisi"] == []
    iso = "mese;kWh\n" + "\n".join(f"{a}-{m:02d};{10000 if a == 2025 else 1}" for a in (2024, 2025) for m in range(1, 13))
    assert "potere calorifico" in gas(iso)["errore"]
    r = gas(iso, kWhPerSmc=10)
    assert r["anno"] == 2025 and r["mesi"] == [1000] * 12
    r = gas("mese;smc\n2025-01;5\n2025-02;6")
    assert r["copertura"] == q(2 / 12) and "Mancano i mesi: mar" in r["avvisi"][0]


def test_mesi_per_fascia():
    leggi = lambda t: node("prova(() => C.leggiMesiFasce(ing))", t)
    r = leggi((SITO / "esempi" / "consumi_fasce_esempio.csv").read_text(encoding="utf-8"))
    assert r["completo"] and r["mesiFasce"][0] == [182000, 96000, 141000] and r["gas"] is None
    r = leggi("mese;gas_smc;el_f1_kwh;el_f2_kwh;el_f3_kwh\n2025-01;1200,5;10;20;30\n2025-03;1;1;1;")
    assert r["mesiFasce"][0] == [10, 20, 30] and r["gas"][0] == 1200.5 and r["mesiPresenti"] == 1 and r["anno"] == 2025 and not r["completo"]
    assert leggi("mese;F1 (MWh);F2 (MWh);F3 (MWh)\ngen;1,5;2;3")["mesiFasce"][0] == [1500, 2000, 3000]
    assert "due volte" in leggi("mese;F1;F2;F3\n1;1;1;1\n1;1;1;1")["errore"] and "servono le colonne" in leggi("mese;F1\n1;1")["errore"]


# ---------------------------------------------------------------------------------------------- leggiCurve della CER
def test_leggi_curve_formati_senza_pod():
    p, c = portale(2025), load_curve(2025)
    a, b = node("[curve(ing.p), curve(ing.c)]", dict(p=p, c=c))
    for r, formato, passo, nome in ((a, "giorno", 15, "curva"), (b, "largo", 60, "kWh")):
        assert list(r["serie"]) == [nome] and r["formato"] == formato and r["passoMinuti"] == passo and r["copertura"][nome] == 1
        s = r["serie"][nome]
        assert sum(s) == q(365 * GIORNO) and s[:24] == q([ora_kwh(h) for h in range(24)]) and s[8759] == q(ora_kwh(23))


def test_leggi_curve_con_pod():
    con = "id;" + load_curve(2025).replace("\n", "\nA;").rstrip("A;")
    a, b = node("[curve(ing.a), curve(ing.b)]", dict(a=con, b=portale(2025, pod="IT1")))
    assert list(a["serie"]) == ["A"] and sum(a["serie"]["A"]) == q(365 * GIORNO) and a["avvisi"] == [] and a["serie"]["A"][5] == q(ora_kwh(5))
    assert list(b["serie"]) == ["IT1"] and sum(b["serie"]["IT1"]) == q(365 * GIORNO) and b["avvisi"] == []


def test_leggi_curve_formati_di_prima():
    """24 edifici con dati orari restano 24 edifici, anche se i codici sono numeri; l'esempio del sito non cambia."""
    righe = ["data_ora;" + ";".join(str(i) for i in range(1, 25))]
    righe += [f"2025-01-{1 + h // 24:02d} {h % 24:02d}:00;" + ";".join(str(i) for i in range(1, 25)) for h in range(72)]
    a, b = node("[curve(ing.a), curve(ing.b)]", dict(a="\n".join(righe), b=(SITO / "esempi" / "cer_fv_curve_esempio.csv").read_text(encoding="utf-8")))
    assert a["formato"] == "largo" and len(a["serie"]) == 24 and a["serie"]["7"][0] == 7
    assert b["formato"] == "largo" and list(b["serie"]) == ["S01", "S02", "S03", "S04", "S05"] and b["avvisi"] == [] and b["serie"]["S01"][0] == 10.42


def test_segno_decimale_mescolato():
    """(31/12/2026) metà file col punto e metà con la virgola: tutti e due decimali, con un avviso; vale anche per le curve della CER."""
    r = lungo(2025, 60, "17.5", "data_ora;kWh").split("\n")
    k = len(r) // 2
    t = "\n".join(r[:k] + [x.replace("17.5", "17,415") for x in r[k:]])
    x = elettrico(t)
    assert x["ore"][0] == 17.5 and x["ore"][8000] == 17.415 and any("mescola" in a for a in x["avvisi"])
    c = node("curve(ing.t)", dict(t=t))
    v = [y for y in list(c["serie"].values())[0] if y]
    assert {17.5, 17.415} <= set(v) and max(v) <= 35 and any("mescola" in a for a in c["avvisi"])
