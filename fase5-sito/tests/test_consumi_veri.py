"""Calcoli di consumi_calcoli.js con node (02/01/2027), casi fatti a mano: unità e combustibili, letture con le date, stagioni a cavallo
dell'anno, anno da mesi sparsi, potenza dalla firma, fiducia, riferimenti e stima dell'epoca, usi elettrici, classifica corretta."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

SITO = Path(__file__).resolve().parents[1] / "sito"
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="node non disponibile")
TESTA = f"""const C = require({json.dumps(str(SITO / 'consumi_calcoli.js'))}), F = require({json.dumps(str(SITO / 'firma_energetica.js'))});
const ORA = 3600000, da = F.daCivile(2016, 7, 1, 0), anno = (d) => new Date(d * 864e5).getUTCFullYear(), mese = (d) => new Date(d * 864e5).getUTCMonth();
const serie = (f, anni = 10) => {{ const n = Math.round(365.25 * 24 * anni); return {{ inizio: da, t: Float64Array.from({{ length: n }}, (_, i) => f(F.giornoLocale(da + i * ORA))) }}; }};
const fuori = (x) => process.stdout.write(JSON.stringify(x));
"""


def node(codice: str):
    r = subprocess.run(["node", "-e", TESTA + codice], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-2000:]
    return json.loads(r.stdout)


def test_unita_e_combustibili():
    r = node("""const k = (v, u, c, p) => C.inKwh(v, u, c, p); fuori({
      gas: ["mc", "Smc", "m³", "Sm3", " M3 "].map((u) => k(1000, u).kwh), nmc: k(1000, "Nmc").kwh, gj: k(1, "GJ").kwh, mj: k(36, "MJ").kwh, mwh: k(2, "MWh").kwh, kwh: k(7, "kWh").kwh,
      gasolio: k(100, "litri", "gasolio").kwh, gasolioKg: k(1, "kg", "gasolio").kwh, gpl: k(100, "l", "gpl").kwh, gplMc: k(1, "mc", "gpl").kwh, pellet: k(1, "t", "pellet").kwh, legna: k(10, "quintali", "legna").kwh, mio: k(10, "kg", "pellet", { pellet: 5 }).kwh,
      errori: [k(5, "steri", "legna"), k(5, "litri"), k(5, "", "gas"), k(5, "mc", "pellet"), k(5, "kg", "gas"), k(null, "kWh"), k(5, "litri", "calore")] })""")
    assert r["gas"] == [pytest.approx(9525)] * 5 and r["nmc"] == pytest.approx(9525 * 1.055)
    assert r["gj"] == pytest.approx(277.7778, abs=1e-3) and r["mj"] == pytest.approx(10) and r["mwh"] == 2000 and r["kwh"] == 7
    assert r["gasolioKg"] == pytest.approx(42.873 / 3.6) and r["gasolio"] == pytest.approx(100 * 0.84 * 42.873 / 3.6)
    assert r["gpl"] == pytest.approx(100 * 0.56 * 45.858 / 3.6) and r["gplMc"] == pytest.approx(2.3 * 45.858 / 3.6)
    assert r["pellet"] == pytest.approx(4667) and r["legna"] == pytest.approx(3833) and r["mio"] == 50
    assert all(x["kwh"] is None and x["errore"] for x in r["errori"])


def test_letture_con_le_date():
    r = node("""fuori([C.leggiLetture("15/10/2024;31/10/2024;100\\n01/11/2024;31/01/2025;4.170\\n"), C.leggiLetture("2024-10-15;2024-11-15;10\\n2024-11-15;2024-12-15;20"),
      C.leggiLetture("01/10/2024;1.000\\n01/01/2025;1.250,5\\n01/02/2025;900"), C.leggiLetture("01/10/2024;31/12/2024;5\\n01/12/2024;31/01/2025;9\\nciao 3\\n31/02/2025;01/03/2025;2"), C.leggiLetture("01/10/2024;31/12/2024;4.170", false)])""")
    bollette, chiuse, contatore, errate, mwh = r
    assert [p["d1"] - p["d0"] for p in bollette["periodi"]] == [17, 92] and bollette["periodi"][1]["consumo"] == 4170      # giorno «al» compreso
    assert [p["d1"] - p["d0"] for p in chiuse["periodi"]] == [31, 30]                                                      # date di lettura: contate una volta
    assert contatore["contatore"] and [(p["d1"] - p["d0"], p["consumo"]) for p in contatore["periodi"]] == [(92, 250.5)] and "contatore" in contatore["errori"][0]
    assert len(errate["periodi"]) == 1 and len(errate["errori"]) == 3
    assert mwh["periodi"][0]["consumo"] == 4.17


def test_stagioni_a_cavallo_dell_anno():
    """Freddo solo da novembre a marzo: 5 °C negli inverni normali, 10 °C nell'ultimo. Consumo vero: 2 al giorno più 0,5 per grado giorno."""
    r = node("""const stag = (d) => anno(d) - (mese(d) < 6 ? 1 : 0), f = (d) => (mese(d) >= 10 || mese(d) <= 2 ? (stag(d) === 2025 ? 10 : 5) : 22), D = C.giornaliere(serie(f));
      const g = (a, m, x) => Date.UTC(a, m - 1, x) / 864e5, vero = (a, b) => { let c = 0; for (let d = a; d < b; d++) c += 2 + 0.5 * Math.max(0, 20 - f(d)); return c; };
      const P = [[g(2024, 7, 1), g(2024, 10, 20)], [g(2024, 10, 20), g(2025, 1, 15)], [g(2025, 1, 15), g(2025, 7, 1)], [g(2025, 7, 1), g(2025, 12, 10)], [g(2025, 12, 10), g(2026, 4, 1)]].map(([a, b]) => ({ d0: a, d1: b, consumo: vero(a, b) }));
      const S = C.stagioni(P, D), corta = C.stagioni(P.slice(1, 2), D, { base: 2 }), unico = C.stagioni([{ d0: g(2025, 1, 1), d1: g(2026, 1, 1), consumo: vero(g(2025, 1, 1), g(2026, 1, 1)) }], D, { base: 2 });
      fuori({ S, corta, unico, tot: P.map((p) => p.consumo), gg: C.gradiGiorno(D, g(2025, 1, 1), g(2025, 1, 11)).gg, chiuso: C.gradiGiorno(D, g(2025, 1, 1), g(2025, 1, 11), [[2, 1], [3, 1]]).gg });""")
    S = r["S"]
    assert S["base"] == pytest.approx(2) and S["origine"] == "estate" and [x["nome"] for x in S["righe"]] == ["2024/25", "2025/26"]
    assert sum(x["consumo"] for x in S["righe"]) == pytest.approx(sum(r["tot"]))
    a, b = S["righe"]
    assert a["gg"] == pytest.approx(151 * 15) and b["gg"] == pytest.approx(151 * 10) and a["consumo"] == pytest.approx(365 * 2 + 0.5 * 151 * 15)
    # clima medio: nove inverni a 15 gradi giorno al giorno e uno a 10; a pari clima le due stagioni consumano uguale
    atteso = 730 + 0.5 * 151 * 14.5
    assert a["annuo"] == pytest.approx(atteso, rel=5e-3) and b["annuo"] == pytest.approx(atteso, rel=5e-3) and S["scarto"] < 0.01
    assert r["corta"]["righe"][0]["coperta"] is False and r["corta"]["media"] is None
    # un periodo solo di un anno solare si divide fra due stagioni in base al freddo
    u = r["unico"]["righe"]
    assert len(u) == 2 and u[0]["consumo"] == pytest.approx(181 * 2 + 0.5 * (90 * 15 + 61 * 10) * (90 * 15) / (90 * 15 + 61 * 10))
    assert r["gg"] == 150 and r["chiuso"] == 0


