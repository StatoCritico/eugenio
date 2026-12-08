"""Prove degli strati sopra le ortofoto (servizio/strati.py, 05/11/2026): particelle catastali dell'Agenzia delle Entrate
(riproiezione da EPSG:4258), contorni degli edifici del DBTR e di OpenStreetMap. Risposte simulate: nessuna rete.

Le prove dal vivo (WMS dell'Agenzia e del DBTR dal container) sono scritte nei TOML di fase10-edifici3d/ortofoto/strati/."""
from __future__ import annotations

import io
import math
import sys
import tomllib
from pathlib import Path

import httpx
import numpy as np
import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from servizio import config as C, ortofoto as O, protezione as P, strati as T   # noqa: E402

REPO = Path(__file__).resolve().parents[2]
STRATI = REPO / "fase10-edifici3d" / "ortofoto" / "strati"


def _png(a) -> bytes:
    b = io.BytesIO()
    Image.fromarray(a.astype("uint8"), "RGBA").save(b, "PNG")
    return b.getvalue()


def test_toml_del_repository_e_regioni_attive():
    tutti = {s.id: s for f in sorted(STRATI.glob("*.toml")) for s in T.leggi_toml(f)}
    assert {"catasto", "dbtr_edifici", "osm_edifici"} <= set(tutti)
    c = tutti["catasto"]
    assert c.licenza == "CC BY 4.0" and "Agenzia delle Entrate" in c.citazione and c.crs == "EPSG:4258"
    assert c.metatessera == 2 and c.contorni and c.tema == "particelle"
    assert tutti["osm_edifici"].licenza == "ODbL 1.0" and not tutti["osm_edifici"].regioni
    # uno strato regionale degli edifici solo dove regioni.toml ha la fonte «edifici» attiva
    reg = tomllib.loads((REPO / "fase10-edifici3d" / "fonti" / "regioni.toml").read_text(encoding="utf-8"))
    attive = {r["codice"] for r in reg["regione"] for f in r.get("fonte", []) if f["tema"] == "edifici" and f["stato"] == "attiva"}
    for s in tutti.values():
        assert s.citazione and s.licenza and s.scheda.startswith("http"), s.id
        if s.tema == "edifici":
            assert set(s.regioni) <= attive, (s.id, s.regioni)


def test_toml_sbagliati(tmp_path):
    (tmp_path / "a.toml").write_text('[[strato]]\nid = "xx"\ntema = "strade"\ntipo = "wms"\nurl = "https://x"\n', encoding="utf-8")
    with pytest.raises(ValueError, match="tema"):
        T.leggi_toml(tmp_path / "a.toml")
    (tmp_path / "b.toml").write_text('[[strato]]\nid = "xx"\ntema = "edifici"\ntipo = "wms"\nurl = "https://x"\ncrs = "EPSG:32632"\n', encoding="utf-8")
    with pytest.raises(ValueError, match="crs"):
        T.leggi_toml(tmp_path / "b.toml")


def test_url_wms_geografico_con_blocco():
    s = {x.id: x for x in T.leggi_toml(STRATI / "catasto.toml")}["catasto"]
    z, x, y = 18, 140223, 95260
    u, lato = T.url_wms(s, z, x, y)
    assert lato == 512 and "CRS=EPSG:4258" in u and "WIDTH=512" in u and "TRANSPARENT=TRUE" in u
    bbox = [float(v) for v in u.split("BBOX=")[1].split("&")[0].split(",")]
    lo0, la0, lo1, la1 = O.lonlat_tessera(z, x - 1, y)[0], O.lonlat_tessera(z, x, y + 1)[1], O.lonlat_tessera(z, x, y)[2], O.lonlat_tessera(z, x, y)[3]
    assert bbox == pytest.approx([la0, lo0, la1, lo1], abs=1e-8)              # lat,lon; blocco: tessera a sinistra e sotto
    d = {x.id: x for x in T.leggi_toml(STRATI / "edifici.toml")}["dbtr_edifici"]
    u, lato = T.url_wms(d, z, x, y)
    assert lato == 256 and "CRS=EPSG:3857" in u and "LAYERS=EDI_Edificio" in u


