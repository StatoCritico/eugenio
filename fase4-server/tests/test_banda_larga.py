"""«Famiglie raggiunte da FTTH (stima)» per comune, AGCOM Broadband Map (18/12/2026, servizio/banda_larga.py).

Campioni:
- tests/campioni/agcom_catalogo_grid20_2026.json: risposta VERA del catalogo ArcGIS della Broadband Map
  (https://geo3.agcom.it/MapET-SFS/rest/services/Grid20_2026?f=json, preso il 18/12/2026): solo nomi di servizi.
- il file per comune è SINTETICO (nomi dei comuni veri, numeri inventati): maps.agcom.it e geo.agcom.it il 18/12/2026 non
  rispondevano (connessione chiusa), quindi il formato vero non si è potuto vedere. PROVA DA RIFARE CON RISPOSTA VERA:
  appena il portale risponde, salvare qui un file per comune vero di poche righe (o la sola struttura con valori sintetici,
  finché la licenza è «da confermare») e adattare ALIAS se servono altri nomi di colonna.
"""
from __future__ import annotations

import datetime as dt
import io
import json
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from servizio import banda_larga as B, config as C, protezione as P

CAMPIONI = Path(__file__).parent / "campioni"

# struttura SINTETICA (da rifare con risposta vera): titoli all'italiana, separatore «;», numeri con il punto delle migliaia
CSV_SINTETICO = (
    "Regione;Provincia;Comune;PRO_COM_T;Famiglie;Famiglie FTTH;% FTTH\n"
    "Emilia-Romagna;Bologna;Bologna;037006;190.000;171.000;90,0\n"
    "Emilia-Romagna;Bologna;Anzola dell'Emilia;037001;5.400;2.700;50,0\n"
    "Piemonte;Torino;None;001168;400;;0\n"
    ";;Totale;;195.800;173.700;88,7\n"
).encode("utf-8")


@pytest.fixture()
def cartella(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "AGCOM_DATI", tmp_path / "agcom")
    monkeypatch.setattr(C, "AGCOM_FTTH_URL", "")
    B._cache.update(mtime=None, dati=None)
    P.limiti.clear()
    return tmp_path / "agcom"


def test_trimestre_della_rilevazione():
    assert B.trimestre_di(dt.date(2026, 1, 8)) == "4Q25"
    assert B.trimestre_di(dt.date(2025, 7, 3)) == "2Q25"
    assert B.trimestre_di(dt.date(2026, 10, 5)) == "3Q26"
    assert B.attribuzione("4Q25") == "Fonte: AGCOM, Broadband Map, 4Q25 – licenza da confermare"


def test_catalogo_vero():
    d = json.loads((CAMPIONI / "agcom_catalogo_grid20_2026.json").read_text())
    date = B.rilevazioni_nel_catalogo({"Grid20_2026": d})
    assert date and all(x.year == 2026 for x in date)
    assert dt.date(2026, 1, 8) in date                         # la rilevazione del rapporto 4Q25
    assert all("_dyn_" not in str(x) for x in date)


def test_lettura_csv_sintetico():
    t = B.leggi_tabella(CSV_SINTETICO, "agcom_ftth_comuni_20260108.csv")
    c = t["comuni"]
    assert c["037006"] == {"f": 171000, "t": 190000, "q": 90.0}
    assert c["037001"]["f"] == 2700
    assert c["001168"] == {"f": 0, "t": 400, "q": 0.0}           # solo la quota: famiglie dalla quota
    assert len(c) == 3                                          # la riga dei totali (senza codice) si salta
    assert t["colonne"]["istat"] == "PRO_COM_T"


def test_lettura_xlsx_con_quota_in_frazione():
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.append(["Broadband Map – rilevazione"])                  # riga di intestazione prima dei titoli
    ws.append(["cod_istat", "comune", "famiglie_totali", "perc_ftth", "data_rilevazione"])
    ws.append([37006, "Bologna", 1000, 0.5, dt.date(2026, 1, 8)])
    b = io.BytesIO()
    wb.save(b)
    t = B.leggi_tabella(b.getvalue(), "x.xlsx")
    assert t["comuni"]["037006"] == {"f": 500, "t": 1000, "q": 50.0}
    assert t["rilevazione"] == dt.date(2026, 1, 8)


