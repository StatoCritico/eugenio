"""Prove della «Valutazione vincoli per fotovoltaico a terra» (fase 18, servizio/fv_vincoli.py e fv_vincoli_relazione.py).

Nessuna rete: comuni, archivi degli strati, registro e tabella di raccordo delle cabine sono sintetici (scritti qui); il WFS
catastale dell'Agenzia delle Entrate è finto (risponde per riquadro come quello vero: fogli e particelle in GML 3.2, coppie
«lat lon»); i moduli degli altri agenti (idonee, cumulo) sono sostituiti da moduli di prova.
"""
from __future__ import annotations

import io
import sys
import types
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from shapely.geometry import box

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from servizio import config as C, fv_vincoli as F, fv_vincoli_relazione as RZ, protezione as P   # noqa: E402

import fv_vincoli as FV   # noqa: E402
from fv_vincoli import analisi as FA, archivio as FR   # noqa: E402

FOGLIO = (12.495, 44.015, 12.515, 44.030)                  # riquadro del foglio 73 di Rimini (finto)
P140 = box(12.500, 44.020, 12.506, 44.024)                 # ~21 ha
P141 = box(12.506, 44.020, 12.510, 44.024)
PARCO = box(12.497, 44.018, 12.503, 44.026)                # copre metà della 140
FIUME = box(12.5115, 44.019, 12.5120, 44.025)              # a ~120 m dalla 141: fascia di 150 m

REGISTRO = """
[[strato]]
id = "prova_parco"
nome = "Parco di prova"
gruppo = "ambiente"
effetto = "esclude"
origine_effetto = "decisione"
effetto_legge = "condiziona"
norma_effetto = "L. 394/1991 art. 13"
nota_scelta = "Parco di prova abbassato dall'analista: in zona A (riserva integrale) gli impianti non sono ammessi."
norma = "L. 394/1991"
vicino_m = 2000
fonte = "Prova"
licenza = "CC BY 4.0"
attribuzione = "Parco di prova: Ente di prova (CC BY 4.0)"
url = "https://example.org/parco"
mostrabile = true
modulo = "strati_prova"

[[strato]]
id = "prova_fiumi"
nome = "Corsi d'acqua (fascia di 150 m)"
gruppo = "paesaggio"
effetto = "condiziona"
origine_effetto = "legge"
norma = "D.Lgs. 42/2004 art. 142 c. 1 lett. c"
fascia_m = 150
vicino_m = 500
fonte = "Prova"
licenza = "licenza chiusa"
mostrabile = false
effetto_prudente = "esclude"
modulo = "strati_prova"

[[strato]]
id = "prova_frane"
nome = "Frane (archivio che manca)"
gruppo = "rischi"
effetto = "esclude"
origine_effetto = "legge"
fonte = "Prova"
licenza = "CC BY 4.0"
modulo = "strati_prova"
"""


def gml_fogli(fogli) -> str:
    m = "".join(f'<wfs:member><CP:CadastralZoning gml:id="CadastralZoning.{r}"><gml:boundedBy><gml:Envelope srsName="urn:ogc:def:crs:EPSG::6706">'
                f"<gml:lowerCorner>{s} {o}</gml:lowerCorner><gml:upperCorner>{n} {e}</gml:upperCorner></gml:Envelope></gml:boundedBy>"
                f"<CP:NATIONALCADASTRALZONINGREFERENCE>{r}</CP:NATIONALCADASTRALZONINGREFERENCE></CP:CadastralZoning></wfs:member>"
                for r, (o, s, e, n) in fogli)
    return (f'<?xml version="1.0"?><wfs:FeatureCollection xmlns:CP="x" xmlns:gml="y" xmlns:wfs="z" numberMatched="unknown" '
            f'numberReturned="{len(fogli)}">{m}</wfs:FeatureCollection>')


def gml_particelle(parts) -> str:
    def pos(g):
        return " ".join(f"{y} {x}" for x, y in g.exterior.coords)
    m = "".join(f'<wfs:member><CP:CadastralParcel gml:id="CadastralParcel.IT.AGE.PLA.{r}"><CP:geometry><gml:Polygon gml:id="p">'
                f"<gml:exterior><gml:LinearRing><gml:posList>{pos(g)}</gml:posList></gml:LinearRing></gml:exterior></gml:Polygon>"
                f"</CP:geometry><CP:NATIONALCADASTRALREFERENCE>{r}</CP:NATIONALCADASTRALREFERENCE></CP:CadastralParcel></wfs:member>"
                for r, g in parts)
    return (f'<?xml version="1.0"?><wfs:FeatureCollection xmlns:CP="x" xmlns:gml="y" xmlns:wfs="z" numberMatched="unknown" '
            f'numberReturned="{len(parts)}">{m}</wfs:FeatureCollection>')