def test_riproiezione_righe_esatta():
    # immagine 512×512 lineare in latitudine: una riga rossa a una latitudine nota deve finire sulla riga mercatore giusta
    z, x, y = 12, 2190, 1488
    s = T.Strato(id="t", tema="particelle", nome="t", tipo="wms", url="u", licenza="", citazione="", scheda="",
                 stato="confermata", crs="EPSG:4258", metatessera=2)
    _, la_s, _, la_n = O.lonlat_tessera(z, x, y + 1)[0], O.lonlat_tessera(z, x, y + 1)[1], 0, O.lonlat_tessera(z, x, y)[3]
    lat_riga = O.lonlat_tessera(z, x, y)[1] + 0.3 * (O.lonlat_tessera(z, x, y)[3] - O.lonlat_tessera(z, x, y)[1])
    a = np.zeros((512, 512, 4))
    r = int(round((la_n - lat_riga) / (la_n - la_s) * 512 - 0.5))
    a[r, :, :] = (255, 0, 0, 255)
    out = np.asarray(Image.open(io.BytesIO(T.elabora(s, _png(a), z, x, y))))
    righe = np.where(out[:, 100, 3] > 0)[0]
    # riga attesa nella tessera di arrivo (web mercator)
    n = 2 ** z
    j = (1 - math.asinh(math.tan(math.radians(lat_riga))) / math.pi) / 2 * n
    attesa = (j - y) * 256
    assert len(righe) >= 1 and abs(righe.mean() - attesa) <= 1.0



def test_colonne_e_datum_senza_scarti():
    """Sfasamento segnalato da Paolo il 07/11/2026 sera (punto 8): il proxy non sposta nulla. (1) Una colonna a una
    longitudine nota finisce sulla colonna mercatore giusta (blocco 2×2, tessera in alto a destra); (2) RDN2008/ETRS89 →
    WGS 84 in PROJ è la trasformazione nulla, la stessa usata per l'archivio DBTR (7791 → 4326) e implicita nelle tessere
    3857 dell'ortofoto RER: tutte le fonti sono nello stesso riferimento entro 1 cm (lo scarto ETRF2000–ITRF di ~0,8 m
    non si applica a nessuna, quindi non sfasa le une rispetto alle altre)."""
    z, x, y = 19, 279005, 190770
    s = T.Strato(id="t", tema="particelle", nome="t", tipo="wms", url="u", licenza="", citazione="", scheda="",
                 stato="confermata", crs="EPSG:4258", metatessera=2)
    lo0 = O.lonlat_tessera(z, x - 1, y)[0]; lo1 = O.lonlat_tessera(z, x, y)[2]
    lon_col = O.lonlat_tessera(z, x, y)[0] + 0.37 * (O.lonlat_tessera(z, x, y)[2] - O.lonlat_tessera(z, x, y)[0])
    a = np.zeros((512, 512, 4))
    c = int((lon_col - lo0) / (lo1 - lo0) * 512)
    a[:, c, :] = (255, 0, 0, 255)
    out = np.asarray(Image.open(io.BytesIO(T.elabora(s, _png(a), z, x, y))))
    col = np.where(out[128, :, 3] > 0)[0]
    attesa = ((lon_col + 180) / 360 * 2 ** z - x) * 256
    assert len(col) == 1 and abs(col[0] + 0.5 - attesa) <= 0.5          # entro mezzo pixel (0,15 m allo zoom 19)
    from pyproj import Transformer
    for da in ("EPSG:6706", "EPSG:4258"):
        lon, lat = Transformer.from_crs(da, "EPSG:4326", always_xy=True).transform(12.5879, 44.0468)
        assert abs(lon - 12.5879) < 1e-7 and abs(lat - 44.0468) < 1e-7
    e, n = Transformer.from_crs("EPSG:4326", "EPSG:7791", always_xy=True).transform(12.5879, 44.0468)
    lon, lat = Transformer.from_crs("EPSG:7791", "EPSG:4326", always_xy=True).transform(e, n)
    assert abs(lon - 12.5879) < 1e-8 and abs(lat - 44.0468) < 1e-8


def test_solo_contorni():
    a = np.zeros((256, 256, 4))
    a[50:150, 50:150] = (250, 230, 190, 255)            # particella piena beige
    a[100, 50:150] = (0, 0, 0, 255)                     # linea interna nera
    out = T.solo_contorni(a.astype("uint8"), "#ffd400")
    assert tuple(out[100, 120]) == (255, 212, 0, 255)  # linea
    assert tuple(out[50, 120]) == (255, 212, 0, 255)   # bordo della zona piena
    assert out[75, 75, 3] == 0 and out[10, 10, 3] == 0  # riempimento e vuoto trasparenti
    piena = np.zeros((256, 256, 4)); piena[...] = (250, 230, 190, 255)
    assert T.solo_contorni(piena.astype("uint8"), "#ffd400")[..., 3].max() == 0     # nessuna griglia sui bordi della tessera