def test_anno_da_mesi_sparsi():
    """Base 30 al mese e 0,5 per grado giorno: i mesi mancanti si stimano, non si moltiplicano; senza un mese mite l'anno manca."""
    r = node("""const gg = [450, 380, 280, 120, 20, 0, 0, 0, 0, 90, 270, 420], m = (l) => l.map((i) => ({ mese: `2025-${String(i).padStart(2, "0")}`, gg: gg[i - 1], consumo: 30 + 0.5 * gg[i - 1] })), f = { base: 30, pendenza: 0.5, r2: 1 };
      fuori([C.annoDaMesi(m([1,2,3,4,5,6,7,8,9,10,11,12]), f, null), C.annoDaMesi(m([10,11,12,1,2,3,4]), f, gg), C.annoDaMesi(m([12,1,2]), f, gg), C.annoDaMesi(m([10,11,12,1]), { ...f, r2: 0.2 }, gg), C.annoDaMesi(m([10,11,12,1]), f, null),
        C.annoDaMesi([...m([1,2,3,4,5,6,7,8,9,10,11,12]), { mese: "2026-01", consumo: 455, gg: 850 }], f, null)])""")
    vero = 360 + 0.5 * 2030
    assert r[0] == {"valore": vero, "modo": "completo", "mancanti": [], "perche": ""}
    assert r[1]["valore"] == pytest.approx(vero) and r[1]["modo"] == "stima" and r[1]["mancanti"] == [5, 6, 7, 8, 9]
    assert all(x["valore"] is None and x["modo"] == "manca" and x["perche"] for x in r[2:5])
    assert r[5]["valore"] == pytest.approx(vero + 100)                                     # due gennai: se ne conta la media