class WfsFinto:
    """Risponde come il WFS dell'AdE: fogli e particelle che toccano il BBOX («sud,ovest,nord,est»)."""

    def __init__(self):
        self.chiamate = []
        self.fogli = [("H294_007300", FOGLIO), ("H294_007400", (12.515, 44.015, 12.53, 44.03))]
        self.particelle = [("H294_007300.140", P140), ("H294_007300.141", P141),
                           ("H294_007300.STRADA001", box(12.510, 44.020, 12.5102, 44.024))]

    def __call__(self, par: dict) -> str:
        self.chiamate.append(par)
        s, o, n, e = (float(x) for x in par["BBOX"].split(","))
        q = box(o, s, e, n)
        if par["TYPENAMES"] == "CP:CadastralZoning":
            return gml_fogli([(r, b) for r, b in self.fogli if box(*b).intersects(q)])
        return gml_particelle([(r, g) for r, g in self.particelle if g.intersects(q)])


ambiente_visti: dict = {}


@pytest.fixture()
def ambiente(tmp_path, monkeypatch):
    dati = tmp_path / "dati"
    (dati / "fv_vincoli").mkdir(parents=True)
    pq.write_table(pa.table({"istat": ["099014", "040001"], "nome": ["Rimini", "Bagno di Romagna"], "belfiore": ["H294", "A565"],
                             "provincia": ["RN", "FC"], "regione": ["Emilia-Romagna", "Emilia-Romagna"],
                             "lat": [44.0594, 43.8389], "lon": [12.5657, 11.9597]}), dati / "comuni.parquet")
    reg = tmp_path / "registro.toml"
    reg.write_text(REGISTRO, encoding="utf-8")
    monkeypatch.setattr(FV, "REGISTRO", reg)
    monkeypatch.setattr(C, "DATI", dati)
    monkeypatch.setattr(C, "CARTELLA_FV_VINCOLI", dati / "fv_vincoli", raising=False)
    monkeypatch.setattr(C, "CARTELLA_IMMOBILI_PA", dati / "immobili_pa", raising=False)
    rac = tmp_path / "raccordo_cp.csv"
    rac.write_text("cod_ac,gestore,cod_cp_ed,nome_cp_ed,comuni_serviti,osm_id,osm_nome,lat,lon,punteggio_nome,distanza_m,esito,data_raccordo,versione_ac\n"
                   "AC001234,e-distribuzione,DP001,CP PROVA NORD,099014,1,Prova,44.03,12.52,1,0,ok,2026-11-17,2025\n"
                   "AC009999,e-distribuzione,DP002,CP PROVA LONTANA,099014,2,Lontana,44.20,12.30,1,0,ok,2026-11-17,2025\n", encoding="utf-8")
    monkeypatch.setattr(C, "RETE_RACCORDO", rac)
    monkeypatch.setattr(C, "RETE_DB", tmp_path / "manca.sqlite")
    FR.scrivi_archivio(dati / "fv_vincoli" / "prova_parco.sqlite", {"id": "prova_parco", "anno": "2025", "licenza": "CC BY 4.0"},
                       [(PARCO, "Parco del Marecchia (prova)", "zona B", {"codice": "P1"})])
    FR.scrivi_archivio(dati / "fv_vincoli" / "prova_fiumi.sqlite", {"id": "prova_fiumi"}, [(FIUME, "Fiume Uso (prova)", "fiume", {})])
    finto = WfsFinto()
    monkeypatch.setattr(F, "scarica_wfs", finto)
    F._copia_fogli.clear(); F._copia_particelle.clear(); F._comuni_file.cache_clear(); F._lento_fino = 0.0
    P.limiti.clear(); F.valutazioni.azzera()

    async def nessuna_tessera(z, x, y):          # nessuna rete: la mappa della relazione è lo schema
        return None
    monkeypatch.setattr(RZ, "prendi_tessera", nessuna_tessera)
    # impianti FV esistenti: due archivi separati (OSM e TZ-SAM), un doppione
    FR.scrivi_archivio(dati / "fv_vincoli" / "impianti_fv_osm.sqlite", {"id": "impianti_fv_osm"},
                       [(box(12.520, 44.020, 12.522, 44.022), "Impianto A (prova)", "fv", {"mwp_stimati": 2.1}),
                        (box(12.560, 44.030, 12.565, 44.033), "Impianto B (prova)", "fv", {})], passo=1e9)
    FR.scrivi_archivio(dati / "fv_vincoli" / "impianti_fv_tzsam.sqlite", {"id": "impianti_fv_tzsam"},
                       [(box(12.5205, 44.0205, 12.5215, 44.0215), "", "fv", {}),                   # dentro A: doppione
                        (box(12.540, 44.020, 12.541, 44.021), "", "fv", {"mwp_stimati": 0.5})], passo=1e9)
    # modulo delle aree idonee (C) di prova: registra il contesto
    visti = {}

    def classifica(esiti, ctx):
        visti.update(ctx)
        return {"regime": "cer" if ctx["cer"] else "ordinario", "classe": "idonea", "procedura": "PAS", "in_evidenza": ctx["cer"],
                "criteri": [{"codice": "art. 11-bis c. 1 lett. c", "testo": "aree agricole entro 500 m da zone industriali",
                             "soddisfatto": True, "misura": "distanza 230 m"}], "nota": "regole di prova",
                "motivi": ["aree agricole entro 500 m da zone industriali (prova)"], "avvertenze": []}
    idonee = types.SimpleNamespace(classifica=classifica)
    # nessun modulo vero degli altri agenti (sole.py chiamerebbe PVGIS): solo le aree idonee di prova
    monkeypatch.setattr(FA, "modulo", lambda n: {"idonee": idonee}.get(n))
    monkeypatch.setattr(FV, "modulo", lambda n: None)
    ambiente_visti.clear()
    ambiente_visti.update({"ctx": visti})
    app = FastAPI()
    app.include_router(F.router)
    return TestClient(app), finto, dati


