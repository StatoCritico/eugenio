"""Difetti trovati il 04/12/2026 preparando il confronto con le due relazioni professionali (AUSL Romagna, Coriano e
Ravenna) su un riquadro Rimini-Ravenna. Nessuna rete: client finti.

1. uso del suolo ER: il WFS dà al più 30.000 poligoni per richiesta senza dirlo; una tessera piena si divide in quattro;
2. RIR ARPAE: i perimetri arrivano senza geometria; si usano le posizioni (strato 0, punti);
3. `scaricatori.pezzi`: `clip_by_rect` di GEOS può creare un anello di 3 punti; si usa l'intersezione normale;
4. fascia costiera: terra e mare proiettati possono essere non validi (side location conflict); si riparano.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
import shapely
from shapely.geometry import Point, box

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fv_vincoli import scaricatori as S  # noqa: E402
from fv_vincoli.regioni import emilia_romagna as E  # noqa: E402


class _R:
    def __init__(self, contenuto=b"", js=None):
        self.content, self._js, self.status_code = contenuto, js, 200

    def raise_for_status(self):
        pass

    def json(self):
        return self._js


# ---------------------------------------------------------------------------------------------- 1. tessere piene
class _WfsUsoSuolo:
    """Restituisce 30.000 poligoni (tetto) per i lati oltre 2 km, 10 per i lati più piccoli."""
    def __init__(self):
        self.lati = []

    def get(self, url, params=None):
        x0, y0, x1, y1 = (float(v) for v in params["bbox"].split(",")[:4])
        lato = x1 - x0
        self.lati.append(lato)
        n = 30000 if lato > 2000 else 10
        testo = f'<?xml version="1.0"?><wfs:FeatureCollection numberMatched="unknown" numberReturned="{n}">'
        return _R((testo + " " * 3000 + "</wfs:FeatureCollection>").encode())


def test_tessera_piena_divisa_in_quattro(tmp_path):
    c = _WfsUsoSuolo()
    out = E._tessera_uso_suolo(tmp_path, c, 0.0, 0.0, 4000.0)
    assert sorted(set(c.lati)) == [2000.0, 4000.0]          # 4 km pieni → quattro tessere da 2 km
    assert len(out) == 4 and all(E._restituiti(f) == 10 for f in out)
    assert not (tmp_path / "t_0_0_4000.gml").exists()        # la tessera troncata non resta


# ---------------------------------------------------------------------------------------------- 2. RIR
class _ArcgisRir:
    def get(self, url, params=None):
        if params.get("returnIdsOnly") == "true":
            return _R(js={"objectIds": [1, 2]})
        if url.endswith("/1/query"):                         # perimetri senza geometria
            return _R(js={"features": [{"attributes": {"NOME": "A"}}, {"attributes": {"NOME": "B"}}]})
        return _R(js={"features": [
            {"attributes": {"NOME": "ALMA", "COMUNE": "RAVENNA", "SOGLIA": "superiore"}, "geometry": {"x": 12.25, "y": 44.47}},
            {"attributes": {"NOME": "LONTANO", "COMUNE": "PIACENZA", "SOGLIA": "inferiore"}, "geometry": {"x": 9.7, "y": 45.0}}]})


def test_rir_senza_perimetri_usa_le_posizioni():
    r = list(E.c_rir(None, _ArcgisRir(), (12.0, 44.0, 12.8, 44.6)))
    assert len(r) == 1
    g, nome, tipo, a = r[0]
    assert g.geom_type == "Point" and "posizione (perimetro non disponibile)" in nome and a["soglia"] == "superiore"


# ---------------------------------------------------------------------------------------------- 3. clip_by_rect
def test_pezzi_se_clip_by_rect_fallisce(monkeypatch):
    def rompe(*a, **k):
        raise shapely.errors.GEOSException("IllegalArgumentException: Invalid number of points in LinearRing found 3")
    monkeypatch.setattr(S.shapely, "clip_by_rect", rompe)
    g = box(12.0, 44.0, 12.5, 44.3)                          # più grande di una cella: si spezza
    p = S.pezzi(g, S.PASSO)
    assert len(p) > 1 and sum(x.area for x in p) == pytest.approx(g.area, rel=1e-9)


# ---------------------------------------------------------------------------------------------- 4. costa
def test_fascia_costiera_con_terra_non_valida(monkeypatch):
    from fv_vincoli import strati_paesaggio as P
    farfalla = shapely.Polygon([(12.30, 44.00), (12.40, 44.10), (12.40, 44.00), (12.30, 44.10), (12.30, 44.00)])
    assert not farfalla.is_valid
    terre = [shapely.make_valid(farfalla).union(box(12.0, 44.0, 12.30, 44.10)), farfalla]
    pezzi = list(P.fascia_costiera(terre, (12.25, 44.02, 12.45, 44.08)))
    assert pezzi and all(x.is_valid for x in pezzi)


# ---------------------------------------------------------------------------------------------- 5. Natura 2000 ER
class _WfsN2000:
    def __init__(self):
        self.nomi = []

    def get(self, url, params=None):
        nome = params["typeNames"].split(":")[1]
        self.nomi.append(nome)
        if nome != "Siti_regionali":
            return _R(b'<?xml version="1.0"?><ExceptionReport/>')
        import json
        fc = {"type": "FeatureCollection", "features": [
            {"type": "Feature", "geometry": shapely.geometry.mapping(box(12.25, 44.45, 12.30, 44.50)),
             "properties": {"Codice_sito": "IT4070003", "Tipologia": "ZSC-ZPS", "Nome_sito": "PINETA DI SAN VITALE"}},
            {"type": "Feature", "geometry": shapely.geometry.mapping(box(10.0, 44.0, 10.1, 44.1)),
             "properties": {"Codice_sito": "IT4030003", "Tipologia": "ZSC-ZPS", "Nome_sito": "MONTE LA NUDA"}}]}
        r = _R(json.dumps(fc).encode(), js=fc)
        return r


def test_natura2000_regionale_dal_wfs_della_regione():
    c = _WfsN2000()
    r = list(E.c_natura2000(None, c, (12.0, 44.0, 12.8, 44.6)))
    assert c.nomi == ["Siti_regionali"]                          # il nome nuovo basta
    assert [x[1] for x in r] == ["ZSC-ZPS IT4070003 PINETA DI SAN VITALE"]


def test_natura2000_regionale_nel_registro_sostituisce_il_nazionale():
    import fv_vincoli as F
    s = next(x for x in F.registro() if x["id"] == "er_natura2000")
    assert s["sostituisce"] == ["natura2000"] and s["effetto"] == "esclude" and s["regione"] == "Emilia-Romagna"
    assert "er_natura2000" in E.COSTRUTTORI


# ---------------------------------------------------------------------------------------------- 6. codifica IFFI
def test_codifica_dal_file_cst(tmp_path):
    shp = tmp_path / "frane.shp"
    shp.write_bytes(b"")
    assert S.codifica_shapefile(shp) is None
    (tmp_path / "frane.cst").write_text("ISO-8859-1\n", encoding="ascii")
    assert S.codifica_shapefile(shp) == "ISO-8859-1"
    (tmp_path / "frane.cpg").write_text("UTF-8", encoding="ascii")
    assert S.codifica_shapefile(shp) is None                     # il .cpg, se c'è, lo legge GDAL


# ---------------------------------------------------------------------------------------------- 7. GeoJSON piatto
def test_geojson_con_proprieta_piatte_dà_foglio_e_particella():
    from fv_vincoli.__main__ import _riga_particella
    r = _riga_particella({"riferimento": "D004_002000.94", "comune": "Coriano", "foglio": "20", "particella": "94"},
                         box(0, 0, 1, 1))
    assert (r["comune"], r["foglio"], r["particella"]) == ("Coriano", "20", "94")
    r = _riga_particella({"parti": {"belfiore": "D004", "foglio": "20", "particella": "94"}}, box(0, 0, 1, 1))
    assert (r["comune"], r["foglio"], r["particella"]) == ("D004", "20", "94")
