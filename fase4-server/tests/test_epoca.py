"""Rotta /api/edifici/epoca e sezioni del report delle pagine di Edifici (31/12/2026)."""
from __future__ import annotations

import io
import sqlite3

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from servizio import epoca as EP, report as R
from servizio.report_servizi import TIPI


@pytest.fixture()
def client(tmp_path, monkeypatch):
    shapely = pytest.importorskip("shapely")
    f = tmp_path / "epoca.sqlite"
    con = sqlite3.connect(f)
    con.execute(f"CREATE TABLE sezioni (id INTEGER PRIMARY KEY, sez TEXT, {', '.join(c + ' INTEGER' for c in EP.CLASSI)}, geom BLOB)")
    con.execute("CREATE VIRTUAL TABLE indice USING rtree(id, x0, x1, y0, y1)")
    # la seconda è un triangolo: il suo riquadro contiene anche punti che non le appartengono
    for i, (g, n) in enumerate([(shapely.box(12.50, 44.00, 12.60, 44.10), [0, 0, 5, 40, 12, 3, 0, 0, 0]), (shapely.Polygon([(12.60, 44.00), (12.70, 44.00), (12.60, 44.10)]), [0] * 9)], 1):
        con.execute(f"INSERT INTO sezioni VALUES ({', '.join('?' * 12)})", (i, f"099014000000{i}", *n, shapely.to_wkb(g)))
        x0, y0, x1, y1 = g.bounds
        con.execute("INSERT INTO indice VALUES (?, ?, ?, ?, ?)", (i, x0, x1, y0, y1))
    con.commit()
    con.close()
    monkeypatch.setenv("EPOCA_SEZIONI", str(f))
    app = FastAPI()
    app.include_router(EP.router)
    return TestClient(app)


def test_epoca(client):
    r = client.get("/api/edifici/epoca", params={"lat": 44.05, "lon": 12.55}).json()
    assert r["probabile"] == "E11" and r["edifici"] == 60 and r["quota"] == pytest.approx(0.667) and "da confermare" in r["nota"] and "CC BY 4.0" in r["fonte"]
    assert sum(c["edifici"] for c in r["classi"]) == 60 and [c["id"] for c in r["classi"]] == list(EP.CLASSI)
    v = client.get("/api/edifici/epoca", params={"lat": 44.02, "lon": 12.62}).json()
    assert v["probabile"] is None and v["edifici"] == 0                       # sezione senza edifici residenziali
    assert client.get("/api/edifici/epoca", params={"lat": 44.09, "lon": 12.69}).status_code == 404      # nel riquadro, fuori dal triangolo
    assert client.get("/api/edifici/epoca", params={"lat": 60, "lon": 12}).status_code == 422


def test_senza_archivio(client, monkeypatch, tmp_path):
    monkeypatch.setenv("EPOCA_SEZIONI", str(tmp_path / "manca.sqlite"))
    r = client.get("/api/edifici/epoca", params={"lat": 44.05, "lon": 12.55})
    assert r.status_code == 503 and "a mano" in r.json()["detail"]


def test_sezioni_del_report():
    d = {"titolo": "Fabbisogno di energia", "edificio": {"id": "1", "nome": "Edificio 1"}, "sezioni_edificio": [
        {"titolo": "Da dove esce il calore", "intestazioni": ["Parte", "W/K"], "righe": [["Pareti", "1.929"], ["Tetto"]], "testi": ["Una nota."]},
        {"titolo": "Vietata", "intestazioni": ["PUN", "x"], "righe": [["1", "2"]]}, "non un dizionario", {"titolo": "Solo testo", "testi": ["Stima, non un calcolo secondo norma."]}]}
    doc = TIPI["edificio"](d, formato="pdf")
    assert [s.titolo for s in doc.sezioni if s.titolo in ("Da dove esce il calore", "Vietata", "Solo testo")] == ["Da dove esce il calore", "Solo testo"]
    pypdf = pytest.importorskip("pypdf")
    r = R.genera(doc, "pdf")
    t = " ".join(p.extract_text() for p in pypdf.PdfReader(io.BytesIO(r[0] if isinstance(r, tuple) else r)).pages)
    assert "Pareti" in t and "1.929" in t and "Stima, non un calcolo secondo norma." in t
