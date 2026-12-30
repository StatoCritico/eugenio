"""Cogenerazione › dati della pagina di calcolo (30/12/2026): database dei modelli, «Riempi dai listini», file d'esempio.

- modelli.json: schema, limiti fisici, fonti, nessun costo, colonne del foglio esistenti in campi.json;
- chp_listini.js (con Node): unità, media dei mesi pesata sui consumi, lotti per regione, listini solo spread, nessun
  prezzo di borsa anche se comparisse nel file; il campione è inventato con la struttura di prezzi_pubblici.py, e se nel
  repository c'è il file vero (dati/prezzi/indici.json) si prova anche quello;
- esempi: si leggono con i lettori della pagina e i totali tornano fra loro.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

RADICE = Path(__file__).resolve().parents[2]
SITO = RADICE / "fase5-sito" / "sito"
FASE13 = RADICE / "fase13-cogenerazione"
FILE = SITO / "dati" / "chp" / "modelli.json"
DATI = json.loads(FILE.read_text(encoding="utf-8"))
MODELLI = DATI["modelli"]
sys.path.insert(0, str(FASE13 / "modelli"))
import costruisci_modelli as CM  # noqa: E402
import esempi as ES  # noqa: E402

NODE = shutil.which("node")
con_node = pytest.mark.skipif(not NODE, reason="Node non disponibile")
q = pytest.approx


# ------------------------------------------------------------------------------------------------ modelli
CAMPI = {"id", "nome", "marca", "modello", "tecnologia", "kWe", "kWt", "el50", "th50", "el75", "th75", "el100", "th100", "min", "orerev",
         "tMandata", "tRitorno", "condensazione", "stimato", "calcolato", "fonte", "avvisi"}


def test_schema():
    assert len(MODELLI) > 100
    fonti = {f["id"] for f in DATI["fonti"]}
    for m in MODELLI:
        assert set(m) == CAMPI, m["nome"]
        assert m["nome"] and m["marca"] and m["fonte"] in fonti
        assert m["tecnologia"] in {"motore a gas", "microturbina", "turbina a gas", "celle a combustibile"}
        assert set(m["stimato"]) | set(m["calcolato"]) <= CAMPI and not set(m["stimato"]) & set(m["calcolato"])
    for k in ("id", "nome"):
        assert len({m[k] for m in MODELLI}) == len(MODELLI)
    assert fonti == {m["fonte"] for m in MODELLI}, "fonti senza modelli"
    for f in DATI["fonti"]:
        assert f["titolo"] and f["indirizzo"].startswith("https://") and f["letta"] and f["condizioni"] in {"lette", "opere", "non trovate"}


def test_limiti_fisici():
    for m in MODELLI:
        assert 0 < m["kWe"] < 50000 and 0 < m["kWt"] < 100000
        assert 0.2 <= m["min"] <= 0.8 and (m["orerev"] is None or 20000 <= m["orerev"] <= 100000)
        for c in (50, 75, 100):
            assert 0.15 < m[f"el{c}"] < 0.62 and 0.2 < m[f"th{c}"] < 0.85, (m["nome"], c)
            assert m[f"el{c}"] + m[f"th{c}"] < 1.108, m["nome"]           # PCS/PCI del metano: oltre è impossibile
        assert m["avvisi"] == CM.avvisi(m), m["nome"]                     # chi supera 95 % o 108 % è segnalato
    con = {m["nome"] for m in MODELLI if m["avvisi"]}
    assert "TEDOM neoTower 20.0 TY" in con and len(con) == 13


def test_nessun_costo_ne_testo():
    testo = FILE.read_text(encoding="utf-8")
    assert not re.search(r"€|\beur|DB_eurkwe|DB_manut|\bv5_|\"note\"", testo, re.I)
    assert not re.search(r"foglio originale|forum|\bfase \d|agente", testo, re.I)
    assert all(len(str(v)) < 90 for m in MODELLI for k, v in m.items() if isinstance(v, str))


def test_fonti_escluse_e_ignote():
    usati = {CM.dominio(f["indirizzo"]) for f in DATI["fonti"]}
    assert usati <= set(CM.FONTI) and not usati & set(CM.ESCLUSE) and not set(CM.FONTI) & set(CM.ESCLUSE)
    for marca in ("Jenbacher", "Caterpillar", "Cummins", "Viessmann"):
        assert not any(marca.lower() in m["marca"].lower() for m in MODELLI)
    with pytest.raises(SystemExit, match="esempio.invalid"):
        CM.costruisci([{"fonte_url": "https://esempio.invalid/x", "simulabile": True}])


def test_colonne_del_foglio():
    campi = json.loads((FASE13 / "foglio" / "campi.json").read_text(encoding="utf-8"))
    colonne = {c["id"] for t in campi["tabelle"] if t["id"] == "modelli" for c in t["colonne"]}
    assert DATI["colonne"] == CM.COLONNE and set(CM.COLONNE) <= CAMPI
    assert set(CM.COLONNE.values()) <= colonne


# ------------------------------------------------------------------------------------------------ listini
def anni(prima, ora, mesi_ora=11):
    return {"2025": [prima] * 12, "2026": [ora + m if m < mesi_ora else None for m in range(12)]}


def indice(id_, unita, lotti, **k):
    return {"id": id_, "titolo": id_, "unita": unita, "fonte": f"fonte {id_}", "licenza": None, "nota": "", "lotto_predefinito": next(iter(lotti)),
            "dettagli": {}, "lotti": {n: {"nome": nome, "varianti": v} for n, (nome, v) in lotti.items()}, **k}


FASCE = {"F1": anni(150, 200), "F2": anni(140, 190), "F3": anni(120, 170)}
LOTTI = {"1": "Valle d'Aosta, Piemonte", "2": "Provincia di Milano e Provincia di Lodi", "3": "Lombardia escluse la Provincia di Milano e la Provincia di Lodi",
         "4": "Trentino Alto Adige, Friuli Venezia Giulia", "6": "Emilia Romagna", "10": "Provincia di Roma", "11": "Lazio esclusa la Provincia di Roma", "17": "Italia"}
CAMPIONE = {"aggiornato": "2026-12-30", "anni": [2025, 2026], "in_attesa": [], "sezioni": [
    {"id": "elettricita", "titolo": "Energia elettrica", "indici": [
        indice("intercenter-ee19-2026", "€/MWh", {"1": ("Lotto 1 – sanità MT", FASCE), "2": ("Lotto 2 – BT", FASCE)}),
        indice("consip-ee22", "€/MWh", {k: (f"Lotto {k}: {n}", FASCE) for k, n in LOTTI.items()}),
        indice("pun", "€/MWh", {"": ("", {"F1": anni(666, 666), "F2": anni(666, 666), "F3": anni(666, 666)})})]},
    {"id": "gas", "titolo": "Gas", "indici": [
        indice("intercenter-gn22", "€/Smc", {"1": ("Lotto 1", {"Usi termici": anni(0.40, 0.41, 1)}), "2": ("Lotto 2", {"Cogenerazione": anni(0.38, 0.39, 1)})}),
        indice("psv-da-arera", "€/MWh", {"": ("", {"": {"2025": [40.0] * 12, "2026": [50.0] * 11 + [None]}})}, licenza="CC BY-SA 4.0"),
        indice("pfor", "€/MWh", {"": ("", {"": {"2025": [30.0] * 12, "2026": [36.0] * 12}})}, dettagli={"2026-12": {"trimestre": "2026 T4", "provvisorio": True}}),
        indice("ttf", "€/MWh", {"": ("", {"": anni(666, 666)})})]}]}


def listini(dati, **opz):
    codice = "const L=require(process.argv[1]+'/chp_listini.js'),i=JSON.parse(require('fs').readFileSync(0,'utf8'));console.log(JSON.stringify(L.calcola(i.d,i.o)))"
    r = subprocess.run([NODE, "-e", codice, str(SITO)], input=json.dumps({"d": dati, "o": opz}), capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout)


def valori(voci, offerta, campo="PrezzoAcqF"):
    return [v["valore"] for v in voci if v["offerta"] == offerta and v["campo"] == campo]


@con_node
def test_elettricita_unita_e_mesi():
    v = listini(CAMPIONE, regione="Emilia-Romagna")
    # ultimi 12 mesi: dicembre 2025 (150) e gennaio-novembre 2026 (200 … 210)
    assert valori(v, "intercenter-ee19-2026*1") == q([(150 + sum(range(200, 211))) / 12000, (140 + sum(range(190, 201))) / 12000, (120 + sum(range(170, 181))) / 12000], abs=1e-5)
    x = v[0]
    assert (x["campo"], x["fascia"], x["unita"], x["mesi"][0], x["mesi"][-1]) == ("PrezzoAcqF", "F1", "€/kWh", "2025-12", "2026-11")
    assert "30/12/2026" in x["data"] and "perdite di rete" in x["nota"] and "oneri" in x["nota"] and "accise" in x["nota"]
    scelte = {o["offerta"] for o in v if o["predefinita"]}
    assert scelte == {"intercenter-ee19-2026*1", "intercenter-gn22"}


@con_node
def test_media_pesata_sui_consumi():
    mf = [[0, 0, 0] for _ in range(12)]
    mf[0], mf[11] = [100, 0, 0], [300, 0, 0]                       # solo gennaio 2026 (200) e dicembre 2025 (150)
    v = listini(CAMPIONE, regione="08", consumi={"mesiFasce": mf, "gas": [1] + [0] * 11})
    assert valori(v, "consip-ee22*6")[0] == q((200 * 100 + 150 * 300) / 400 / 1000)
    assert valori(v, "intercenter-gn22", "PGcald") == [0.41]


@con_node
@pytest.mark.parametrize("regione,provincia,attesi", [
    ("Emilia-Romagna", "", {"6"}), ("Piemonte", "", {"1"}), ("Valle d'Aosta/Vallée d'Aoste", "", {"1"}), ("Friuli-Venezia Giulia", "", {"4"}), ("Trentino-Alto Adige/Südtirol", "", {"4"}),
    ("Lombardia", "", {"2", "3"}), ("Lombardia", "MI", {"2"}), ("Lombardia", "Brescia", {"3"}), ("Lazio", "Roma", {"10"}), ("12", "Latina", {"11"}), ("", "", set())])
def test_lotti_consip(regione, provincia, attesi):
    v = listini(CAMPIONE, regione=regione, provincia=provincia)
    assert {x["offerta"].split("*")[1] for x in v if x["offerta"].startswith("consip")} == attesi
    assert ("intercenter" in " ".join(x["offerta"] for x in v)) == (regione == "Emilia-Romagna")


@con_node
def test_gas_conversione_e_licenza():
    v = listini(CAMPIONE, regione="Toscana")
    psv = [x for x in v if x["offerta"] == "psv-da-arera"]
    assert [x["campo"] for x in psv] == ["PGcald", "PGchp"] and all(x["predefinita"] and x["licenza"] == "CC BY-SA 4.0" and x["unita"] == "€/Sm³" for x in psv)
    assert psv[0]["valore"] == q((40 + 50 * 11) / 12 * 0.03852 / 3.6, abs=5e-5)
    assert "potere calorifico superiore" in psv[0]["nota"] and "margine" in psv[0]["nota"]
    assert "provvisori" in next(x for x in v if x["offerta"] == "pfor")["nota"]
    v = listini(CAMPIONE, regione="Emilia-Romagna")
    assert valori(v, "intercenter-gn22", "PGchp") == q([(0.38 * 11 + 0.39) / 12], abs=1e-4)
    impresa = listini(CAMPIONE, regione="Emilia-Romagna", tipoSoggetto="impresa")
    assert next(x for x in impresa if x["predefinita"] and x["campo"] == "PGcald")["offerta"] == "psv-da-arera"
    assert all("pubbliche amministrazioni" in x["nota"] for x in impresa if x["offerta"].startswith(("consip", "intercenter")))


@con_node
def test_mai_borse_ne_numeri_inventati():
    v = listini(CAMPIONE, regione="Emilia-Romagna")
    assert not any(x["offerta"].split("*")[0] in ("pun", "ttf") or (x["valore"] or 0) > 0.6 for x in v)
    solo = {**CAMPIONE, "sezioni": [{"id": "elettricita", "indici": [{**indice("consip-ee23", "€/MWh (spread)", {"6": ("Lotto 6: Emilia Romagna", FASCE)})}]}]}
    s = listini(solo, regione="Emilia-Romagna")
    assert len(s) == 3 and all(x["valore"] is None and not x["predefinita"] and "a mano" in x["nota"] for x in s)
    altra = {**CAMPIONE, "sezioni": [{"id": "gas", "indici": [indice("psv-da-arera", "€/GJ", {"": ("", {"": anni(10, 10)})})]}]}
    assert listini(altra) == []                                             # unità inattesa: nessun valore
    futuro = {**CAMPIONE, "aggiornato": "2026-06-15"}
    assert max(m for x in listini(futuro, regione="Toscana") for m in x["mesi"]) <= "2026-06"


def test_id_del_worker_riconosciuti():
    """Gli id scritti da prezzi_pubblici.py per i listini di oggi rientrano fra quelli ammessi, e niente borse."""
    js = (SITO / "chp_listini.js").read_text(encoding="utf-8")
    ammessi = [re.compile(x) for x in re.findall(r"id: /(.+?)/,", js)]
    assert len(ammessi) == 5
    cartella = RADICE / "fase6-mercati" / "convenzioni"
    ids = [x["id"] for x in tomllib.loads((cartella / "fonti" / "listini.toml").read_text(encoding="utf-8"))["listino"]]
    for f in cartella.glob("*.toml"):
        t = tomllib.loads(f.read_text(encoding="utf-8"))
        if t.get("listino"):
            ids.append(t["convenzione"]["id"])
    for i in [*ids, "psv-da-arera", "pfor"]:
        assert any(r.search(i) for r in ammessi), i
    assert not any(r.search(i) for r in ammessi for i in ("pun", "PUN_FASCE", "ttf", "psv", "PSV_GME", "zonale", "igi"))


@con_node
@pytest.mark.skipif(not (SITO / "dati" / "prezzi" / "indici.json").exists(), reason="il file vero dei prezzi lo scrive il worker sul server")
def test_file_vero():
    v = listini(json.loads((SITO / "dati" / "prezzi" / "indici.json").read_text(encoding="utf-8")), regione="Emilia-Romagna")
    assert {"PrezzoAcqF", "PGcald", "PGchp"} <= {x["campo"] for x in v}
    assert all(0.02 < x["valore"] < 1 if x["unita"] == "€/kWh" else 0.05 < x["valore"] < 3 for x in v if x["valore"] is not None)


# ------------------------------------------------------------------------------------------------ esempi
def test_esempi_inventati_e_rifatti_uguali():
    file = ES.costruisci()
    assert {p.name for p in ES.ESEMPI.glob("chp_*.csv")} == set(file)
    for nome, righe in file.items():
        testo = (ES.ESEMPI / nome).read_text(encoding="utf-8")
        assert testo == "\n".join(righe) + "\n", f"{nome}: rilanciare esempi.py"
        assert "dati_inventati" in nome and testo.startswith("# DATI INVENTATI") and len(testo.encode()) < 200_000


@con_node
def test_esempi_letti_e_coerenti():
    codice = r"""
    const S = process.argv[1] + "/", fs = require("fs"), t = (n) => fs.readFileSync(`${S}esempi/chp_${n}_dati_inventati.csv`, "utf8");
    const C = require(S + "chp_consumi.js"), e = C.leggiElettrico(t("curva_quartidora")), b = C.leggiMesiFasce(t("bollette_mensili")), g = C.leggiGas(t("gas_giornaliero"));
    (async () => {
      const G = fs.existsSync(S + "gme_utente.js") ? require(S + "gme_utente.js") : null, p = G && await G.leggi(t("prezzi_orari")), pg = G && await G.leggi(t("prezzi_gas"));
      const breve = (x) => x && { tipo: x.tipo, anno: x.anno, copertura: x.copertura, avvisi: x.avvisi, max: Math.max(...x.serie.filter((v) => v !== null)) };
      console.log(JSON.stringify({ e: { ...e, ore: null, max: Math.max(...e.ore.slice(0, 8760)), min: Math.min(...e.ore.slice(0, 8760)) }, b, g: { ...g, giorni: null }, p: breve(p), pg: breve(pg) }));
    })();"""
    r = subprocess.run([NODE, "-e", codice, str(SITO)], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-1500:]
    d = json.loads(r.stdout)
    assert (d["e"]["formato"], d["e"]["anno"], d["e"]["passoMinuti"], d["e"]["copertura"], d["e"]["avvisi"]) == ("portale", 2025, 15, 1, [])
    assert 300 < d["e"]["min"] and 600 < d["e"]["max"] < 1200                 # kW: carico di base adatto a 300-600 kWe
    for a, b in zip(d["e"]["mesiFasce"], d["b"]["mesiFasce"]):
        assert a == q(b, rel=0.005)                                           # a marzo e ottobre pesa l'ora del cambio
    assert d["b"]["completo"] and d["b"]["anno"] == 2025
    assert d["g"]["tipo"] == "giornaliero" and d["g"]["copertura"] == 1 and d["g"]["mesi"] == d["b"]["gas"]
    if d["p"]:
        assert (d["p"]["tipo"], d["p"]["anno"], d["p"]["copertura"], d["p"]["avvisi"]) == ("elettricita", 2025, 1, [])
        assert (d["pg"]["tipo"], d["pg"]["anno"], d["pg"]["copertura"], d["pg"]["avvisi"]) == ("gas", 2025, 1, [])