CORPO = {"particelle": [{"comune": "Rimini", "sezione": "", "foglio": "73", "particella": "140"},
                        {"comune": "099014", "foglio": "0073", "particella": "141"}],
         "potenza_kwp": 900, "cer": True, "agrivoltaico": False, "fasce_km": [1, 3, 5, 10], "area_gse": "AC001234", "lettura": "norma"}


# ---------------------------------------------------------------------------------------------- registro e archivio
def test_registro_del_pacchetto_valido():
    """Il registro del ramo (solo intestazione ed esempio commentato) si legge senza errori."""
    s = FV.registro(Path(FV.__file__).with_name("registro.toml"))
    assert isinstance(s, list)


def test_registro_sbagliato(tmp_path):
    p = tmp_path / "r.toml"
    p.write_text('[[strato]]\nid = "x"\nnome = "X"\ngruppo = "boh"\neffetto = "esclude"\nfonte = "a"\nlicenza = "b"\nmodulo = "m"\n')
    with pytest.raises(ValueError, match="gruppo"):
        FV.registro(p)


def test_modulo_mancante_non_rompe():
    assert FV.modulo("modulo_che_non_esiste") is None and FV.modulo("../x") is None


def test_archivio_spezza_e_cerca(tmp_path):
    grande = box(12.0, 44.0, 12.12, 44.07)
    n = FR.scrivi_archivio(tmp_path / "a.sqlite", {"id": "a"}, [(grande, "grande", "t", {"k": 1})])
    assert n == 3 * 2                                    # griglia di 0,05°
    r = FR.cerca(tmp_path / "a.sqlite", (12.01, 44.01, 12.02, 44.02))
    assert len(r) == 1 and r[0][1] == "grande" and r[0][3] == {"k": 1}
    assert FR.leggi_info(tmp_path / "a.sqlite")["n_elementi"] == "6"
    assert not list(tmp_path.glob(".*tmp*"))             # niente file temporanei lasciati


# ---------------------------------------------------------------------------------------------- particella
def test_particella_dal_wfs(ambiente):
    c, finto, _ = ambiente
    r = c.get("/api/fv-vincoli/particella", params={"comune": "Rimini", "foglio": "73", "particella": "140"})
    assert r.status_code == 200, r.text
    f = r.json()
    assert f["type"] == "Feature" and f["properties"]["riferimento"] == "H294_007300.140"
    assert f["properties"]["istat"] == "099014" and f["properties"]["origine"] == "wfs"
    assert 200_000 < f["properties"]["area_m2"] < 220_000
    assert "CC BY 4.0" in f["properties"]["fonte"]
    fogli = [p for p in finto.chiamate if p["TYPENAMES"] == "CP:CadastralZoning"]
    assert 1 < len(fogli) <= 9                           # il foglio è nel primo giro della spirale, non al centro
    # stessa particella col codice catastale: dalla copia, nessuna chiamata nuova
    n = len(finto.chiamate)
    assert c.get("/api/fv-vincoli/particella", params={"comune": "H294", "foglio": "73", "particella": "0140"}).status_code == 200
    assert len(finto.chiamate) == n


def test_particella_errori(ambiente):
    c, _, _ = ambiente
    r = c.get("/api/fv-vincoli/particella", params={"comune": "Ravenna", "foglio": "1", "particella": "1"})
    assert r.status_code == 404 and "non trovato" in r.json()["detail"]
    r = c.get("/api/fv-vincoli/particella", params={"comune": "Rimini", "foglio": "73", "particella": "999"})
    assert r.status_code == 404 and "particella 999" in r.json()["detail"].lower()
    r = c.get("/api/fv-vincoli/particella", params={"comune": "Rimini", "foglio": "73;", "particella": "1"})
    assert r.status_code == 422


def test_particella_dal_parquet(ambiente):
    """Con il parquet delle particelle della fase 7 non si chiama il WFS."""
    c, finto, dati = ambiente
    import shapely
    (dati / "immobili_pa").mkdir()
    pq.write_table(pa.table({"ref_ade": ["H294_007300.140"], "comune_cod": ["H294"], "sezione": [""], "foglio": ["0073"],
                             "particella": ["140"], "geometry": [shapely.to_wkb(P140)]}),
                   dati / "immobili_pa" / "immobili_pa_2023_particelle.parquet")
    r = c.get("/api/fv-vincoli/particella", params={"comune": "Rimini", "foglio": "73", "particella": "140"})
    assert r.status_code == 200 and r.json()["properties"]["origine"] == "parquet" and not finto.chiamate


def test_particella_nel_punto(ambiente):
    c, finto, _ = ambiente
    r = c.get("/api/fv-vincoli/particella/punto", params={"lon": 12.508, "lat": 44.022})
    assert r.status_code == 200 and r.json()["properties"]["riferimento"] == "H294_007300.141"
    assert r.json()["properties"]["comune"] == "Rimini"
    assert len(finto.chiamate) == 1
    r = c.get("/api/fv-vincoli/particella/punto", params={"lon": 12.5101, "lat": 44.022})      # sulla strada
    assert r.status_code == 404


