"""Foglio Excel di «Calcolo FV in autoconsumo»: disposizione, formule, grafici, riservatezza e uguaglianza con la pagina.

    pytest tests/test_foglio.py                          prove veloci sul file pubblico
    FV_FOGLIO_CASI=1 pytest tests/test_foglio.py         anche i sei casi ricalcolati con LibreOffice (circa un minuto l'uno)
    FV_ORIGINALE=/percorso/pv_v2.xlsx pytest …           anche confronto con l'originale di Paolo e ricerca dei suoi dati (solo in locale)
"""
import json
import math
import os
import re
import shutil
import sys
import zipfile
from pathlib import Path

import pytest

FASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FASE / "foglio"))
import analisi  # noqa: E402
import confronta  # noqa: E402
import dati  # noqa: E402
import genera_foglio  # noqa: E402
import pv  # noqa: E402
import ricalcola  # noqa: E402
import riservatezza  # noqa: E402
from xl import lettera, numero, rif  # noqa: E402

FILE = genera_foglio.PUBBLICO
CAMPI = json.loads(genera_foglio.CAMPI.read_text("utf-8"))
ORIGINALE = os.environ.get("FV_ORIGINALE")
OSS = json.loads((pv.OSSATURA / "pv.json").read_text("utf-8"))


@pytest.fixture(scope="module")
def z():
    return {n: d.decode("utf-8") for n, d in ((n, zipfile.ZipFile(FILE).read(n)) for n in zipfile.ZipFile(FILE).namelist())}


@pytest.fixture(scope="module")
def cartella():
    e = genera_foglio.esempio
    return genera_foglio.cartella({**e.VALORI, "c_fonte_meteo": e.FONTE_METEO}, e.serie(), e.TESTO)


def test_il_file_pubblico_e_quello_del_generatore(cartella, z, tmp_path):
    cartella.salva(tmp_path / "x.xlsx")
    n = zipfile.ZipFile(tmp_path / "x.xlsx")
    pulito = lambda x: re.sub(r' t="(?:str|b)"(?=><f)', "", re.sub(r"(<f[^>]*?(?:/>|>[^<]*</f>))<v>[^<]*</v>", r"\1", x))
    assert set(n.namelist()) == set(z)
    for k in z:
        a, b = pulito(z[k]), pulito(n.read(k).decode("utf-8"))
        if a != b:                                   # niente confronto di pytest su 60 MB di testo
            i = next((i for i, (p, q) in enumerate(zip(a, b)) if p != q), 0)
            pytest.fail(f"{k}: {a[i - 80:i + 80]} / {b[i - 80:i + 80]}")


def test_fogli_e_celle_di_dati(z):
    assert re.findall(r'<sheet name="([^"]+)"', z["xl/workbook.xml"]) == ["Dati", "PV", "Analisi", "Guida"]
    d = z["xl/worksheets/sheet1.xml"]
    celle = dict(re.findall(r'<c r="([A-Z]+\d+)"([^>]*?/?)>', d))
    con_formula = set(re.findall(r'<c r="([A-Z]+\d+)"[^>/]*><f', d))
    nomi = dict(re.findall(r'<definedName name="([^"]+)"[^>]*>([^<]*)<', z["xl/workbook.xml"]))
    for c in CAMPI["campi"] + CAMPI["controllo"]:
        a, b = (c["cella"].split(":") + [c["cella"]])[:2]
        (r1, k1), (r2, k2) = rif(a), rif(b)
        for r in range(r1, r2 + 1):
            for k in range(k1, k2 + 1):
                assert f"{lettera(k)}{r}" in celle and f"{lettera(k)}{r}" not in con_formula, c["id"]
        assert nomi[c["nome_excel"]].replace("$", "") == "Dati!" + c["cella"]
    assert 'summaryBelow="0"' in d and d.count('outlineLevel="2"') > 200 and re.search(r'<row r="1001"[^>]*hidden="1"[^>]*outlineLevel="1"', d)


def test_niente_formule_volatili_ne_riferimenti_persi(cartella, z):
    for f in cartella.fogli:
        for c, x in f.formule():
            assert not re.search(r"\b(RAND|INDIRECT|OFFSET|NOW|TODAY|RANDBETWEEN|LET|LAMBDA|XLOOKUP|FILTER)\(|#REF!", x), f"{f.nome}!{c}: {x}"
    assert "#REF!" not in z["xl/workbook.xml"]
    noti = {n for n, _, _ in cartella.nomi}
    for f in cartella.fogli:
        for c, x in f.formule():
            assert set(re.findall(r"\b[adc]_[a-z]\w*", x)) <= noti, f"{f.nome}!{c}"