def test_potenza_del_generatore():
    """0,5 Smc/h per grado sotto 16 °C: a −4 °C 10 Smc/h × 9,525 × 0,9 = 85,7 kW."""
    r = node("""const p = Array.from({ length: 40 }, (_, i) => { const t = -2 + 0.6 * i; return { k: i, g: 0, da: 0, ore: 168, attese: 168, t, y: 3 + 0.5 * Math.max(0, 16 - t) + (i % 2 ? 0.1 : -0.1) }; }), P = F.adatta(p, { modello: "risc" });
      const X = C.potenza(P, { tp: -4, kwh: 9.525, eta: 0.9, ore: 12, margine: 0.1, freddo: -2 }), retta = F.adatta(p.slice(0, 20), { modello: "retta" });
      fuori({ X, v: P.cov, th: P.th, sh: P.sh, t95: P.t95, nomi: P.nomi, retta: C.potenza(retta, { tp: -4 }), caldo: C.potenza(P, { tp: 18 }), inst: [60, 180, 300, 600].map((k) => C.confrontoInstallata(k, X).esito) });""")
    X = r["X"]
    assert X["continua"] == pytest.approx(85.7, rel=0.02) and X["accesa"] == pytest.approx(2 * X["continua"]) and X["scelta"] == pytest.approx(2.2 * X["continua"]) and X["oltre"] == 2
    i, j = r["nomi"].index("sh"), r["nomi"].index("th")
    a, b, v = r["th"] + 4, r["sh"], r["v"]
    assert X["errore"] == pytest.approx(r["t95"] * (a * a * v[i][i] + 2 * a * b * v[i][j] + b * b * v[j][j]) ** 0.5 * 9.525 * 0.9, rel=1e-9)
    assert "retta" in r["retta"]["motivo"] and "più alta" in r["caldo"]["motivo"]
    assert r["inst"] == ["piccola", "giusta", "abbondante", "grande"]


