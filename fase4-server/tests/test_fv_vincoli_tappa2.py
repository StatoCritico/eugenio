"""Prove della tappa 2 della fase 18 sulla catena del server (01/12/2026): analisi → rotta /analisi → /strati → PDF.

- «solo elaborazioni»: lo strato con licenza chiusa del registro di prova (`prova_fiumi`, mostrabile = false) e un vincolo
  paesaggistico non mostrabile che attraversa il terreno non lasciano nessuna geometria nella risposta, nella rotta
  /strati e nella relazione PDF; la parte esclusa entra solo nel retino unico, dentro il terreno;
- licenza CC BY-SA 4.0 della relazione quando l'analisi usa esiti di strati CC BY-SA (alluvioni);
- nota «cartografia ricognitiva, non certificativa» con i collegamenti.
Usa l'ambiente sintetico di test_fv_vincoli.py (nessuna rete).
"""
from __future__ import annotations

import io
import json
import sys
from pathlib import Path

import pytest
import shapely
from shapely.geometry import box, shape

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_fv_vincoli import CORPO, REGISTRO, _testo_pdf, ambiente  # noqa: E402,F401 - fixture importata

import fv_vincoli as FV  # noqa: E402
from fv_vincoli import archivio as FR, avvisi as AV  # noqa: E402
from servizio import fv_vincoli_relazione as RZ  # noqa: E402

# vincolo paesaggistico non mostrabile che attraversa le particelle 140 e 141 (vertici fuori dal terreno, decimali
# riconoscibili) e alluvioni CC BY-SA a ~9 km dal terreno, entro la distanza «vicino» dello strato: trovano qualcosa, quindi
# la relazione è CC BY-SA (D16, decisione di Paolo, 02/12/2026: con il solo esito «nessuna» resterebbe CC BY)
VINCOLO = shapely.Polygon([(12.5031234, 44.0181234), (12.5081234, 44.0181234), (12.5081234, 44.0261234),
                           (12.5031234, 44.0261234)])
VERTICI = sorted({f"{v:.7f}" for x, y in VINCOLO.exterior.coords for v in (x, y)}
                 | {f"{v:.4f}" for v in (12.5115, 12.5120)})                       # FIUME del registro di prova
AGGIUNTE = """
[[strato]]
id = "prova_136"
nome = "Notevole interesse pubblico (prova)"
gruppo = "paesaggio"
effetto = "condiziona"
effetto_prudente = "esclude"
norma = "D.Lgs. 42/2004 art. 136"
vicino_m = 500
fonte = "SITAP (prova)"
licenza = "non dichiarata (SITAP, MiC)"
mostrabile = false
modulo = "strati_prova"

[[strato]]
id = "prova_alluvioni"
nome = "Alluvioni P3 (prova)"
gruppo = "rischi"
effetto = "esclude"
vicino_m = 20000
fonte = "ISPRA (prova)"
licenza = "CC BY-SA 4.0"
attribuzione = "ISPRA, mosaicatura (prova) (CC BY-SA 4.0)"
mostrabile = true
modulo = "strati_prova"
"""


@pytest.fixture()
def catena(ambiente, tmp_path, monkeypatch):
    c, finto, dati = ambiente
    reg = tmp_path / "registro_tappa2.toml"
    reg.write_text(REGISTRO + AGGIUNTE, encoding="utf-8")
    monkeypatch.setattr(FV, "REGISTRO", reg)
    FR.scrivi_archivio(dati / "fv_vincoli" / "prova_136.sqlite", {"id": "prova_136", "mostrabile": "false"},
                       [(VINCOLO, "AREA PANORAMICA (prova)", "art. 136", {})])
    FR.scrivi_archivio(dati / "fv_vincoli" / "prova_alluvioni.sqlite", {"id": "prova_alluvioni", "licenza": "CC BY-SA 4.0"},
                       [(box(12.60, 44.10, 12.61, 44.11), "P3", "alluvione", {})])
    return c, dati


def _geometrie(x, p=""):
    if isinstance(x, dict):
        if isinstance(x.get("type"), str) and "coordinates" in x:
            yield p, x
            return
        for k, v in x.items():
            yield from _geometrie(v, f"{p}.{k}")
    elif isinstance(x, list):
        for i, v in enumerate(x):
            yield from _geometrie(v, f"{p}[{i}]")