def test_geojson_da_overpass():
    d = {"elements": [
        {"type": "way", "id": 1, "geometry": [{"lat": 44.0, "lon": 12.0}, {"lat": 44.0, "lon": 12.001}, {"lat": 44.001, "lon": 12.001}, {"lat": 44.0, "lon": 12.0}]},
        {"type": "way", "id": 2, "geometry": [{"lat": 44.0, "lon": 12.0}, {"lat": 44.0, "lon": 12.001}]},       # aperta: scartata
        {"type": "relation", "id": 3, "members": [{"role": "outer", "geometry": [{"lat": 1, "lon": 1}, {"lat": 1, "lon": 2}, {"lat": 2, "lon": 2}, {"lat": 1, "lon": 1}]},
                                                    {"role": "inner", "geometry": []}]}]}
    g = T.geojson_da_overpass(d)
    assert [f["properties"]["osm"] for f in g["features"]] == ["w1", "r3"] and "OpenStreetMap" in g["attribution"]
    assert "building" in T.query_overpass(16, 34894, 23807) and "out geom" in T.query_overpass(16, 34894, 23807)
    # (07/12/2026) Overpass in tempo scaduto risponde 200 con «remark»: è un errore, non una tessera vuota da copiare
    with pytest.raises(T.OverpassIncompleta):
        T.geojson_da_overpass({"elements": [], "remark": "runtime error: Query timed out in \"query\" at line 1 after 26 seconds."})