def test_punti_di_durata_diversa_e_fiducia():
    """Un periodo di 60 giorni pesa come due da 30; firma pulita = buona, pochi punti sparsi = scarsa."""
    r = node("""const base = [[2, 11], [6, 9.2], [9, 7.3], [13, 5.6], [18, 4.1], [20, 4]].map(([t, y], i) => ({ k: 2 * i, g: 0, ore: 720, attese: 720, t, y })), doppio = [...base, { ...base[0], k: 20 }], pesi = base.map((p, i) => ({ ...p, w: i ? 1 : 2 }));
      const a = F.adatta(doppio, { modello: "retta" }), b = F.adatta(pesi, { modello: "retta" }), m = serie((d) => 10 + 10 * Math.cos(2 * Math.PI * (d - 200) / 365.25)), g = (x) => Math.floor(da / 864e5) + x;
      const P = C.puntiPeriodi([{ d0: g(200), d1: g(230), consumo: 720 }, { d0: g(230), d1: g(290), consumo: 720 }, { d0: g(9000), d1: g(9030), consumo: 1 }], m);
      const puliti = Array.from({ length: 52 }, (_, i) => { const t = -2 + 0.5 * i; return { k: 3 * i, g: 0, ore: 168, t, y: 20 + 2 * Math.max(0, 16 - t) + (i % 3 - 1) * 0.3 }; }), sparsi = [[0, 9], [3, 2], [5, 8], [6, 3], [8, 5]].map(([t, y], k) => ({ k, g: 0, ore: 720, t, y }));
      fuori({ a: [a.base, a.s], b: [b.base, b.s], P, buona: C.fiducia(F.adatta(puliti), puliti, { periodo: "settimana" }), scarsa: C.fiducia(F.adatta(sparsi, { modello: "retta" }), sparsi, {}) });""")
    assert r["a"] == [pytest.approx(x) for x in r["b"]]
    p, q = r["P"]["punti"]
    assert r["P"]["scartati"] == 1 and p["y"] == pytest.approx(1, abs=2e-3) and q["w"] == pytest.approx(2 * p["w"], rel=2e-3)
    assert r["buona"]["livello"] == "buona" and r["scarsa"]["livello"] == "scarsa"


def test_riferimenti_e_stima_dell_epoca():
    r = node("""const N = require(%s); require(%s);
      const n = 8760, inizio = "2025-01-01T00:00:00Z", t = Array.from({ length: n }, (_, i) => 13 - 11 * Math.cos(2 * Math.PI * (i / 24 - 20) / 365)), clima = { inizio, t, ghi: new Array(n).fill(0), dhi: new Array(n).fill(0) };
      const ed = C.edificioSemplice(164, "isolato", 2), v = C.edificioSemplice(82, "intermedio", 5), f = (epoca) => C.stimaEpoca({ ed, epoca, uso: "residenziale", zona: "E", clima, lat: 44, lon: 12 }), S = f("E12"), nuova = f("E16");
      fuori({ ed, v, S, nuova, att: C.atteso(S, { gg: S.gg, giorni: 365, eta: 1 }), mezzo: C.atteso(S, { gg: S.gg / 2, giorni: 0, eta: 0.5 }), g: [1.5, 1, 0.5].map((x) => C.giudizio(x, 1).esito), rif: [C.riferimento("scuola", "E", "termico"), C.riferimento("scuola", "A", "termico"), C.riferimento("scuola", "D", "elettrico"), C.riferimento("uffici", "D", "termico"), C.riferimento("residenziale", "E", "termico")] });"""
             % (json.dumps(str(SITO / "edificio_energia.js")), json.dumps(str(SITO / "edifici_calcoli.js"))))
    # 164 m² netti in due piani: pianta 100 m², lati di 10 m, 240 m² di pareti, un ottavo di finestre
    assert r["ed"]["tetto"] == pytest.approx(100) and r["ed"]["perimetro"] == pytest.approx(40)
    assert sum(x["lorda"] for x in r["ed"]["superfici"].values()) == pytest.approx(240) and sum(x["vetrata"] for x in r["ed"]["superfici"].values()) == pytest.approx(20.5)
    assert r["v"]["tetto"] == r["v"]["pavimento"] == 0 and sum(x["lorda"] for x in r["v"]["superfici"].values()) == pytest.approx(60)
    S = r["S"]
    assert 100 < S["calore"] / 164 < 350 and r["nuova"]["calore"] < 0.5 * S["calore"]
    assert r["att"] == pytest.approx(S["calore"] + S["acqua"]) and r["mezzo"] == pytest.approx(S["calore"])
    assert r["g"] == ["alto", "linea", "basso"]
    assert r["rif"][0]["media"] == 102.5 and r["rif"][1] is None and r["rif"][2]["media"] == 16.7 and r["rif"][3]["media"] == 86.4 and r["rif"][4] is None