# ---------------------------------------------------------------------------------------------- analisi
def test_analisi(ambiente):
    c, _, _ = ambiente
    r = c.post("/api/fv-vincoli/analisi", json=CORPO)
    assert r.status_code == 200, r.text
    d = r.json()
    assert len(d["particelle"]) == 2 and d["comune"]["nome"] == "Rimini" and d["cer"] is True
    es = {e["strato"]: e for e in d["esiti"]}
    assert es["prova_parco"]["esito"] == "interferenza" and 0.2 < es["prova_parco"]["quota"] < 0.4
    assert es["prova_parco"]["elementi"][0]["nome"] == "Parco del Marecchia (prova)"
    assert es["prova_fiumi"]["esito"] == "fascia" and "150 m" in es["prova_fiumi"]["nota"]
    assert es["prova_frane"]["esito"] == "non_disponibile" and "non ancora preparato" in es["prova_frane"]["nota"]
    assert all("_geom" not in e for e in d["esiti"])
    # superficie: tolti il parco (esclude) e il margine; la fascia del fiume condiziona ma non toglie
    assert d["utilizzabile_m2"] < d["superficie_m2"] * 0.75
    assert d["potenza_installabile_kwp"] == pytest.approx(d["utilizzabile_m2"] / 10000 / 1.4 * 1000, rel=1e-3)
    assert d["basta"] and d["giudizio"] == "fattibile con condizioni"
    assert any("Parco di prova" in m for m in d["motivi"]) and any("non ancora disponibili" in m for m in d["motivi"])
    assert d["idoneita"]["classe"] == "idonea" and d["idoneita"]["regime"] == "cer"
    f = {x["km"]: x for x in d["cumulo"]["fasce"]}
    assert list(f) == [1, 3, 5, 10] and d["cumulo"]["doppioni"] == 1 and (f[1]["n"], f[3]["n"], f[5]["n"]) == (1, 2, 3)
    assert f[3]["n_tzsam"] == 1 and "CC BY-NC" in d["cumulo"]["nota_nc"] and f[1]["mwp"] == 2.1
    assert d["rete"]["cabine"][0]["nome"] == "CP PROVA NORD" and d["rete"]["cabine"][0]["area_gse"] == "AC001234"
    assert d["rete"]["piu_vicina"]["nome"] == "CP PROVA NORD" and d["rete"]["piu_vicina"]["distanza_m"] < 1500   # dal bordo
    # contesto delle regole regionali dalla particella
    assert ambiente_visti["ctx"]["comune_istat"] == "099014" and ambiente_visti["ctx"]["regione"] == "Emilia-Romagna"
    # due letture, due scenari, tabella per particella
    a = d["aree"]
    assert a["prudente"]["terra"]["utile_m2"] < a["norma"]["terra"]["utile_m2"] and a["prudente"]["terra"]["geometria"] is None
    assert a["norma"]["terra"]["geometria"] is not None and d["utilizzabile"] == a["norma"]["terra"]["geometria"]
    righe = {r["particella"]: r for r in d["particelle_tabella"]}
    assert set(righe) == {"140", "141"} and righe["140"]["letture"]["norma"]["motivi"] == ["Parco di prova"]
    assert righe["141"]["letture"]["prudente"]["esclusa_m2"] > 0 and righe["141"]["letture"]["norma"]["condizionata_m2"] > 0
    assert d["giudizi"]["prudente"]["giudizio"] and len(d["verifiche_non_fatte"]) == 5
    assert d["esclusa"]["type"] in ("Polygon", "MultiPolygon")           # V2: retino unico della parte esclusa
    assert d["pezzo_min_automatico"] and d["pezzo_min_m2"] == 2520        # V7: 20 % di 0,9 MWp × 1,4 ha/MWp, almeno 2.000 m²
    # cabina primaria più vicina anche tra i numeri del cumulo; parametri dell'utente (pendenza, SIN) nel contesto
    assert d["cumulo"]["cabina_primaria"]["nome"] == "CP PROVA NORD" and "lon" not in d["cumulo"]["cabina_primaria"]
    assert ambiente_visti["ctx"]["sin_idonei"] is True and ambiente_visti["ctx"]["cabine"][0]["area_gse"] == "AC001234"
    assert d["parametri"]["pendenza_norma_pct"] == 20 and d["parametri"]["pendenza_prudente_pct"] == 15
    q = c.post("/api/fv-vincoli/analisi", json={**CORPO, "sin_idonei": False, "pendenza_norma_pct": 25}).json()
    assert ambiente_visti["ctx"]["sin_idonei"] is False and ambiente_visti["ctx"]["soglia_pendenza_pct"] == 25
    assert q["parametri"]["sin_idonei"] is False and q["parametri"]["pendenza_norma_pct"] == 25
    # V1: senza lettura vale «prudente»
    corpo = {k: v for k, v in CORPO.items() if k != "lettura"}
    assert c.post("/api/fv-vincoli/analisi", json=corpo).json()["lettura"] == "prudente"
    assert d["area_gse"] == "AC001234" and "verifica ufficiale: GSE" in d["nota_area_gse"]
    assert {g["gruppo"]: g["semaforo"] for g in d["gruppi"]} == {"ambiente": "rosso", "paesaggio": "giallo", "rischi": "grigio"}
    assert any("Agenzia delle Entrate" in f["testo"] for f in d["fonti"]) and any("TZ-SAM" in f["testo"] for f in d["fonti"])
    assert set(d["gruppi_letture"]) == {"norma", "prudente"}
    # lettura prudente: la fascia del fiume (licenza chiusa) esclude, l'area utile non ha geometria
    p = c.post("/api/fv-vincoli/analisi", json={**CORPO, "lettura": "prudente", "pezzo_min_m2": 0, "margine_m": 0}).json()
    assert p["lettura"] == "prudente" and p["utilizzabile"] is None and "licenza" in p["nota_superficie"]
    assert c.post("/api/fv-vincoli/analisi", json={**CORPO, "fasce_km": [60]}).status_code == 422
    assert c.post("/api/fv-vincoli/analisi", json={**CORPO, "lettura": "boh"}).status_code == 422
    assert "certificato di destinazione urbanistica" in d["avvertenza"]


