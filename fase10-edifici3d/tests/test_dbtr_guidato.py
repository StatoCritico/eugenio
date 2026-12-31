"""Strumento guidato per il DBTR dell'Emilia-Romagna (31/12/2026): riconoscimento degli zip, copertura, comandi, pagina
locale. Tutto sintetico e senza rete; con DBTR_ZIP=<cartella> prova anche gli zip veri."""
from __future__ import annotations

import json
import os
import sqlite3
import struct
import sys
import threading
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "strumenti" / "dbtr_guidato"))
import dbtr_guidato as G  # noqa: E402

X, Y = 700000, 4900000


@pytest.fixture
def griglia(tmp_path):
    f = tmp_path / "griglia.json"
    f.write_text(json.dumps({"limite_km2": 653, "richieste_giorno": 2, "comuni": [["037006", "Bologna"], ["099030", "Montecopiolo"]],
                             "fogli": {"220": {"km2": 590, "uvl": 2000, "senza_altezza": 9, "comuni": [0]},
                                       "267": {"km2": 590, "uvl": 1000, "senza_altezza": 1, "comuni": [1]}},
                             "celle": {"700_4900": ["220", [[0, 10]]], "701_4900": ["220", [[0, 10]]],
                                       "702_4900": ["267", [[1, 10]]]}}), encoding="utf-8")
    return f


def _gpkg(file, punti, srs=7791, strati=("V_UVL_GPG", "V_EDI_GPG")):
    """punti: [(id, x, y)]"""
    c = sqlite3.connect(file)
    c.executescript("CREATE TABLE gpkg_contents (table_name TEXT, srs_id INTEGER);"
                    "CREATE TABLE gpkg_geometry_columns (table_name TEXT, column_name TEXT);")
    for s in strati:
        c.execute("INSERT INTO gpkg_contents VALUES (?, ?)", (s, srs))
        c.execute("INSERT INTO gpkg_geometry_columns VALUES (?, 'geom')", (s,))
    c.execute("CREATE TABLE V_UVL_GPG (geom BLOB, ID_E TEXT, EDI_ID_E TEXT)")
    c.execute("CREATE TABLE V_EDI_GPG (ID_E TEXT, COD_COM TEXT)")
    for i, x, y in punti:
        c.execute("INSERT INTO V_UVL_GPG VALUES (?,?,?)", (b"GP\0\x03" + struct.pack("<i4d", srs, x, x + 5, y, y + 5), f"u{i}", f"e{i}"))
        c.execute("INSERT INTO V_EDI_GPG VALUES (?, 'A944')", (f"e{i}",))
    c.commit()
    c.close()


def _zip(cartella, numero, punti, **k):
    g = cartella / f"{numero}.tmp"
    _gpkg(g, punti, **k)
    dentro = cartella / f"{numero}.interno"
    with zipfile.ZipFile(dentro, "w") as z:
        z.write(g, "../../estraz_procons.gpkg")                  # percorso ostile: conta solo il nome del file
    f = cartella / f"downloadDBTR_{numero}.zip"
    with zipfile.ZipFile(f, "w") as z:
        z.write(dentro, "dati_dbtr.zip")
    g.unlink()
    dentro.unlink()
    return f


@pytest.fixture
def lav(tmp_path, griglia):
    (tmp_path / "dl").mkdir()
    return G.Lavoro(tmp_path / "arch", [tmp_path / "dl"], griglia)


def _punti(cella, da, a):
    return [(f"{cella}_{n}", X + cella * 1000 + 100 + 5 * n, Y + 100) for n in range(da, a)]


def test_estrazione_intera_stato_comandi_e_ripresa(tmp_path, lav, griglia):
    f = _zip(tmp_path / "dl", 1, _punti(0, 0, 10) + _punti(1, 0, 10))
    assert lav.controlla() == []                                 # primo giro: il file potrebbe essere ancora in scarico
    assert len(lav.controlla()) == 1 and f.exists()
    a = lav.avanzamento()
    assert [c["stato"] for c in a["comuni"]] == ["fatto", "mancante"]
    assert a["fogli"][0]["foglio"] == "267" and a["zip"][0]["fogli"] == ["220"]
    t = (tmp_path / "arch" / "comandi_prepara.txt").read_text(encoding="utf-8")
    assert "--codici A944 --istat 037006" in t and "--comune bologna" in t and "montecopiolo" not in t
    assert (tmp_path / "arch" / "estrazioni" / "1_foglio-220" / "estraz_procons.gpkg").exists()
    assert not list((tmp_path / "arch").glob("_in_arrivo_*"))
    dopo = G.Lavoro(tmp_path / "arch", [tmp_path / "dl"], griglia)
    assert dopo.controlla(subito=True) == [] and dopo.avanzamento()["comuni"][0]["stato"] == "fatto"


def test_parziale_e_celle_a_meta_unite_senza_contare_i_doppioni(tmp_path, lav):
    _zip(tmp_path / "dl", 1, _punti(0, 0, 10) + _punti(1, 0, 5))
    lav.controlla(subito=True)
    assert lav.avanzamento()["comuni"][0]["stato"] == "parziale"
    _zip(tmp_path / "dl", 2, _punti(1, 0, 5) + _punti(2, 0, 1))  # gli stessi cinque edifici: non aggiungono nulla
    lav.controlla(subito=True)
    assert lav.avanzamento()["comuni"][0]["quota"] == 0.75
    _zip(tmp_path / "dl", 3, _punti(1, 5, 10) + _punti(2, 0, 2))
    lav.controlla(subito=True)
    assert lav.avanzamento()["comuni"][0]["stato"] == "fatto"