@pytest.mark.parametrize("lettura", ["norma", "prudente"])
def test_rotta_analisi_nessuna_geometria_riservata(catena, lettura):
    c, _ = catena
    r = c.post("/api/fv-vincoli/analisi", json={**CORPO, "lettura": lettura})
    assert r.status_code == 200, r.text
    d = r.json()
    testo = r.text
    for v in VERTICI:
        assert v not in testo, v
    t = shape(d["terreno"]).buffer(AV.TOLLERANZA_GRADI)
    geo = list(_geometrie(d))
    assert geo and {p.split(".")[1] for p, _ in geo} <= {"terreno", "utilizzabile", "esclusa", "aree"}
    for p, g in geo:
        assert shape(g).within(t), p
    es = {e["strato"]: e for e in d["esiti"]}
    assert es["prova_136"]["esito"] == "interferenza" and es["prova_fiumi"]["esito"] == "fascia"
    a = d["aree"]
    # lettura prudente: i due strati chiusi escludono → area utile solo come superficie, retino unico
    assert a["prudente"]["terra"]["geometria"] is None and a["prudente"]["terra"]["geometria_riservata"]
    assert a["prudente"]["terra"]["esclusa_geometria"] is not None
    if lettura == "prudente":
        assert d["utilizzabile"] is None and d["esclusa"] is not None
    # rotta /strati: gli strati chiusi non si servono, quello aperto sì
    for sid in ("prova_136", "prova_fiumi"):
        assert c.get("/api/fv-vincoli/strati", params={"id": sid, "bbox": "12.49,44.01,12.52,44.03"}).status_code == 403
    assert c.get("/api/fv-vincoli/strati", params={"id": "prova_alluvioni", "bbox": "12.59,44.09,12.62,44.12"}).status_code == 200
    # /info: nessuna geometria
    assert "coordinates" not in c.get("/api/fv-vincoli/info").text
    # licenze e note nella risposta
    assert d["licenze"]["relazione"] == "CC BY-SA 4.0" and d["licenze"]["area_utile"] == "CC BY-SA 4.0"     # D16
    assert {e["strato"]: e for e in d["esiti"]}["prova_alluvioni"]["esito"] == "vicino"
    assert "non certificativa" in d["note_gruppi"]["paesaggio"]["testo"]
    assert any(cl["url"] == "https://geoportale.regione.emilia-romagna.it/" for cl in d["note_gruppi"]["paesaggio"]["collegamenti"])


def test_relazione_pdf_solo_elaborazioni_e_cc_by_sa(catena, monkeypatch):
    c, _ = catena
    visti = []
    originale = RZ._disegna

    def spia(esito, *a, **k):                       # che cosa arriva alla mappa del PDF
        visti.append(json.loads(json.dumps(esito)))
        return originale(esito, *a, **k)
    monkeypatch.setattr(RZ, "_disegna", spia)
    r = c.post("/api/fv-vincoli/relazione?formato=pdf", json={**CORPO, "lettura": "prudente"})
    assert r.status_code == 200, r.text
    t = " ".join(_testo_pdf(r.content).split())
    for v in VERTICI:
        assert v not in t, v
    # la mappa riceve solo geometrie dentro il terreno (terreno, retino unico), mai quelle degli strati
    (e,) = visti
    tt = shape(e["terreno"]).buffer(AV.TOLLERANZA_GRADI)
    for p, g in _geometrie(e):
        assert shape(g).within(tt), p
    assert e["utilizzabile"] is None and e["esclusa"] is not None
    assert "superficie utile non disegnata" in t and "retino rosso unico" in t
    # licenza CC BY-SA 4.0: avvertenza, testo della licenza nelle avvertenze del documento, fonti
    assert "CC BY-SA 4.0" in t and "Condividi allo stesso modo" in t and "stessa licenza" in t
    assert "GeoJSON dell'area utile" in t and "Alluvioni P3 (prova)" in t
    assert "includono dati TZ-SAM" in t and "CC BY-SA 4.0* citando" in t      # D16: nota e asterisco per la parte NC
    # nota «cartografia ricognitiva» con il collegamento al MiC e al geoportale regionale
    assert "ricognitiva, non certificativa" in t and "sitap.cultura.gov.it" in t and "geoportale.regione.emilia-romagna.it" in t


def test_relazione_senza_strati_sa_resta_cc_by(ambiente):
    c, _, _ = ambiente
    r = c.post("/api/fv-vincoli/relazione?formato=pdf", json=CORPO)
    t = " ".join(_testo_pdf(r.content).split())
    assert r.status_code == 200 and "CC BY-SA" not in t and "Condividi allo stesso modo" not in t
    assert RZ.licenza_relazione({}) == "CC BY 4.0" and RZ.licenza_relazione({"licenze": {"relazione": "boh"}}) == "CC BY 4.0"


def test_esegui_toglie_geometrie_aggiunte_per_errore(catena, monkeypatch):
    """Anche se un modulo mettesse per errore una geometria in un posto non previsto, la risposta della rotta non la porta."""
    c, _ = catena
    from fv_vincoli import analisi as FA
    vero = FA.analizza

    def guasto(*a, **k):
        out = vero(*a, **k)
        out["esiti"][0]["elementi"] = [{"nome": "x", "geometria": shapely.geometry.mapping(VINCOLO)}]
        return out
    monkeypatch.setattr(FA, "analizza", guasto)
    r = c.post("/api/fv-vincoli/analisi", json=CORPO)
    assert r.status_code == 200
    assert r.json()["esiti"][0]["elementi"][0]["geometria"] is None
    for v in VERTICI:
        assert v not in r.text
