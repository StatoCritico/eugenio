"""Pagina (JavaScript, con Node) = gemello Python sui sei casi sintetici; bilanci chiusi in ogni ora."""
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

FASE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(FASE), str(FASE / "casi")]
import genera  # noqa: E402
from fv import calcolo, motore  # noqa: E402

SITO = FASE.parent / "fase5-sito" / "sito"
NODE = shutil.which("node")
CASI = sorted(p.stem for p in (FASE / "casi").glob("[0-9]_*.json"))
TOL = 1e-9


def lista(x):
    return None if x is None else [None if math.isnan(y) else y for y in np.asarray(x, float).tolist()]


def pagina(caso, tmp_path):
    ing = {"valori": caso["valori"], "serie": {k: lista(v) for k, v in genera.leggi_serie(caso["serie"]).items() if v is not None}, "indici": genera.ORE_PROVA}
    f = tmp_path / "ingressi.json"
    f.write_text(json.dumps(ing), encoding="utf-8")
    r = subprocess.run([NODE, str(FASE / "tests" / "esegui.js"), str(SITO), str(f)], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def uguali(a, b, dove, tol=TOL):
    if b is None or a is None:
        assert a is None and b is None, f"{dove}: {a} e {b}"
    elif isinstance(b, (list, tuple)):
        assert len(a) == len(b), dove
        for i, (x, y) in enumerate(zip(a, b)):
            uguali(x, y, f"{dove}[{i}]", tol)
    else:
        assert abs(a - b) <= max(tol * max(abs(a), abs(b)), 1e-7), f"{dove}: {a} e {b}"


@pytest.mark.parametrize("nome", CASI)
def test_python_come_i_valori_scritti(nome):
    """I risultati nei file sono quelli del codice di oggi (se cambia una formula si rigenerano con casi/genera.py)."""
    caso = json.loads((FASE / "casi" / f"{nome}.json").read_text(encoding="utf-8"))
    a, b = genera.attesi(caso["valori"], caso["serie"]), caso["attesi"]

    def confronta(x, y, dove):
        if isinstance(y, dict):
            assert set(x) == set(y), dove
            for k in y:
                confronta(x[k], y[k], f"{dove}.{k}")
        elif isinstance(y, list) and y and isinstance(y[0], dict):
            for i, (p, q) in enumerate(zip(x, y)):
                confronta(p, q, f"{dove}[{i}]")
        else:
            uguali(x, y, dove, 1e-8)
    confronta(a, b, nome)


@pytest.mark.skipif(not NODE, reason="Node non disponibile")
@pytest.mark.parametrize("nome", CASI)
def test_pagina_uguale_a_python(nome, tmp_path):
    caso = json.loads((FASE / "casi" / f"{nome}.json").read_text(encoding="utf-8"))
    p, a = pagina(caso, tmp_path), caso["attesi"]
    r, c = p["r"], p["c"]
    assert p["chiusura"] < 1e-9 and p["minimo"] > -1e-9
    for k, y in a["anno"].items():
        uguali(r["anno"][k], y, f"anno.{k}")
    for k, y in a["mesi"].items():
        uguali([m[k] for m in r["mesi"]], y, f"mesi.{k}")
    for k in ("produzione", "consumo", "autoconsumo", "immissione", "prelievo", "soc"):
        uguali(r["ore"][k], a["ore"][k], f"ore.{k}")
    for k, y in a["economia"].items():
        uguali(r["economia"][k], y, f"economia.{k}", 1e-8)
    uguali(r["obbligo"]["potenza_minima"], a["potenza_minima"], "potenza_minima")
    for i, y in enumerate(a["terzo"] or []):
        for k in y:
            uguali(r["terzo"]["ipotesi"][i][k], y[k], f"terzo[{i}].{k}", 1e-8)
    for n in ("taglie", "dc_ac", "capacita"):
        for i, y in enumerate(a[n]):
            for k in y:
                if k == "da_batteria" and n != "capacita":
                    continue
                uguali(c[n][i][k], y[k], f"{n}[{i}].{k}", 1e-8)
    uguali(c["batteria"]["capacita_suggerita"], a["capacita_suggerita"], "capacita_suggerita")
    for k in (a["batteria"] or {}):
        uguali(c["batteria"][k], a["batteria"][k], f"batteria.{k}", 1e-7)
    uguali([[s["van_basso"], s["van_alto"]] for s in c["sensibilita"]], a["sensibilita"], "sensibilita", 1e-8)
    uguali([s["van"] for s in c["scenari"]], a["scenari"], "scenari", 1e-8)
    # le voci di ogni anno danno il flusso
    for v, f in zip(r["economia"]["voci"], r["economia"]["flussi"][1:]):
        s = sum(v[k] for k in ("risparmio", "vendita", "incentivo", "valorizzazione", "detrazione", "altri_benefici", "costi", "sostituzioni", "fine_vita", "imposte", "rata"))
        assert abs(s - f) < 1e-6


def test_casi_coprono_le_modalita():
    v = [json.loads((FASE / "casi" / f"{n}.json").read_text(encoding="utf-8"))["valori"] for n in CASI]
    assert {x.get("scenario", "rid") for x in v} == {"rid", "mercato", "cer", "ferx", "ssp"}
    assert {x.get("modo_consumi", "annuo") for x in v} == {"annuo", "mensili_fasce", "curva"}
    assert {x.get("riferimento_orario_meteo") for x in v} >= {"utc", "solare"} and {x.get("accoppiamento", "ac") for x in v} == {"ac", "dc"}


def test_calendario():
    c = motore.Calendario(2026, festivi=["pasquetta", "10-04", "12-25"])
    ore = lambda m, g, h: int(np.flatnonzero((c.mese == m - 1) & (c.ora == h))[g - 1])       # noqa: E731
    assert c.fascia[ore(4, 6, 12)] == 2                      # lunedì di Pasqua 2026
    assert c.fascia[ore(10, 4, 12)] == 2 and motore.Calendario(2024, festivi=["10-04"]).fascia[ore(10, 4, 12)] == 0     # dal 2026
    assert c.fisiche.sum() == 8760 and c.fisiche[ore(3, 29, 2)] == 0 and c.fisiche[ore(10, 25, 2)] == 2
    assert [motore.pasquetta(a).isoformat() for a in (2025, 2026, 2027, 2028)] == ["2025-04-21", "2026-04-06", "2027-03-29", "2028-04-17"]
    s = motore.Calendario(2025)
    assert [int((s.fascia[24 * 5:24 * 12] == f).sum()) for f in range(3)] == [55, 41, 72]                              # settimana senza feste


def test_corrispettivi_e_prezzo_minimo():
    """Scaglioni del DM 24/12/2014 e prezzo minimo garantito: 1 MW senza incentivi, 100 kW in comunità."""
    prova = ("const A=require(process.argv[1]+'/fv_autoconsumo_calcolo.js');const v={rid_corrispettivo:null};"
             "console.log(JSON.stringify([[3,19,350,1000].map(k=>A.ridCorr(v,k)),[3,18,350].map(A.corrCer),[18,200].map(A.corrSsp)]))")
    r = json.loads(subprocess.run([NODE, "-e", prova, str(SITO)], capture_output=True, text=True, check=True).stdout)
    assert [round(x, 2) for x in r[0]] == [0, 13.3, 221, 611] and r[1] == [0, 15, 345] and r[2] == [30, 210]
    base = json.loads((FASE / "casi" / "1_ospedale_rid.json").read_text(encoding="utf-8"))
    s = genera.leggi_serie(["meteo"])
    val = {**base["valori"], "prezzo_zonale": 20}
    r = calcolo.calcola(val, s, confronti=False)
    imm = r["b"]["e"]["I"] / 1000
    assert abs(r["economia"]["ricavi_1"] - (47.5 * imm - 221)) < 1e-6
    r = calcolo.calcola({**val, "scenario": "cer", "zona_incentivi": "nord", "quota_condivisa": 0.0001}, s, confronti=False)
    assert r["economia"]["ricavi_1"] < 20 * imm                                                                       # oltre 100 kW niente minimo


@pytest.mark.skipif(not NODE, reason="Node non disponibile")
def test_un_solo_numero_in_tutto_il_sito():
    """Pagine 3D, CER e autoconsumo, stesso clima e stesso modulo: entro lo 0,1 % (inverter senza curva né taglio)."""
    prova = """
const S=process.argv[1],E=require(S+'/edifici_calcoli.js'),F=require(S+'/cer_fv_calcolo.js'),M=require(S+'/fv_motore.js');
const c=E.climaSintetico(2025,44,12),gira=(v)=>v.slice(1).concat([v[0]]);
console.log(JSON.stringify([[30,0],[10,90],[90,-90]].map(([i,a])=>[E.producibilita(c,44,12,[{id:1,kwp:1,inclinazione:i,orientamento:a+180,orizzonti:[]}])[0].kwh,
 F.totale(F.produzionePerKwp(c,44,12,{inclinazione:i,orientamento:a+180})),
 M.produzione({lat:44,lon:12,anno:2025,meteo:{ghi:gira(c.ghi),dhi:gira(c.dhi),t:gira(c.t)},campi:[{kwp:1,inclinazione:i,azimut:a}],impianto:{gamma:-0.37,noct:45,dc_ac:0.8,curva_inverter:[[5,100],[100,100]],soglia_avvio:0}}).totale])));"""
    r = json.loads(subprocess.run([NODE, "-e", prova, str(SITO)], capture_output=True, text=True, check=True).stdout)
    for a, b, c in r:
        assert abs(b / a - 1) < .001 and abs(c / a - 1) < .001, (a, b, c)