def test_foglio_troncato_si_vede_e_vale_solo_per_i_fogli_chiesti(tmp_path, lav):
    _zip(tmp_path / "dl", 1, _punti(0, 0, 10) + _punti(1, 0, 3))
    lav.controlla(subito=True)
    assert "avviso" not in lav.avanzamento()["zip"][0]            # mai chiesto come foglio: è un'estrazione per area
    lav.segna_inviata("220")
    z = lav.avanzamento()["zip"][0]
    assert z["foglio"] == "220" and z["quota"] == 0.65 and "troncato" in z["avviso"]
    _zip(tmp_path / "dl", 2, _punti(0, 0, 10) + _punti(1, 0, 10))
    lav.controlla(subito=True)
    a = lav.avanzamento()
    assert a["zip"][0]["quota"] == 1.0 and "avviso" not in a["zip"][0]
    assert next(f for f in a["fogli"] if f["foglio"] == "220")["stato"] == "fatto"


def test_ordine_dei_fogli(tmp_path):
    f = G.Lavoro(tmp_path / "a", []).avanzamento()["fogli"]
    assert f[0]["foglio"] == "267" and [x["priorita"] for x in f] == sorted(x["priorita"] for x in f)
    primi = {c for x in f if x["priorita"] <= 2 for c in x["comuni"]}
    assert {"Montecopiolo", "Sassofeltrio", "Verucchio", "Bettola", "Goro", "Nonantola"} <= primi


def test_zip_sbagliati(tmp_path, lav):
    d = tmp_path / "dl"
    (d / "downloadDBTR_9.zip").write_bytes(b"PK\x03\x04 tronco")
    _zip(d, 8, _punti(0, 0, 3), strati=("V_UVL_GPG",))
    _zip(d, 7, _punti(0, 0, 3), srs=3003)
    lav.controlla(subito=True)
    p = {z["file"]: z["problema"] for z in lav.avanzamento()["zip"]}
    assert "rovinato" in p["downloadDBTR_9.zip"] and "EDI_GPG" in p["downloadDBTR_8.zip"] and "7791" in p["downloadDBTR_7.zip"]


def test_shapefile(tmp_path):
    def dbf(nome, campi, righe):
        testa = b"".join(c.encode().ljust(11, b"\0") + b"C" + b"\0" * 4 + bytes([10]) + b"\0" * 15 for c in campi)
        b = struct.pack("<4sIHH20x", b"\x03\0\0\0", len(righe), 33 + len(testa), 1 + 10 * len(campi)) + testa + b"\r"
        (tmp_path / nome).write_bytes(b + b"".join(b" " + b"".join(v.encode().ljust(10) for v in r) for r in righe))
    dbf("V_UVL_GPG.dbf", ("ID_E", "EDI_ID_E"), [("u1", "e1"), ("u2", "e1")])
    dbf("V_EDI_GPG.dbf", ("ID_E", "COD_COM"), [("e1", "D458")])
    (tmp_path / "V_EDI_GPG.shp").write_bytes(b"")
    rec = b"".join(struct.pack(">ii", n, 18) + struct.pack("<i4d", 5, X, Y, X + 10, Y + 10) for n in (1, 2))
    (tmp_path / "V_UVL_GPG.shp").write_bytes(b"\0" * 100 + rec)
    r = G.leggi_cartella(tmp_path)
    assert r["celle"] == {"700_4900": 2} and r["codici"] == {"700_4900": {"D458": 2}}


def test_dati_del_repository():
    d = json.loads((G.QUI / "dati" / "griglia_er.json").read_text(encoding="utf-8"))
    assert len(d["comuni"]) == 330 and len(d["fogli"]) == 57
    assert max(f["km2"] for f in d["fogli"].values()) < d["limite_km2"] == 653
    assert {i for f in d["fogli"].values() for i in f["comuni"]} == set(range(330))      # nessun comune resta fuori


def test_pagina_locale_e_invii(lav, monkeypatch):
    srv = {}
    vero = G.ThreadingHTTPServer

    class S(vero):
        def __init__(self, *a):
            super().__init__(*a)
            srv["s"] = self
    monkeypatch.setattr(G, "ThreadingHTTPServer", S)
    t = threading.Thread(target=G.servi, args=(lav, 0, False), daemon=True)
    t.start()
    while "s" not in srv:
        pass
    u = f"http://127.0.0.1:{srv['s'].server_port}"
    ap = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    testo = ap.open(u + "/").read().decode()
    gettone = testo.split('const G="')[1].split('"')[0]

    def post(tok):
        return ap.open(urllib.request.Request(u + "/inviata", b'{"foglio":"267"}', {"X-Gettone": tok}))
    with pytest.raises(urllib.error.HTTPError):
        post("altro")
    assert post(gettone).status == 200
    s = json.loads(ap.open(u + "/stato").read())
    assert s["oggi"] == 1 and next(f for f in s["fogli"] if f["foglio"] == "267")["inviate"] == 1
    with pytest.raises(urllib.error.HTTPError):
        ap.open(urllib.request.Request(u + "/stato", headers={"Host": "altrove.example"}))
    srv["s"].shutdown()


@pytest.mark.skipif(not os.environ.get("DBTR_ZIP"), reason="zip veri non indicati")
def test_zip_veri(tmp_path):
    lav = G.Lavoro(tmp_path / "a", [Path(os.environ["DBTR_ZIP"])])
    lav.controlla(subito=True)
    c = {x["nome"]: x["stato"] for x in lav.avanzamento()["comuni"]}
    assert c["Forlì"] == c["Riccione"] == "fatto" and c["San Lazzaro di Savena"] == "parziale"