@pytest.fixture()
def client(tmp_path, monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    monkeypatch.setattr(C, "ORTOFOTO_FONTI", REPO / "fase10-edifici3d" / "ortofoto")
    monkeypatch.setattr(C, "CARTELLA_ORTOFOTO", tmp_path / "copia")
    monkeypatch.setattr(C, "STRATI_SPENTI", set())
    T.strati(ricarica=True)
    O.ritmo.svuota()
    T.guasti.svuota()
    P.limiti.clear()
    chiamate = []

    def finto(url, dati=None):
        chiamate.append((url, dati))
        if dati is not None:
            return httpx.Response(200, json={"elements": []}, headers={"content-type": "application/json"})
        if "errore" in url:
            return httpx.Response(200, content=b"<ServiceExceptionReport/>", headers={"content-type": "text/xml"})
        lato = int(url.split("WIDTH=")[1].split("&")[0])
        a = np.zeros((lato, lato, 4)); a[10:200, 10:200] = (250, 230, 190, 255)
        return httpx.Response(200, content=_png(a), headers={"content-type": "image/png"})

    monkeypatch.setattr(T, "_scarica", finto)
    app = FastAPI()
    app.include_router(T.router)
    app.include_router(O.router)
    yield TestClient(app), chiamate
    T.strati(ricarica=True)


def test_rotte_copia_e_spegnimento(client, tmp_path, monkeypatch):
    c, chiamate = client
    r = c.get("/api/ortofoto/strati")
    assert r.status_code == 200
    l = {x["id"]: x for x in r.json()["strati"]}
    assert l["catasto"]["tessere"] == "/api/ortofoto/strati/catasto/{z}/{x}/{y}.png?r=2" and l["osm_edifici"]["tipo"] == "vettori"
    assert l["dbtr_edifici"]["regioni"] == ["08"]
    r = c.get("/api/ortofoto/strati/catasto/18/140223/95260.png")
    assert r.status_code == 200 and r.headers["content-type"] == "image/png" and r.headers["x-strato"] == "catasto"
    im = Image.open(io.BytesIO(r.content))
    assert im.size == (256, 256) and im.mode == "RGBA"
    assert (tmp_path / "copia" / "strati" / "catasto" / "18" / "140223" / "95260.png").exists()
    n = len(chiamate)
    assert c.get("/api/ortofoto/strati/catasto/18/140223/95260.png").status_code == 200 and len(chiamate) == n   # copia
    assert c.get("/api/ortofoto/strati/catasto/12/2190/1488.png").status_code == 404                           # zoom
    assert c.get("/api/ortofoto/strati/dbtr_edifici/17/1/1.png").status_code == 404                             # fuori ER
    r = c.get("/api/ortofoto/strati/osm_edifici/16/34894/23807.json")
    assert r.status_code == 200 and r.json()["type"] == "FeatureCollection" and chiamate[-1][1]
    assert c.get("/api/ortofoto/strati/osm_edifici/17/1/1.json").status_code == 404
    assert c.get("/api/ortofoto/strati/osm_edifici/15/17447/11903.json").status_code == 404    # solo 14 e 16
    assert c.get("/api/ortofoto/strati/osm_edifici/14/8723/5951.json").status_code == 200      # (07/12/2026) anche da lontano
    assert c.get("/api/ortofoto/strati/catasto/14/8764/5954.png").status_code == 200          # (07/12/2026) particelle dal 14
    monkeypatch.setattr(C, "STRATI_SPENTI", {"catasto"})
    assert c.get("/api/ortofoto/strati/catasto/18/140223/95261.png").status_code == 404
    assert "catasto" not in [x["id"] for x in c.get("/api/ortofoto/strati").json()["strati"]]
    # le ortofoto restano raggiungibili accanto agli strati
    assert c.get("/api/ortofoto/fonti").status_code == 200


def test_errore_della_fonte_non_si_copia(client, tmp_path, monkeypatch):
    c, _ = client
    s = T.strati()["dbtr_edifici"]
    monkeypatch.setattr(s, "url", s.url + "?errore=1")
    r = c.get("/api/ortofoto/strati/dbtr_edifici/18/140223/95260.png")     # 09/11/2026 d: tessera vuota pulita, non 502
    assert r.status_code == 200 and r.headers["x-ortofoto-errore"] == "fonte" and r.headers["cache-control"] == "no-store"
    assert O.vuota(r.content) and int(r.headers["retry-after"]) >= 1
    assert not (tmp_path / "copia" / "strati" / "dbtr_edifici").exists()


def test_blocco_intero_in_copia_e_turno_mancato(client, tmp_path, monkeypatch):
    """09/11/2026 d (prove Q8: 503 a raffica sulle particelle): le quattro tessere del blocco 2×2 chiesto all'Agenzia
    delle Entrate vanno tutte in copia (una chiamata invece di quattro); il turno non arrivato in tempo dà una tessera
    vuota pulita «occupata» (prima 503); dopo errori ripetuti lo strato è fermo e la fonte non si chiama."""
    c, chiamate = client
    assert c.get("/api/ortofoto/strati/catasto/18/140223/95260.png").status_code == 200
    n = len(chiamate)
    for x, y in ((140222, 95260), (140222, 95261), (140223, 95261)):
        assert (tmp_path / "copia" / "strati" / "catasto" / "18" / str(x) / f"{y}.png").exists(), (x, y)
        assert c.get(f"/api/ortofoto/strati/catasto/18/{x}/{y}.png").status_code == 200
    assert len(chiamate) == n
    s = T.strati()["catasto"]
    monkeypatch.setattr(s, "al_secondo", 1)
    monkeypatch.setattr(C, "ORTOFOTO_ATTESA_S", 0)
    O.ritmo.svuota()
    assert c.get("/api/ortofoto/strati/catasto/18/140231/95260.png").status_code == 200
    r = c.get("/api/ortofoto/strati/catasto/18/140235/95260.png")
    assert r.headers["x-ortofoto-errore"] == "occupata" and r.headers["cache-control"] == "no-store"
    monkeypatch.setattr(C, "ORTOFOTO_ATTESA_S", 8)
    monkeypatch.setattr(s, "al_secondo", 50)
    monkeypatch.setattr(s, "url", s.url + "&errore=1")
    for i in range(O.GUASTI_SOGLIA):
        assert c.get(f"/api/ortofoto/strati/catasto/18/{140300 + 2 * i}/95260.png").headers["x-ortofoto-errore"] == "fonte"
    n = len(chiamate)
    assert c.get("/api/ortofoto/strati/catasto/18/140400/95260.png").headers["x-ortofoto-errore"] == "ferma" and len(chiamate) == n


def test_overpass_istanza_di_riserva(monkeypatch):
    """06/11/2026: overpass-api.de risponde 502 quando è sovraccarico; si prova l'istanza di riserva del TOML."""
    s = {x.id: x for f in sorted(STRATI.glob("*.toml")) for x in T.leggi_toml(f)}["osm_edifici"]
    # 07/11/2026: riserva europea (Overpass API Europa, Germania) al posto di maps.mail.ru (VK)
    assert s.url_riserva == ("https://ovp.dresel.systems/api/interpreter",)
    assert not any("mail.ru" in u for u in T.istanze_overpass())
    monkeypatch.setattr(T.C, "OVERPASS_RISERVA", None)
    chiamate = []

    def finto(url, dati=None):
        chiamate.append(url)
        if url == s.url:
            return httpx.Response(502, headers={"content-type": "text/plain"}, text="Bad Gateway")
        return httpx.Response(200, headers={"content-type": "application/json"}, json={"elements": []})

    monkeypatch.setattr(T, "_scarica", finto)
    r = T._overpass(s, "[out:json];")
    assert r.status_code == 200 and chiamate == [s.url, s.url_riserva[0]]

    def sempre_giu(url, dati=None):
        raise httpx.ConnectTimeout("lento")

    monkeypatch.setattr(T, "_scarica", sempre_giu)
    with pytest.raises(httpx.HTTPError):
        T._overpass(s, "[out:json];")


def test_overpass_406_saltata_per_ore(monkeypatch):
    """01/12/2026: overpass-api.de risponde 406 al server; si salta per qualche ora e si va subito alla riserva."""
    monkeypatch.setattr(T, "_sospese", {})
    chiamate = []

    def finto(url, dati=None):
        chiamate.append(url)
        if "principale" in url:
            return httpx.Response(406, headers={"content-type": "text/html"}, text="Not Acceptable")
        return httpx.Response(200, headers={"content-type": "application/json"}, json={"elements": []})

    monkeypatch.setattr(T, "_scarica", finto)
    urls = ["https://principale/api/interpreter", "https://riserva/api/interpreter"]
    assert T.chiedi_overpass(urls, "q").status_code == 200 and chiamate == urls
    chiamate.clear()
    assert T.chiedi_overpass(urls, "q").status_code == 200 and chiamate == [urls[1]]      # la principale non si prova più
    chiamate.clear()
    assert T.chiedi_overpass(urls[:1], "q").status_code == 406 and chiamate == urls[:1]   # sola istanza: si prova comunque
    T._sospese[urls[0]] = 0                                                                # pausa finita
    chiamate.clear()
    T.chiedi_overpass(urls, "q")
    assert chiamate == urls


def test_overpass_riserva_dal_env(monkeypatch):
    """07/11/2026: OVERPASS_RISERVA nel .env sostituisce la riserva del TOML; vuota = nessuna riserva (procedura F11 bis)."""
    s = T.strati()["osm_edifici"]
    monkeypatch.setattr(T.C, "OVERPASS_RISERVA", None)
    assert T.istanze_overpass() == [s.url, "https://ovp.dresel.systems/api/interpreter"]
    monkeypatch.setattr(T.C, "OVERPASS_RISERVA", [])
    assert T.istanze_overpass() == [s.url]
    chiamate = []

    def giu(url, dati=None):
        chiamate.append(url)
        raise httpx.ConnectError("giù")
    monkeypatch.setattr(T, "_scarica", giu)
    with pytest.raises(httpx.HTTPError):
        T._overpass(s, "[out:json];")
    assert chiamate == [s.url]
    monkeypatch.setattr(T.C, "OVERPASS_RISERVA", ["https://altra.example/api/interpreter", "https://maps.google.com/x"])
    assert T.istanze_overpass() == [s.url, "https://altra.example/api/interpreter"]      # servizi esclusi tolti


def test_limiti_degli_strati(client, monkeypatch):
    """09/11/2026: particelle e contorni regionali hanno il limite «strati», le tessere OSM consumano il limite e il tetto di
    Overpass come il ripiego degli edifici; la copia conta solo nel tetto anti-abuso «tessere_copia»."""
    c, chiamate = client
    h = {"X-Forwarded-For": "198.51.100.20"}
    monkeypatch.setattr(C, "STRATI_ORA", 1)
    assert c.get("/api/ortofoto/strati/catasto/18/140223/95260.png", headers=h).status_code == 200
    for _ in range(5):
        assert c.get("/api/ortofoto/strati/catasto/18/140223/95260.png", headers=h).status_code == 200    # copia
    r = c.get("/api/ortofoto/strati/catasto/18/140226/95260.png", headers=h)       # altro blocco 2×2
    assert r.status_code == 429 and r.headers["x-eugenio-limite"] == "strati" and int(r.headers["retry-after"]) > 0
    monkeypatch.setattr(C, "EDIFICI_OSM_ORA", 1)
    assert c.get("/api/ortofoto/strati/osm_edifici/16/34894/23807.json", headers=h).status_code == 200
    r = c.get("/api/ortofoto/strati/osm_edifici/16/34895/23807.json", headers=h)
    assert r.status_code == 429 and r.headers["x-eugenio-limite"] == "edifici_osm"
    # tetto di Overpass per tutto il sito: nessuna chiamata oltre il tetto
    monkeypatch.setattr(C, "EDIFICI_OSM_TETTO_ORA", 1)
    n = len(chiamate)
    r = c.get("/api/ortofoto/strati/osm_edifici/16/34896/23807.json", headers={"X-Forwarded-For": "198.51.100.21"})
    assert r.status_code == 200 and r.headers["x-ortofoto-errore"] == "ferma" and r.json()["features"] == [] and len(chiamate) == n


def test_overpass_in_timeout_si_prova_per_ultima(monkeypatch):
    """(07/12/2026) dopo un timeout l'istanza va in fondo all'ordine, non si salta; una risposta buona la rimette al suo posto."""
    monkeypatch.setattr(T, "_sospese", {})
    monkeypatch.setattr(T, "_lente", {})
    urls, chiamate, lenti = ["https://a.example/api", "https://b.example/api"], [], {"https://a.example/api"}

    def scarica(url, dati=None, timeout=None):
        chiamate.append(url)
        if url in lenti:
            raise T.httpx.ReadTimeout("The read operation timed out")
        return T.httpx.Response(200, headers={"content-type": "application/json"}, text="{}")

    monkeypatch.setattr(T, "_scarica", scarica)
    assert T.chiedi_overpass(urls, "q").status_code == 200 and chiamate == urls
    chiamate.clear()
    assert T.chiedi_overpass(urls, "q").status_code == 200 and chiamate == urls[1:]      # la lenta non si aspetta più
    chiamate.clear()
    lenti.clear(); lenti.add(urls[1])
    assert T.chiedi_overpass(urls, "q").status_code == 200 and chiamate == urls[::-1]    # ma resta come riserva
    chiamate.clear()
    assert T.chiedi_overpass(urls, "q").status_code == 200 and chiamate == urls[:1]


def test_particelle_da_lontano_chieste_grandi_e_ridotte():
    """08/12/2026 (Paolo: «appare la scritta agenzia entrate ma non i confini»): l'Agenzia disegna le particelle solo a
    scala di dettaglio; sotto lo zoom 17 si chiede l'immagine più grande (al più 2048 px, senza i numeri) e la si riduce
    tenendo le linee; allo zoom 14 la sola tessera, con la scritta in basso a sinistra tolta."""
    import io
    import numpy as np
    from PIL import Image
    T._strati = None
    s = T.strati()["catasto"]
    assert s.zoom_pieno == 17 and s.revisione
    for z, lato, m in ((17, 512, 2), (16, 1024, 2), (15, 2048, 2), (14, 2048, 1)):
        u, l = T.url_wms(s, z, 8764 * 2 ** (z - 14), 5954 * 2 ** (z - 14))
        assert l == lato and f"WIDTH={lato}" in u and T.blocco(s, z, 0, 0)[2] == m
        assert ("codice_plla" in u) == (z == 17)
    # una linea di 1 px su 2048 resta visibile dopo la riduzione di 8 volte; la scritta in basso a sinistra sparisce
    a = np.zeros((2048, 2048, 4), np.uint8)
    a[1000, :, :] = (0, 0, 0, 255)
    a[-20:, 10:200, :] = (200, 0, 0, 255)
    b = io.BytesIO(); Image.fromarray(a, "RGBA").save(b, "PNG")
    t = np.asarray(Image.open(io.BytesIO(T.elabora(s, b.getvalue(), 14, 8764, 5954))))
    assert t.shape == (256, 256, 4)
    righe = np.where(t[..., 3].max(axis=1) > 0)[0]
    assert len(righe) and righe.max() < 200          # la linea c'è, la scritta in fondo no