def test_usi_elettrici():
    r = node("""const l = [{ nome: "Luci", w: 500, ore: 10, giorni: 200, quanti: 2 }, { nome: "Rete", w: 100, ore: 24, giorni: 365, quanti: 1 }, { nome: "Vuota", w: 10, ore: null, giorni: 3, quanti: 1 }, { nome: "Troppe ore", w: 10, ore: 30, giorni: 3, quanti: 1 }];
      fuori([C.usiElettrici(l, 5000), C.usiElettrici(l, 3000), C.usiElettrici(l, 2000), C.usiElettrici([], 100)])""")
    a = r[0]
    assert a["totale"] == pytest.approx(2876) and a["incomplete"] == 2 and a["confronto"]["resto"] == pytest.approx(2124)
    assert [x["confronto"]["esito"] for x in r] == ["manca", "torna", "troppo", "manca"]


def test_classifica_corretta():
    """Stesso consumo in climi diversi: a pari clima consuma di più chi sta al caldo. Un vettore solo non fa sembrare migliore la sede."""
    r = node("""const s = (id, x) => ({ id, nome: id, superficie: 100, termico: null, elettrico: null, ...x });
      const A = C.classifica([s("freddo", { termico: 10000, gg: 3000 }), s("caldo", { termico: 10000, gg: 1000 }), s("solo-el", { elettrico: 900 }), s("tutti", { termico: 5000, gg: 2000, elettrico: 500 })]);
      const B = C.classifica([s("s1", { uso: "scuola", termico: 100 }), s("s2", { uso: "scuola", termico: 200 }), s("s3", { uso: "scuola", termico: 300 }), s("o", { uso: "ospedale", termico: 9000 })]);
      const D = C.classifica([s("a", { termico: 10000, gg: 3000, base_quota: 0.5 }), s("b", { termico: 1, gg: 1000 }), { id: "v", nome: "v", superficie: 10, kwh_m2: 50 }]);
      fuori([A, B, D].map((x) => ({ gg: x.ggRiferimento, r: Object.fromEntries(x.righe.map((y) => [y.id, y])) })))""")
    A, B, D = r
    assert A["gg"] == 2000 and A["r"]["freddo"]["termico_corretto"] == pytest.approx(200 / 3) and A["r"]["caldo"]["termico_corretto"] == pytest.approx(200)
    assert A["r"]["caldo"]["punteggi"]["intensita"] == 100 and A["r"]["solo-el"]["punteggi"]["intensita"] is None and A["r"]["solo-el"]["punteggi"]["elettrico"] == 100
    assert [B["r"][k]["punteggi"]["intensita"] for k in ("s1", "s2", "s3", "o")] == [0, 50, 100, 100] and B["r"]["s1"]["gruppi"]["intensita"] == "scuola" and B["r"]["o"]["gruppi"]["intensita"] == "tutte"
    assert D["r"]["a"]["termico_corretto"] == pytest.approx(100 * (0.5 + 0.5 * 2 / 3)) and D["r"]["v"]["vecchia"] is True