def test_cer_solo_sotto_1_mwp_e_agrivoltaico(ambiente):
    c, _, _ = ambiente
    d = c.post("/api/fv-vincoli/analisi", json={**CORPO, "potenza_kwp": 20000, "agrivoltaico": True}).json()
    assert d["cer"] is False and d["ha_mwp"] == 2.5 and d["idoneita"]["regime"] == "ordinario"
    assert not d["basta"] and d["giudizio"] in ("critico", "non fattibile")


def test_analisi_con_geometria_e_errori(ambiente):
    c, _, _ = ambiente
    gj = {"type": "Polygon", "coordinates": [list(P141.exterior.coords)]}
    r = c.post("/api/fv-vincoli/analisi", json={"geometria": gj, "potenza_kwp": 300})
    assert r.status_code == 200 and r.json()["comune"]["nome"] == "Rimini" and r.json()["particelle"] == []
    assert c.post("/api/fv-vincoli/analisi", json={"potenza_kwp": 300}).status_code == 422
    assert c.post("/api/fv-vincoli/analisi", json={**CORPO, "area_gse": "AC'1"}).status_code == 422
    assert c.post("/api/fv-vincoli/analisi", json={**CORPO, "potenza_kwp": -1}).status_code == 422
    grande = {"type": "Polygon", "coordinates": [list(box(12.0, 44.0, 12.4, 44.2).exterior.coords)]}
    r = c.post("/api/fv-vincoli/analisi", json={"geometria": grande, "potenza_kwp": 300})
    assert r.status_code == 422 and "troppo grande" in r.json()["detail"]


def test_limite_per_ip(ambiente, monkeypatch):
    c, _, _ = ambiente
    monkeypatch.setitem(P.LIMITI, "fv_vincoli", (12, 3600))
    assert c.post("/api/fv-vincoli/analisi", json=CORPO).status_code == 200
    assert c.post("/api/fv-vincoli/analisi", json=CORPO).status_code == 200
    r = c.post("/api/fv-vincoli/analisi", json=CORPO)
    assert r.status_code == 429 and r.headers["X-EuGEnio-Limite"] == "fv_vincoli"


# ---------------------------------------------------------------------------------------------- info e strati
def test_info_e_strati(ambiente):
    c, _, dati = ambiente
    i = c.get("/api/fv-vincoli/info").json()
    st = {s["id"]: s for s in i["strati"]}
    assert i["disponibile"] and st["prova_parco"]["pronto"] and not st["prova_frane"]["pronto"]
    assert st["prova_parco"]["anno"] == "2025" and i["limite_cer_kwp"] == 1000
    r = c.get("/api/fv-vincoli/strati", params={"id": "prova_parco", "bbox": "12.49,44.01,12.52,44.03"})
    assert r.status_code == 200 and len(r.json()["features"]) == 1 and r.json()["features"][0]["properties"]["nome"].startswith("Parco")
    assert c.get("/api/fv-vincoli/strati", params={"id": "prova_fiumi", "bbox": "12.49,44.01,12.52,44.03"}).status_code == 403
    assert c.get("/api/fv-vincoli/strati", params={"id": "boh", "bbox": "12.49,44.01,12.52,44.03"}).status_code == 404
    assert c.get("/api/fv-vincoli/strati", params={"id": "prova_parco", "bbox": "10,40,12,42"}).status_code == 400
    assert i["fasce_km"] == [1, 3, 5, 10, 20] and i["fasce_max_km"] == 50 and i["pezzo_min_assoluto"] == 2000 and i["pendenza_pct"] == {"norma": 20, "prudente": 15} and i["lettura_predefinita"] == "prudente"
    cu = {a["id"]: a for a in i["cumulo"]}
    assert cu["impianti_fv_osm"]["pronto"] and "CC BY-NC" in cu["impianti_fv_tzsam"]["licenza"]
    # impianti esistenti come strati accendibili: riquadro grande ammesso (cerchio della fascia più lontana)
    r = c.get("/api/fv-vincoli/strati", params={"id": "impianti_fv_tzsam", "bbox": "11.9,43.6,13.1,44.5"})
    assert r.status_code == 200 and len(r.json()["features"]) == 2 and "uso non commerciale" in r.json()["nota"]
    # strato accendibile degli impianti attorno al terreno (rotta POST /impianti): TZ-SAM con nota NC e modifiche ai dati
    terreno = {"type": "Polygon", "coordinates": [[[12.50, 44.02], [12.506, 44.02], [12.506, 44.024], [12.50, 44.024], [12.50, 44.02]]]}
    r = c.post("/api/fv-vincoli/impianti", json={"terreno": terreno, "fonte": "tzsam", "fasce_km": [1, 5]})
    assert r.status_code == 200, r.text
    j = r.json()
    assert len(j["features"]) == 2 and "CC BY-NC" in j["licenza"] and "non commerciale" in j["nota"] and "modificati" in j["modifiche"]
    j = c.post("/api/fv-vincoli/impianti", json={"terreno": terreno, "fonte": "osm", "fasce_km": [2]}).json()
    assert [f["properties"]["nome"] for f in j["features"]] == ["Impianto A (prova)"] and "OpenStreetMap" in j["attribuzione"]
    assert c.post("/api/fv-vincoli/impianti", json={"terreno": terreno, "fonte": "boh"}).status_code == 422
    # archivio costruito da un ripiego chiuso: la tabella info lo dice e la rotta non lo mostra
    FR.scrivi_archivio(dati / "fv_vincoli" / "prova_parco.sqlite", {"id": "prova_parco", "mostrabile": "false"},
                       [(PARCO, "Parco", "zona B", {})])
    assert c.get("/api/fv-vincoli/strati", params={"id": "prova_parco", "bbox": "12.49,44.01,12.52,44.03"}).status_code == 403