def test_celle_pv_da_inserire_sono_collegamenti(cartella):
    P = next(f for f in cartella.fogli if f.nome == "PV")
    F = dict(P.formule())
    for c in CAMPI["campi"]:
        for z_ in filter(None, (c["celle_pv"] or "").replace(" ", "").split(",")):
            a, b = (z_.split(":") + [z_])[:2]
            (r1, k1), (r2, k2) = rif(a), rif(b)
            for r in range(r1, min(r2, r1 + 40) + 1):
                for k in range(k1, k2 + 1):
                    n = f"{lettera(k)}{r}"
                    if r > 4 and k >= 20:
                        assert P.celle[r][k][1] in ("f", "s"), n
                    else:
                        assert n in F and not re.fullmatch(r"[\d.]+", F[n]), n


def test_pv_ha_celle_stili_e_grafici_dell_originale(cartella, z):
    P = next(f for f in cartella.fogli if f.nome == "PV")
    for c, v in OSS["celle"].items():
        assert P.stile(c) == v[0], c
        if len(v) > 1 and v[1] == "n":
            r, k = rif(c)
            assert P.celle[r][k][2] == v[2], c
    x = z["xl/worksheets/sheet2.xml"]
    assert OSS["colonne"] in x and OSS["interruzioni"] in x and re.findall(r'mergeCell ref="([^"]+)"', x) == OSS["unioni"]
    assert len(re.findall("<xdr:twoCellAnchor", z["xl/drawings/drawing2.xml"])) == 23
    assert z["xl/drawings/drawing2.xml"] == (pv.OSSATURA / "disegno_pv.xml").read_text("utf-8")


def test_ricalcolo_salvato_senza_errori_e_grafici_senza_dati(z):
    v = ricalcola.valori(FILE)
    assert ricalcola.errori(v) == []
    assert isinstance(v["Dati"][(355, 5)], float) and v["Dati"][(355, 5)] > 0
    for k, x in z.items():
        if k.startswith("xl/charts/"):
            assert "Cache>" not in x, k


def test_fonte_in_ogni_foglio_e_sotto_ogni_grafico(z):
    for i in (1, 2, 3, 4):
        assert "eugenio.statocritico.it" in re.search(r"<oddFooter>.*?</oddFooter>", z[f"xl/worksheets/sheet{i}.xml"])[0]
    assert z["xl/worksheets/sheet3.xml"].count("(CC BY 4.0)</t>") == len(re.findall("<xdr:twoCellAnchor", z["xl/drawings/drawing3.xml"])) > 8


def test_nessun_prezzo_di_mercato_di_partenza():
    for c in CAMPI["campi"]:
        if c["id"] in {"prezzo_zonale", "prezzi_zonali_mf", "pun", "pun_mf", "prezzo_mercato_f1", "prezzo_mercato_f2", "prezzo_mercato_f3"}:
            p = c["predefinito"]
            assert p is None or all(x is None for r in p for x in r), c["id"]


@pytest.mark.skipif(not ORIGINALE, reason="serve l'originale di Paolo (solo in locale)")
def test_struttura_uguale_all_originale():
    a = zipfile.ZipFile(ORIGINALE).read("xl/worksheets/sheet1.xml").decode()
    b = zipfile.ZipFile(FILE).read("xl/worksheets/sheet2.xml").decode()
    ca, cb = (dict(re.findall(r'<c r="([A-Z]+\d+)" s="(\d+)"', x)) for x in (a, b))
    in_piu = {f"D{r}" for r in range(93, 104)} | {"O240", "O241", "O242"}
    assert set(cb) - set(ca) == in_piu and set(ca) - set(cb) == {"AB8764"}
    assert [c for c in ca if c in cb and ca[c] != cb[c]] == []
    assert re.search("<cols>.*?</cols>", a)[0] == re.search("<cols>.*?</cols>", b)[0]


@pytest.mark.skipif(not ORIGINALE, reason="serve l'originale di Paolo (solo in locale)")
def test_nessun_dato_riservato():
    assert riservatezza.prova(ORIGINALE, [FILE, FASE, genera_foglio.CAMPI]) == []


@pytest.mark.skipif(not os.environ.get("FV_FOGLIO_CASI") or not shutil.which("soffice"), reason="ricalcolo lento: FV_FOGLIO_CASI=1")
@pytest.mark.parametrize("nome", sorted(p.stem for p in (FASE / "casi").glob("[0-9]_*.json")))
def test_foglio_come_la_pagina(nome, tmp_path):
    import importlib.util
    s = importlib.util.spec_from_file_location("genera_casi", FASE / "casi" / "genera.py")
    g = importlib.util.module_from_spec(s)
    s.loader.exec_module(g)
    caso = json.loads((FASE / "casi" / f"{nome}.json").read_text("utf-8"))
    serie = {k: [None if math.isnan(y) else float(y) for y in v] for k, v in g.leggi_serie(caso["serie"]).items() if v is not None}
    genera_foglio.cartella(caso["valori"], serie, "").salva(tmp_path / "caso.xlsx")
    f, _ = ricalcola.ricalcola(tmp_path / "caso.xlsx")
    assert ricalcola.errori(ricalcola.valori(f)) == []
    assert [x for x in confronta.confronta(f, confronta.pagina(caso["valori"], serie, tmp_path)) if not x[4]] == []
