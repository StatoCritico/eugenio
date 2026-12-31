"""Adattatore `torino_dbgt` (DBGT della Città di Torino, CC BY 4.0) su un campione vero piccolo del 31/12/2026, senza rete:
lo scarico si prova con un trasporto httpx finto che chiude la connessione, tronca il file o rifiuta."""
import json
from pathlib import Path

import httpx
import pytest

from edifici3d import regionali as R
from edifici3d.adattatori import torino as T

GML = (Path(__file__).parent / "dati" / "torino_dbgt_campione.gml").read_bytes()
F = T.fonte()
RQ = (394489.0, 4989934.0, 395289.0, 4990734.0)


def _client(risposte):
    coda = list(risposte)

    def rispondi(richiesta):
        r = coda.pop(0) if len(coda) > 1 else coda[0]
        if isinstance(r, Exception):
            raise r
        return r
    return httpx.Client(transport=httpx.MockTransport(rispondi))


def test_stato(tmp_path):
    assert F["stato"] == "attiva" and F["licenza"] == "CC BY 4.0"
    with pytest.raises(RuntimeError, match="in attesa"):
        T.scarica(dict(F, stato="in_attesa"), RQ, tmp_path, tmp_path / "x.geojson")


def test_lettura_e_corpi(tmp_path):
    fs = T.leggi_gml(GML)
    assert len(fs) == 11 and all(f["id"].startswith("Edificato.") for f in fs)
    p = tmp_path / "t.geojson"
    p.write_text(json.dumps({"type": "FeatureCollection", "features": fs, "crs": {"type": "name", "properties": {"name": "EPSG:32632"}}}))
    righe, crs = R.leggi_file(p)
    corpi, res = R.corpi(righe, "torino_dbgt", "EPSG:32632", crs)
    assert res["corpi"] + sum(res["scarti"].values()) == 11
    per_id = {f["id"]: f["properties"] for f in fs}
    for c in [c for c in corpi if not c.fonte_altezza.startswith("stima")]:
        o = per_id[c.id]
        assert c.gronda == pytest.approx(float(o["qt_gronda"]) - float(o["qt_suolo"]), abs=0.06)
        assert c.quota_terreno == pytest.approx(float(o["qt_suolo"]))
        assert str(c.piani) == o["numero_piani"].split("+")[0] and c.extra["piani_testo"] == o["numero_piani"] and c.extra["epoca"] == o["epoca_costruzione"]
        assert "gronda" in c.fonte_altezza and "verificare" not in c.fonte_altezza
    assert "su 8" in T.TORINO.coerenza(righe)


def test_carattere_di_controllo_e_xml_rotto():
    assert len(T.leggi_gml(GML.replace(b"<ms:gruppo>", b"<ms:gruppo>\x17", 1))) == 11       # caso vero del 31/12/2026
    with pytest.raises(ValueError, match="non leggibile"):
        T.leggi_gml(GML.replace(b"</ms:gruppo>", b"</ms:altro>", 1))


def test_quadrati_e_url():
    qs = T.quadrati((0, 0, 1700, 800), 800)
    assert len(qs) == 3 and qs[-1] == (1600, 0, 1700, 800)
    assert "bbox=394489%2C4989934%2C395289%2C4990734%2CEPSG%3A32632" in T.url(F, RQ)


def test_connessione_chiusa_e_file_troncato(tmp_path):
    cl = _client([httpx.RemoteProtocolError("chiusa"), httpx.Response(200, content=GML[:4000]), httpx.Response(200, content=GML)])
    r = T.scarica(F, RQ, tmp_path / "q", tmp_path / "o.geojson", client=cl, pausa=0, forza=True)
    assert r["mancano"] == 0 and r["edifici"] == 11


def test_ripresa_e_doppioni(tmp_path):
    due = (RQ[0], RQ[1], RQ[0] + 1600, RQ[3])
    giu = _client([httpx.Response(200, content=GML), httpx.ConnectError("giù")])
    r = T.scarica(F, due, tmp_path / "q", tmp_path / "o.geojson", client=giu, tentativi=2, pausa=0, forza=True)
    assert r["mancano"] == 1 and r["uscita"] is None and not (tmp_path / "o.geojson").exists()
    r = T.scarica(F, due, tmp_path / "q", tmp_path / "o.geojson", client=_client([httpx.Response(200, content=GML)]), pausa=0, forza=True)
    assert r["mancano"] == 0 and r["edifici"] == 11                        # gli stessi edifici nei due quadrati


def test_rifiuto_ferma_tutto(tmp_path):
    with pytest.raises(RuntimeError, match="403"):
        T.scarica(F, RQ, tmp_path / "q", tmp_path / "o.geojson", client=_client([httpx.Response(403)]), pausa=0, forza=True)


def _riga(i, x, h, gruppo="EDIFICI PRINCIPALI", uso="residenziale", piani=None, descrizione="generica", lato=12):
    from shapely.geometry import box
    suolo = 240.0
    return ({"gml_id": f"Edificato.{i}", "gruppo": gruppo, "categoria_uso": uso, "numero_piani": piani, "descrizione": descrizione,
             "altezza_edificio": None if h is None else str(h), "qt_suolo": str(suolo), "qt_gronda": None if h is None else str(suolo + h),
             "epoca_costruzione": "1919 - 1945"}, box(x, 0, x + lato, lato))


def test_stime_dichiarate():
    """Principale senza altezza e altezza impossibile → mediana dei vicini, «stima»; minore senza altezza → scartato; il
    grattacielo e la chiesa restano com'erano."""
    from edifici3d import tessere as TE
    righe = [_riga(1, 0, 10, piani="3"), _riga(2, 20, 12, piani="4+s"), _riga(3, 40, 14), _riga(4, 60, None), _riga(5, 80, None, gruppo="EDIFICI MINORI", descrizione="serra"),
             _riga(9, 160, None, gruppo="EDIFICI MINORI", descrizione="garage, box auto"),
             _riga(6, 100, 103.62, piani="1", uso="servizi - istruzione - sede di scuola"),
             _riga(7, 120, 160, piani="38", uso="commerciale - terziario", descrizione="palazzo a torre, grattacielo"),
             _riga(8, 140, 56, piani="1", uso="luogo di culto", descrizione="chiesa")]
    corpi, res = R.corpi(righe, "torino_dbgt", "EPSG:32632", "EPSG:32632")
    c = {x.id: x for x in corpi}
    assert "Edificato.5" not in c and res["stime"] == {"assenti": 2, "non_plausibili": 1, "da_vicini": 2, "da_uso": 1}
    assert c["Edificato.9"].gronda == 3 and "stima" in c["Edificato.9"].fonte_altezza      # non dai palazzi vicini
    assert c["Edificato.4"].gronda == 14 and c["Edificato.4"].fonte_altezza.startswith("stima: altezza assente nel DBGT")
    assert c["Edificato.6"].extra["h_dbtr_scartata"] == 103.62 and c["Edificato.6"].gronda == 14 and c["Edificato.6"].uso == "scuola"
    assert c["Edificato.7"].gronda == 160 and c["Edificato.7"].uso == "commerciale" and c["Edificato.8"].gronda == 56
    p = TE.feature_da_corpi(corpi, "EPSG:32632")[1]["properties"]
    assert p["piani"] == 4 and p["piani_testo"] == "4+s" and p["epoca"] == "1919 - 1945" and p["uso"] == "residenziale" and p["licenza"] == "CC BY 4.0"
    assert not any(k.startswith("_") for f in TE.feature_da_corpi(corpi, "EPSG:32632") for k in f["properties"])