# ---------------------------------------------------------------------------------------------- relazione PDF
def _testo_pdf(b: bytes) -> str:
    from pypdf import PdfReader
    return "\n".join(p.extract_text() for p in PdfReader(io.BytesIO(b)).pages)


def test_relazione_in_word(ambiente):
    """08/12/2026 (Paolo): la relazione si scarica anche in Word (.docx), stesso documento del PDF; altri formati no."""
    import docx
    c, _, _ = ambiente
    r = c.post("/api/fv-vincoli/relazione?formato=docx", json=CORPO)
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith("application/vnd.openxmlformats-officedocument.wordprocessingml")
    assert "vincoli_fv_h294_007300_140.docx" in r.headers["content-disposition"]
    d = docx.Document(io.BytesIO(r.content))
    t = " ".join(p.text for p in d.paragraphs) + " " + " ".join(c.text for tb in d.tables for row in tb.rows for c in row.cells)
    for x in ("Valutazione vincoli per fotovoltaico a terra", "foglio 73 particella 140", "1. Si può fare?", "Verifiche non fatte"):
        assert x in t, x
    assert c.post("/api/fv-vincoli/relazione?formato=odt", json=CORPO).status_code == 400


def test_relazione_pdf_con_schema(ambiente):
    c, _, _ = ambiente
    r = c.post("/api/fv-vincoli/relazione?formato=pdf", json=CORPO)
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "application/pdf" and r.content.startswith(b"%PDF")
    assert "vincoli_fv_h294_007300_140.pdf" in r.headers["content-disposition"]
    t = " ".join(_testo_pdf(r.content).split())
    for x in ("Valutazione vincoli per fotovoltaico a terra", "Rimini", "foglio 73 particella 140", "FATTIBILE CON CONDIZIONI",
              "1. Si può fare?", "2. Dove sono i vincoli?", "3. Cosa c'è intorno?", "Area utile nelle due letture",
              "Per particella", "agrivoltaico", "prudente",
              "Parco di prova", "nella fascia di rispetto", "dato non ancora disponibile", "aree idonee", "art. 11-bis",
              "Producibilità", "per fascia di distanza", "TZ-SAM", "uso non commerciale", "Cabina primaria più vicina",
              "CP PROVA NORD", "AC001234", "verifica ufficiale: GSE", "Agenzia delle Entrate", "CC BY 4.0",
              "Verifiche non fatte", "Usi civici", "Gasdotti", "Acquedotti", "MT/BT",
              "certificato di destinazione urbanistica", "Schema del terreno", "900 kWp", "retino rosso unico",
              "Lettura dei vincoli", "norma (effetto dei vincoli secondo la legge)", "i numeri degli impianti esistenti includono dati TZ-SAM",
              "CC BY 4.0* citando", "MWp stimati dalla superficie", "Fascia delle strade senza classifica",
              "Parametri scelti", "oltre il 20 %", "oltre il 15 %", "SIN come aree idonee", "almeno 2.000 m²",
              "classe delle aree idonee"):
        assert x in t, x
    from servizio import fv_vincoli_relazione as RZ_
    from PIL import Image
    png = RZ_.cartellini({"giudizio": "critico", "idoneita": {"classe": "idonea_da_confermare"}})
    assert Image.open(io.BytesIO(png)).getpixel((5, 37)) == RZ_.COLORI_GIUDIZI["critico"]
    assert Image.open(io.BytesIO(png)).getpixel((5, 37 + 86)) == RZ_.COLORI_CLASSI["idonea_da_confermare"]
    assert len(set(RZ_.COLORI_CLASSI.values())) == 5
    # numeri col punto delle migliaia (superficie in m²)
    import re
    assert re.search(r"\d{1,3}\.\d{3} m²", t)
    # lettura prudente: l'area utile tagliata da uno strato a licenza chiusa non si disegna
    r = c.post("/api/fv-vincoli/relazione?formato=pdf", json={**CORPO, "lettura": "prudente"})
    t = " ".join(_testo_pdf(r.content).split())
    assert r.status_code == 200 and "superficie utile non disegnata" in t
    # SIN non idonei per scelta dell'utente: lo dice la relazione
    r = c.post("/api/fv-vincoli/relazione?formato=pdf", json={**CORPO, "sin_idonei": False, "pendenza_prudente_pct": 12})
    t = " ".join(_testo_pdf(r.content).split())
    assert "un terreno in un SIN non è considerato area idonea" in t and "oltre il 12 %" in t