def test_file_senza_colonne_note():
    with pytest.raises(ValueError, match="riga dei titoli"):
        B.leggi_tabella(b"a;b\n1;2\n", "x.csv")


def test_costruisci_e_rotta(cartella):
    esito = B.costruisci(CSV_SINTETICO, "agcom_ftth_comuni_20260108.csv")
    assert esito["trimestre"] == "4Q25" and esito["rilevazione"] == "2026-01-08" and esito["n_comuni"] == 3
    assert (cartella / "grezzi" / "agcom_ftth_comuni_20260108.csv").exists()
    app = FastAPI()
    app.include_router(B.router)
    cl = TestClient(app)
    r = cl.get("/api/banda-larga/037006,999999").json()
    assert r["disponibile"] and r["solo_a_video"] and r["licenza"] == "da confermare"
    assert r["attribuzione"] == "Fonte: AGCOM, Broadband Map, 4Q25 – licenza da confermare"
    assert r["nota"] == "copertura tecnica, non abbonamenti attivi"
    assert r["comuni"][0] == {"istat": "037006", "famiglie_ftth": 171000, "famiglie": 190000, "quota_pct": 90.0}
    assert r["comuni"][1] == {"istat": "999999", "presente": False}
    assert cl.get("/api/banda-larga/37006").status_code == 422
    assert cl.get("/api/banda-larga/" + ",".join(["037006"] * 51)).status_code == 422


def test_rotta_senza_archivio(cartella):
    app = FastAPI()
    app.include_router(B.router)
    assert TestClient(app).get("/api/banda-larga/037006").json()["disponibile"] is False


def test_file_incompleto_non_sostituisce(cartella):
    B.costruisci(CSV_SINTETICO, "a_20260108.csv")
    with pytest.raises(RuntimeError, match="incompleto"):
        B.costruisci(b"PRO_COM_T;Famiglie FTTH\n037006;1\n", "b_20260422.csv")
    assert B.archivio()["n_comuni"] == 3


class _Risposta:
    def __init__(self, dati, stato=200):
        self.content, self.status_code = dati, stato

    def json(self):
        return json.loads(self.content)

    def raise_for_status(self):
        pass


class _Client:
    """Catalogo: risposta VERA salvata (2026) e cartella dell'anno prima vuota."""
    def get(self, url, params=None, **kw):
        if url.endswith(f"Grid20_{dt.date.today().year}"):
            return _Risposta((CAMPIONI / "agcom_catalogo_grid20_2026.json").read_bytes())
        return _Risposta(b"", 200)


def test_aggiorna_dall_ingresso_e_avviso(cartella, monkeypatch):
    inviate = []
    from servizio import avvisi
    monkeypatch.setattr(avvisi, "invia", lambda o, t, *a, **k: inviate.append(o) or True)
    (cartella / "ingresso").mkdir(parents=True)
    (cartella / "ingresso" / "ftth_20260108.csv").write_bytes(CSV_SINTETICO)
    esito = B.aggiorna(_Client())
    assert esito["archivio"]["trimestre"] == "4Q25"
    assert not list((cartella / "ingresso").iterdir())         # spostato in grezzi/
    # il catalogo (vero) ha rilevazioni più nuove dell'archivio: una sola email per rilevazione
    if esito["catalogo"] and esito["catalogo"] > "2026-01-08":
        assert len(inviate) == 1
        B.aggiorna(_Client())
        assert len(inviate) == 1


def test_aggiorna_portale_giu(cartella, monkeypatch):
    class Giu:
        def get(self, *a, **k):
            raise ConnectionResetError("Connection reset by peer")
    from servizio import avvisi
    monkeypatch.setattr(avvisi, "invia", lambda *a, **k: pytest.fail("nessuna email se il portale non risponde"))
    esito = B.aggiorna(Giu())
    assert "errore_catalogo" in esito and esito["archivio"] is None