def test_relazione_con_ortofoto(ambiente, monkeypatch):
    c, _, _ = ambiente
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (256, 256), (90, 140, 60)).save(buf, "JPEG")

    async def tessera(z, x, y):
        return buf.getvalue(), "2023"
    monkeypatch.setattr(RZ, "prendi_tessera", tessera)
    monkeypatch.setattr(RZ, "_citazione_ortofoto", lambda anni: f"AGEA – ortofoto RGB {', '.join(map(str, sorted(anni)))} (CC BY 4.0)")
    r = c.post("/api/fv-vincoli/relazione", json=CORPO)
    assert r.status_code == 200
    t = " ".join(_testo_pdf(r.content).split())
    assert "su ortofoto AGEA – ortofoto RGB 2023 (CC BY 4.0)" in t and "Ortofoto della mappa" in t
    from pypdf import PdfReader
    assert sum(len(p.images) for p in PdfReader(io.BytesIO(r.content)).pages) >= 2      # logo e mappa
    assert c.post("/api/fv-vincoli/relazione?formato=xlsx", json=CORPO).status_code == 400   # (08/12/2026) il Word sì


def test_concorrenza_nella_risposta_e_nella_relazione(ambiente):
    """Tappa 4: «Concorrenza sulla rete» nel terzo gruppo, anche quando gli archivi dei progetti in iter mancano."""
    c, _, _ = ambiente
    d = c.post("/api/fv-vincoli/analisi", json=CORPO).json()
    co = d["concorrenza"]
    assert co["disponibile"] is False and "non ancora preparati" in co["nota"]
    assert co["cabina_primaria"]["nome"] == "CP PROVA NORD" and "lon" not in co["cabina_primaria"]
    r = c.post("/api/fv-vincoli/relazione?formato=pdf", json=CORPO)
    t = " ".join(_testo_pdf(r.content).split())
    assert "Concorrenza sulla rete" in t and "non ancora preparati" in t


def test_blocchi_concorrenza_e_ipc_nella_relazione():
    from servizio import fv_vincoli_relazione as RZ_
    from servizio import report as R_
    co = {"disponibile": True, "metodo": "per ogni comune il massimo tra le fonti", "doppioni_via": 1, "nota": "",
          "cabina_primaria": {"nome": "CP X", "distanza_m": 2500, "livello": "ROSSO"},
          "archivi": [{"attribuzione": "Elaborazione su dati Terna", "licenza": "solo elaborazioni", "edizione": "2026-10-31"}],
          "fasce": [{"km": 5, "n_comuni": 3, "stima_mw": 120.5,
                     "via": {"n": 2, "mw": 90.0, "per_stato": [{"stato": "in_corso", "n": 2, "mw": 90.0}],
                             "a_parte": [{"stato": "scaduto", "n": 1, "mw": 30.0}, {"stato": "sconosciuto", "n": 0, "mw": 0}]},
                     "econnextion": None,
                     "puglia": {"n": 1, "mw": 2.6, "per_categoria": [{"nome": "autorizzati", "n": 1, "mw": 2.6}]}}]}
    b = RZ_.blocchi_concorrenza(co)
    tab, via = [x for x in b if isinstance(x, R_.Tabella)][:2]
    # D1 (02/12/2026): niente stima pesata; totali lordi per stato; D2: scadute ed esito non noto fuori dal totale
    assert len(tab.intestazioni) == 6 and tab.righe[0][4] == "2 · 90,0" and not any("pesat" in x.lower() for x in tab.intestazioni)
    assert via.intestazioni[1:] == ["Preliminare", "In corso", "Favorevole (meno di 5 anni)", "Favorevoli scadute (più di 5 anni)*",
                                    "Esito non noto*"] and via.righe[0][2] == "2 · 90,0" and via.righe[0][4] == "1 · 30,0"
    testo = " ".join(getattr(x, "testo", "") or "" for x in b)
    assert "Fuori dal totale" in testo
    assert "massimo tra le fonti" in testo and "CP X" in testo and "contati una volta: 1" in testo
    assert "non ancora disponibili" in " ".join(x.testo for x in RZ_.blocchi_concorrenza({"disponibile": False}))


# ---------------------------------------------------------------------------------------------- 10 valutazioni all'ora
def test_dieci_valutazioni_all_ora(ambiente):
    """Decisione di Paolo (01/12/2026): al più 10 valutazioni all'ora per IP. Ogni analisi nuova conta 1; la stessa
    analisi rifatta (anche con l'altra lettura), la relazione e il confronto di analisi già fatte non contano di nuovo."""
    c, _, _ = ambiente
    r = c.post("/api/fv-vincoli/analisi", json=CORPO)
    assert r.status_code == 200 and r.headers["X-EuGEnio-Valutazioni"] == "9/10"
    assert "X-EuGEnio-Valutazioni" in r.headers["Access-Control-Expose-Headers"]
    r = c.post("/api/fv-vincoli/analisi", json={**CORPO, "lettura": "prudente"})          # stessa analisi, altra lettura
    assert r.headers["X-EuGEnio-Valutazioni"] == "9/10"
    r = c.post("/api/fv-vincoli/relazione?formato=pdf", json=CORPO)                          # PDF dell'analisi già fatta
    assert r.status_code == 200 and r.headers["X-EuGEnio-Valutazioni"] == "9/10"
    for k in range(2, 11):                                                                   # altre 9 potenze: 9 nuove
        r = c.post("/api/fv-vincoli/analisi", json={**CORPO, "potenza_kwp": 900 + k})
        assert r.status_code == 200, (k, r.text)
    assert r.headers["X-EuGEnio-Valutazioni"] == "0/10"
    r = c.post("/api/fv-vincoli/analisi", json={**CORPO, "potenza_kwp": 800})                # l'undicesima
    assert r.status_code == 429 and r.headers["X-EuGEnio-Limite"] == "fv_vincoli_valutazioni"
    assert "massimo 10 valutazioni" in r.json()["detail"] and int(r.headers["Retry-After"]) > 0
    # già fatte nell'ora: si rivedono e si scaricano ancora, anche nel confronto
    assert c.post("/api/fv-vincoli/analisi", json={**CORPO, "potenza_kwp": 905}).status_code == 200
    r = c.post("/api/fv-vincoli/relazione?formato=pdf", json={**CORPO, "confronto": [{**CORPO, "potenza_kwp": 903}]})
    assert r.status_code == 200, r.text
    # un confronto con un terreno nuovo invece conta, e non c'è più posto
    r = c.post("/api/fv-vincoli/relazione?formato=pdf", json={**CORPO, "confronto": [{**CORPO, "potenza_kwp": 700}]})
    assert r.status_code == 429


def test_valutazioni_finestra_e_ip():
    v = F.Valutazioni(finestra=3600)
    v.segna("1.1.1.1", ["a"], ora=0)
    assert v.nuove("1.1.1.1", ["a", "b", "b"], ora=10) == ["b"]
    assert v.nuove("2.2.2.2", ["a"], ora=10) == ["a"]                 # altro IP
    assert v.nuove("1.1.1.1", ["a"], ora=3700) == ["a"]               # dopo un'ora si conta di nuovo


def test_wfs_catastale_lento(ambiente, monkeypatch):
    """(10/12/2026) WFS dell'Agenzia scaduto: niente 4 tentativi da 20 s, messaggio giusto (non «occupata o tetto orario»)
    e per un minuto nessuna chiamata, così i turni restano liberi."""
    c, _, _ = ambiente
    chiamate = []

    def scade(par):
        chiamate.append(par)
        raise httpx.ReadTimeout("The read operation timed out")
    monkeypatch.setattr(F, "scarica_wfs", scade)
    r = c.get("/api/fv-vincoli/particella/punto", params={"lon": 12.508, "lat": 44.022})
    assert r.status_code == 503 and "non risponde in questo momento" in r.json()["detail"]
    assert "tetto orario" not in r.json()["detail"] and len(chiamate) == 1
    r = c.get("/api/fv-vincoli/particella/punto", params={"lon": 12.508, "lat": 44.022})
    assert r.status_code == 503 and len(chiamate) == 1                 # in pausa: nessuna chiamata
    monkeypatch.setattr(F, "_lento_fino", 0.0)
    r = c.get("/api/fv-vincoli/particella/punto", params={"lon": 12.508, "lat": 44.022})
    assert len(chiamate) == 2                                          # passata la pausa si richiama


def test_confronto_del_punto_di_consumo():
    """(04/12/2026, confronto AUSL) «Stessa cabina primaria?» fra terreno e punto di consumo della CER."""
    from servizio.fv_vincoli import confronto_consumo
    assert confronto_consumo("AC001E00771", None) is None
    s = confronto_consumo("AC001E00771", {"indirizzo": "viale Settembrini 2, Rimini", "area_gse": "AC001E00771"})
    assert s["stessa"] is True and "stessa cabina primaria" in s["testo"]
    d = confronto_consumo("AC001E00797", {"indirizzo": "x", "area_gse": "AC001E00771"})
    assert d["stessa"] is False and "non può condividere" in d["testo"]
    n = confronto_consumo("AC001E00797", {"indirizzo": "x", "area_gse": None, "nota": "indirizzo non trovato"})
    assert n["stessa"] is None and "indirizzo non trovato" in n["testo"]
