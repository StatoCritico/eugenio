"""Prove del proxy delle ortofoto (servizio/ortofoto.py, fase 10, Fase B) con risposte simulate: nessuna rete.

La prova dal vivo del WMS RER 2023-24 è stata fatta a mano il 04/11/2026 (vedi fase10-edifici3d/ortofoto/*.toml).
Dal 10/12/2026 la Toscana 2023 si prova anche con risposte vere salvate in campioni/ortofoto_toscana/ (GetCapabilities e
tessere scaricate dal container), sempre senza rete durante la prova."""
from __future__ import annotations

import io
import math
import re
import sys
import types
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from servizio import config as C, ortofoto as O, protezione as P   # noqa: E402

FONTI_REPO = Path(__file__).resolve().parents[2] / "fase10-edifici3d" / "ortofoto"
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 100 + b"\xff\xd9"


def test_toml_del_repository():
    tutte = {}
    for f in sorted(FONTI_REPO.glob("*.toml")):
        for x in O.leggi_toml(f):
            tutte[x.id] = x
    assert {"rer2023", "toscana2023", "s2cloudless2016", "pcn2012"} <= set(tutte)
    assert tutte["rer2023"].stato == "da confermare" and tutte["rer2023"].livello == "RER2023_24_RGB"
    assert tutte["rer2023"].licenza == "CC BY 4.0" and "Emilia-Romagna" in tutte["rer2023"].citazione
    assert tutte["pcn2012"].cache is False and tutte["pcn2012"].nei_report is False      # solo dal vivo
    assert "2016" in tutte["s2cloudless2016"].citazione and tutte["s2cloudless2016"].licenza == "CC BY 4.0"
    for x in tutte.values():
        assert x.citazione and x.licenza and x.scheda.startswith("http"), x.id
        assert not O.ESCLUSI.search(x.url), x.id


def test_fonti_escluse_e_stati(tmp_path):
    (tmp_path / "x.toml").write_text('regione = "01"\n[[fonte]]\nid = "g"\nnome = "G"\ntipo = "xyz"\n'
                                     'url = "https://mt1.google.com/vt/{z}/{x}/{y}"\nstato = "confermata"\n', encoding="utf-8")
    with pytest.raises(ValueError, match="escluso"):
        O.leggi_toml(tmp_path / "x.toml")
    (tmp_path / "y.toml").write_text('[[fonte]]\nid = "eox"\ntipo = "xyz"\nurl = "https://tiles.maps.eox.at/wmts/1.0.0/'
                                     's2cloudless-2020_3857/default/g/{z}/{y}/{x}.jpg"\n', encoding="utf-8")
    with pytest.raises(ValueError, match="escluso"):
        O.leggi_toml(tmp_path / "y.toml")
    (tmp_path / "z.toml").write_text('[[fonte]]\nid = "a"\ntipo = "wms"\nurl = "https://x"\nstato = "boh"\n', encoding="utf-8")
    with pytest.raises(ValueError, match="stato"):
        O.leggi_toml(tmp_path / "z.toml")


def test_url_wms_e_xyz():
    f = next(x for x in O.leggi_toml(FONTI_REPO / "emilia_romagna.toml") if x.id == "rer2023")
    # tessera z17 di Rimini
    z, x, y = 17, 70114, 47547
    u = O.url_tessera(f, z, x, y)
    assert u.startswith("https://servizigis.regione.emilia-romagna.it/wms/rer2023_24_rgb?SERVICE=WMS&VERSION=1.3.0")
    assert "LAYERS=RER2023_24_RGB" in u and "CRS=EPSG:3857" in u and "WIDTH=256" in u
    w, s, e, n = O.limiti_tessera(z, x, y)
    assert e - w == pytest.approx(305.748, abs=0.01)
    assert O.dentro(f, z, x, y) and not O.dentro(f, 10, 545, 370) and not O.dentro(f, 17, 0, 0)
    t = next(x for x in O.leggi_toml(FONTI_REPO / "toscana.toml"))
    assert O.url_tessera(t, 17, 1, 2).startswith("https://www502.regione.toscana.it/ows_ofc/com.rt.wms.RTmap/wms?map=owsofc_rt&SERVICE")
    s2 = next(x for x in O.leggi_toml(FONTI_REPO / "italia.toml") if x.id == "s2cloudless2016")
    assert O.url_tessera(s2, 12, 2190, 1478).endswith("/g/12/1478/2190.jpg")


def test_ritmo():
    f = O.Fonte(id="t", nome="t", tipo="xyz", url="u", formato="image/jpeg", licenza="", citazione="", scheda="",
                stato="confermata", regione="", al_secondo=2, all_ora=3)
    r = O.Ritmo()
    assert r.prova(f, 100.0) == 0 and r.prova(f, 100.1) == 0
    assert r.prova(f, 100.2) > 0                 # terza nello stesso secondo
    assert r.prova(f, 101.5) == 0                # nuovo secondo
    assert r.prova(f, 103.0) > 1000              # quarta nell'ora: tetto orario



_RER_BUCO = [False]


def _png_rer(buco=False):
    """Tessera PNG come quella della RER con TRANSPARENT=TRUE: piena, o con la metà sinistra senza dati (trasparente)."""
    from PIL import Image
    im = Image.new("RGBA", (256, 256), (120, 140, 90, 255))
    if buco:
        im.paste((0, 0, 0, 0), (0, 0, 128, 256))
    b = io.BytesIO(); im.save(b, "PNG")
    return b.getvalue()


@pytest.fixture()
def client(tmp_path, monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    monkeypatch.setattr(C, "ORTOFOTO_FONTI", FONTI_REPO)
    monkeypatch.setattr(C, "CARTELLA_ORTOFOTO", tmp_path / "copia")
    monkeypatch.setattr(C, "ORTOFOTO_SPENTE", set())
    monkeypatch.setattr(C, "ORTOFOTO_SOLO_CONFERMATE", False)
    O.fonti(ricarica=True)
    O.ritmo.svuota()
    O.guasti.svuota()
    O.svuota_vuote()
    P.limiti.clear()
    chiamate = []

    def finto(url):
        chiamate.append(url)
        if "errore" in url:
            return httpx.Response(200, content=b"<ServiceExceptionReport/>", headers={"content-type": "text/xml"})
        if "TRANSPARENT=TRUE" in url:      # RER (fonte «trasparente»): PNG, con un buco se l'URL lo chiede (BBOX di prova)
            return httpx.Response(200, content=_png_rer(buco=_RER_BUCO[0]), headers={"content-type": "image/png"})
        return httpx.Response(200, content=JPEG, headers={"content-type": "image/jpeg"})

    monkeypatch.setattr(O, "_scarica", finto)
    app = FastAPI()
    app.include_router(O.router)
    yield TestClient(app), chiamate
    O.fonti(ricarica=True)


def test_rotte_copia_e_intestazioni(client, tmp_path):
    c, chiamate = client
    r = c.get("/api/ortofoto/fonti")
    ids = [x["id"] for x in r.json()["fonti"]]
    assert r.status_code == 200 and "rer2023" in ids and "pcn2012" in ids
    rer = next(x for x in r.json()["fonti"] if x["id"] == "rer2023")
    # ?t=1 (07/11/2026 sera): indirizzo nuovo delle tessere RER, le copie nere vecchie di browser e Cloudflare non valgono più
    assert rer["stato"] == "da confermare" and rer["tessere"] == "/api/ortofoto/rer2023/{z}/{x}/{y}.jpg?t=1"
    r = c.get("/api/ortofoto/rer2023/17/70114/47547.jpg")
    assert r.status_code == 200 and r.content[:3] == b"\xff\xd8\xff" and r.headers["content-type"] == "image/jpeg"
    assert r.headers["x-ortofoto-copia"] == "nuova" and "FORMAT=image/png&TRANSPARENT=TRUE" in chiamate[-1]
    assert "public" in r.headers["cache-control"] and r.headers["x-ortofoto-fonte"] == "rer2023"
    assert (tmp_path / "copia" / "rer2023_t" / "17" / "70114" / "47547.jpg").exists()
    r2 = c.get("/api/ortofoto/rer2023/17/70114/47547.jpg")
    assert r2.headers["x-ortofoto-copia"] == "si" and len(chiamate) == 1          # dalla copia, senza chiamare
    r3 = c.get("/api/ortofoto/rer2023/17/70114/47547.jpg", headers={"If-None-Match": r2.headers["etag"]})
    assert r3.status_code == 304
    # solo dal vivo: niente copia sul server né su Cloudflare, solo il browser (09/11/2026)
    r = c.get("/api/ortofoto/pcn2012/17/70114/47547.jpg")
    assert r.status_code == 200 and r.headers["cache-control"] == "private, max-age=86400"
    assert not (tmp_path / "copia" / "pcn2012").exists()
    # fuori zona, estensione sbagliata, fonte sconosciuta
    assert c.get("/api/ortofoto/rer2023/17/0/0.jpg").status_code == 404
    assert c.get("/api/ortofoto/rer2023/17/70114/47547.png").status_code == 404
    assert c.get("/api/ortofoto/google/17/70114/47547.jpg").status_code == 404


def test_fonte_spenta_dal_env_e_solo_confermate(client, monkeypatch):
    c, chiamate = client
    monkeypatch.setattr(C, "ORTOFOTO_SPENTE", {"rer2023"})
    assert c.get("/api/ortofoto/rer2023/17/70114/47547.jpg").status_code == 404
    assert "rer2023" not in [x["id"] for x in c.get("/api/ortofoto/fonti").json()["fonti"]]
    monkeypatch.setattr(C, "ORTOFOTO_SPENTE", set())
    monkeypatch.setattr(C, "ORTOFOTO_SOLO_CONFERMATE", True)
    assert c.get("/api/ortofoto/rer2023/17/70114/47547.jpg").status_code == 404
    assert c.get("/api/ortofoto/s2cloudless2016/12/2190/1478.jpg").status_code == 200
    assert not chiamate[:-1]


def _errore(r, motivo):
    """Tessera d'errore «pulita» (09/11/2026 c): 200, PNG trasparente, mai in copia, motivo e Retry-After."""
    return (r.status_code == 200 and r.headers["content-type"] == "image/png" and r.headers["cache-control"] == "no-store"
            and r.headers.get("x-ortofoto-errore") == motivo and int(r.headers["retry-after"]) >= 1 and O.vuota(r.content))


def test_errore_wms_non_si_copia_e_turno_mancato(client, tmp_path, monkeypatch):
    """09/11/2026 c (prove P9: «502 Bad Gateway» a raffica da AGEA 2012): un errore della fonte o il turno non arrivato
    in tempo danno una tessera vuota pulita (200, no-store, X-Ortofoto-Errore), non 502 o 503."""
    c, chiamate = client
    f = O.fonti()["toscana2023"]
    monkeypatch.setattr(f, "url", f.url + "&errore=1")
    r = c.get("/api/ortofoto/toscana2023/16/34800/23900.jpg")
    assert _errore(r, "fonte") and not (tmp_path / "copia" / "toscana2023").exists()
    monkeypatch.setattr(f, "al_secondo", 1)
    monkeypatch.setattr(C, "ORTOFOTO_ATTESA_S", 0)
    O.ritmo.svuota()
    assert _errore(c.get("/api/ortofoto/toscana2023/16/34800/23901.jpg"), "fonte")   # errore della fonte, conta
    assert _errore(c.get("/api/ortofoto/toscana2023/16/34800/23902.jpg"), "occupata")


def test_fonte_ferma_dopo_errori_ripetuti(client, monkeypatch):
    """Dopo GUASTI_SOGLIA errori di fila la fonte è ferma: tessere vuote subito, senza chiamarla; una risposta buona dopo
    il fermo la fa ripartire. Anche un timeout della fonte è un errore pulito."""
    import asyncio
    c, chiamate = client
    f = O.fonti()["pcn2012"]
    monkeypatch.setattr(f, "url", f.url + "&errore=1")
    for i in range(O.GUASTI_SOGLIA):
        assert _errore(c.get(f"/api/ortofoto/pcn2012/17/69900/{47700 + i}.jpg"), "fonte")
    n = len(chiamate)
    r = c.get("/api/ortofoto/pcn2012/17/69900/47790.jpg")
    assert _errore(r, "ferma") and len(chiamate) == n and 30 <= int(r.headers["retry-after"]) <= 60
    O.guasti.svuota()
    monkeypatch.setattr(f, "url", f.url.replace("&errore=1", ""))
    assert c.get("/api/ortofoto/pcn2012/17/69900/47791.jpg").headers["content-type"] == "image/jpeg"

    async def lenta(url):
        await asyncio.sleep(5)
    monkeypatch.setattr(O, "_scarica", lenta)
    monkeypatch.setattr(C, "ORTOFOTO_TIMEOUT_S", 0.2)
    assert _errore(c.get("/api/ortofoto/pcn2012/17/69900/47792.jpg"), "fonte")


def test_guasti_fermo_che_raddoppia():
    g = O.Guasti()
    for k in range(O.GUASTI_SOGLIA - 1):
        assert g.errore("x", ora=100.0 + k) == 0
    assert g.errore("x", ora=106.0) == O.GUASTI_PAUSA_S and g.ferma_per("x", ora=110.0) == O.GUASTI_PAUSA_S - 4
    assert g.ferma_per("x", ora=200.0) == 0
    for k in range(O.GUASTI_SOGLIA - 1):
        g.errore("x", ora=300.0 + k)
    assert g.errore("x", ora=306.0) == 2 * O.GUASTI_PAUSA_S                    # secondo fermo: il doppio
    g.buona("x")
    for k in range(O.GUASTI_SOGLIA - 1):
        g.errore("x", ora=1000.0 + k)
    assert g.errore("x", ora=1006.0) == O.GUASTI_PAUSA_S                       # dopo una risposta buona si riparte da 60 s
    assert g.errore("y", ora=1.0) == 0


def test_pulizia_della_copia(tmp_path, monkeypatch):
    import os
    import time
    monkeypatch.setattr(C, "CARTELLA_ORTOFOTO", tmp_path)
    monkeypatch.setattr(C, "ORTOFOTO_MAX_GB", 1e-6)          # 1.000 byte
    for i in range(10):
        p = tmp_path / "a" / "1" / "1" / f"{i}.jpg"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"x" * 300)
        os.utime(p, (time.time() - 1000 + i, time.time() - 1000 + i))
    assert O.pulisci(forza=True) >= 7
    rimasti = sorted(p.name for p in tmp_path.rglob("*.jpg"))
    assert "9.jpg" in rimasti and "0.jpg" not in rimasti                # tolte le più vecchie


def test_attesa_del_turno(client, monkeypatch):
    c, chiamate = client
    f = O.fonti()["s2cloudless2016"]
    monkeypatch.setattr(f, "al_secondo", 2)
    monkeypatch.setattr(C, "ORTOFOTO_ATTESA_S", 3)
    O.ritmo.svuota()
    codici = [c.get(f"/api/ortofoto/s2cloudless2016/12/2190/{1470 + i}.jpg").status_code for i in range(5)]
    assert codici == [200] * 5                       # aspettano il turno invece di fallire


def test_zone_senza_dati_trasparenti(client, tmp_path):
    """Brisighella (07/11/2026 sera): dove la RER 2023-24 non ha dati la tessera era nera e opaca. Ora è PNG con la
    trasparenza (sotto si vede il contesto); dalla copia esce con il tipo giusto."""
    import numpy as np
    from PIL import Image
    c, chiamate = client
    url = "/api/ortofoto/rer2023/17/70114/47548.jpg"
    _RER_BUCO[0] = True
    r = c.get(url)
    assert r.status_code == 200 and r.headers["content-type"] == "image/png"
    a = np.asarray(Image.open(io.BytesIO(r.content)).convert("RGBA"))
    assert a[10, 10, 3] == 0 and a[10, 200, 3] == 255                 # buco trasparente, foto opaca
    r2 = c.get(url)
    assert r2.headers["x-ortofoto-copia"] == "si" and r2.headers["content-type"] == "image/png" and r2.content == r.content
    _RER_BUCO[0] = False
    assert O.tipo_di(b"\xff\xd8\xff\xe0", "x") == "image/jpeg" and O.tipo_di(b"abc", "image/jpeg") == "image/jpeg"


# ------------------------------------------------------------------ ortofoto spostata a mano (08/11/2026)
@pytest.mark.parametrize("z,x,y,de,dn", [(19, 280456, 190190, 1, 0), (19, 280456, 190190, 0, -1), (17, 70114, 47547, 20, -20),
                                         (12, 2190, 1478, -7, 13), (18, 139000, 93000, 3, 4)])
def test_bbox_spostato_di_n_metri_sul_terreno(z, x, y, de, dn):
    """Il BBOX chiesto alla fonte è quello della tessera spostato di (−de, −dn) metri **sul terreno** (ellissoide WGS84),
    misurato con pyproj: la foto appare spostata di de m a est e dn m a nord. Scarto < 1 cm (anche allo zoom 12)."""
    from pyproj import Geod, Transformer
    t = Transformer.from_crs("EPSG:3857", "EPSG:4326", always_xy=True)
    g = Geod(ellps="WGS84")
    w, s, e, n = O.limiti_tessera(z, x, y)
    w2, s2, e2, n2 = O.bbox_spostato(z, x, y, de, dn)
    assert e2 - w2 == pytest.approx(e - w, abs=1e-6) and n2 - s2 == pytest.approx(n - s, abs=1e-6)   # stessa scala, nessuna riproiezione
    lon0, lat0 = t.transform((w + e) / 2, (s + n) / 2)
    lon1, lat1 = t.transform((w2 + e2) / 2, (s2 + n2) / 2)
    # componenti est e nord del passo, misurate separatamente sul terreno
    _, _, est = g.inv(lon0, lat0, lon1, lat0)
    _, _, nord = g.inv(lon1, lat0, lon1, lat1)
    assert math.copysign(est, lon1 - lon0) == pytest.approx(-de, abs=0.01)
    assert math.copysign(nord, lat1 - lat0) == pytest.approx(-dn, abs=0.01)
    assert O.bbox_spostato(z, x, y) == (w, s, e, n)
    ke, kn = O.scala_mercatore(44.0)
    assert ke == pytest.approx(1.388, abs=0.001) and kn == pytest.approx(1.393, abs=0.001)


def test_spostamento_rotta_limiti_e_niente_copia(client, tmp_path):
    c, chiamate = client
    fonti = {x["id"]: x for x in c.get("/api/ortofoto/fonti").json()["fonti"]}
    assert fonti["rer2023"]["spostabile"] and fonti["pcn2012"]["spostabile"] and fonti["toscana2023"]["spostamento_max"] == 20
    assert not fonti["s2cloudless2016"]["spostabile"] and fonti["s2cloudless2016"]["spostamento_max"] == 0
    base = "/api/ortofoto/toscana2023/16/34800/23900.jpg"
    r0 = c.get(base)
    assert r0.headers["x-ortofoto-copia"] == "nuova" and len(chiamate) == 1
    r = c.get(base + "?de=2&dn=-1")
    assert r.status_code == 200 and r.headers["x-ortofoto-copia"] == "no" and r.headers["x-ortofoto-spostamento"] == "de=2; dn=-1"
    assert len(chiamate) == 2 and "max-age=86400" in r.headers["cache-control"]       # sempre dalla fonte, mai dalla copia
    bb = lambda u: [float(v) for v in re.search(r"BBOX=([^&]+)", u).group(1).split(",")]
    w, s, e, n = O.limiti_tessera(16, 34800, 23900)
    ke, kn = O.scala_mercatore(math.degrees(math.atan(math.sinh(((s + n) / 2) / 6378137.0))))
    assert bb(chiamate[-1]) == pytest.approx([w - 2 * ke, s + kn, e - 2 * ke, n + kn], abs=0.002)
    assert bb(chiamate[0]) == pytest.approx([w, s, e, n], abs=0.002)
    c.get(base + "?de=2&dn=-1")
    assert len(chiamate) == 3                                                          # nessuna copia su disco
    copie = sorted(p.relative_to(tmp_path / "copia").as_posix() for p in (tmp_path / "copia").rglob("*.jpg"))
    assert copie == ["toscana2023/16/34800/23900.jpg"]                                 # solo la tessera normale
    assert c.get(base + "?de=0&dn=0").headers["x-ortofoto-copia"] == "si"              # spostamento nullo = tessera normale
    # RER trasparente (?t=1 nell'indirizzo) e Geoportale dal vivo: spostabili
    r = c.get("/api/ortofoto/rer2023/17/70114/47547.jpg?t=1&de=-1&dn=0")
    assert r.status_code == 200 and "TRANSPARENT=TRUE" in chiamate[-1] and not (tmp_path / "copia" / "rer2023_t").exists()
    r = c.get("/api/ortofoto/pcn2012/17/70114/47547.jpg?de=0&dn=5")
    assert r.status_code == 200 and r.headers["cache-control"] == "private, max-age=86400"
    # limiti: interi da -20 a 20; tessere già pronte (Sentinel-2) non spostabili
    n0 = len(chiamate)
    for q in ("de=21", "dn=-21", "de=1.5", "de=a"):
        assert c.get(f"{base}?{q}").status_code == 422, q
    assert c.get("/api/ortofoto/s2cloudless2016/12/2190/1478.jpg?de=1").status_code == 400
    assert len(chiamate) == n0                                                         # nessuna chiamata alla fonte


def test_limite_solo_sulle_tessere_dalla_fonte_e_429_con_retry_after(client, monkeypatch):
    """09/11/2026 (prove J10: migliaia di 429 in Modelli 3D): la copia su disco non consuma il limite «ortofoto», solo il
    tetto anti-abuso «tessere_copia»; il 429 dice quanto aspettare (Retry-After) e quale limite (X-EuGEnio-Limite)."""
    c, chiamate = client
    monkeypatch.setattr(C, "ORTOFOTO_ORA", 2)
    h = {"X-Forwarded-For": "198.51.100.9"}
    assert c.get("/api/ortofoto/rer2023/17/70114/47547.jpg", headers=h).status_code == 200
    for _ in range(10):                                   # dalla copia: non contano nel limite della fonte
        assert c.get("/api/ortofoto/rer2023/17/70114/47547.jpg", headers=h).headers["x-ortofoto-copia"] == "si"
    assert c.get("/api/ortofoto/rer2023/17/70115/47547.jpg", headers=h).status_code == 200
    r = c.get("/api/ortofoto/rer2023/17/70116/47547.jpg", headers=h)
    assert r.status_code == 429 and "tessere di ortofoto" in r.json()["detail"]
    assert 1 <= int(r.headers["retry-after"]) <= 3600 and r.headers["x-eugenio-limite"] == "ortofoto"
    assert len(chiamate) == 2                             # la terza non è andata alla fonte
    # un altro indirizzo non è toccato
    assert c.get("/api/ortofoto/rer2023/17/70116/47547.jpg", headers={"X-Forwarded-For": "198.51.100.10"}).status_code == 200
    # tetto della copia
    monkeypatch.setattr(C, "TESSERE_COPIA_ORA", 3)
    P.limiti.clear()
    for _ in range(3):
        assert c.get("/api/ortofoto/rer2023/17/70114/47547.jpg", headers=h).status_code == 200
    r = c.get("/api/ortofoto/rer2023/17/70114/47547.jpg", headers=h)
    assert r.status_code == 429 and r.headers["x-eugenio-limite"] == "tessere_copia"


def test_attesa_del_limitatore():
    L = P.Limitatore()
    for t in range(10):
        assert L.prova("a", "x", 10, 3600, ora=1000.0 + t * 60)
    assert not L.prova("a", "x", 10, 3600, ora=1600.0)
    # per liberare 1 posto basta che scada il primo (istante 1000 + 3600 − 1600 = 3000 s); per liberarne 3 il terzo
    assert L.attesa("a", "x", 10, 3600, 1, ora=1600.0) == 3000
    assert L.attesa("a", "x", 10, 3600, 3, ora=1600.0) == 3120
    assert L.attesa("b", "x", 10, 3600, 3, ora=1600.0) == 0


def test_tessera_vuota_dichiarata(client, tmp_path, monkeypatch):
    """09/11/2026: la RER 2023-24 ha zone senza immagini (Bologna, Modena, Faenza…): tessera tutta trasparente con
    X-Ortofoto-Vuota, la pagina passa da sola a un'altra fonte."""
    from PIL import Image
    c, chiamate = client
    b = io.BytesIO(); Image.new("RGBA", (256, 256), (0, 0, 0, 0)).save(b, "PNG")
    monkeypatch.setattr(O, "_scarica", lambda url: httpx.Response(200, content=b.getvalue(), headers={"content-type": "image/png"}))
    r = c.get("/api/ortofoto/rer2023/17/69665/47409.jpg")
    assert r.status_code == 200 and r.headers.get("x-ortofoto-vuota") == "1" and r.headers["content-type"] == "image/png"
    r = c.get("/api/ortofoto/rer2023/17/69665/47409.jpg")               # dalla copia: sempre dichiarata
    assert r.headers["x-ortofoto-copia"] == "si" and r.headers.get("x-ortofoto-vuota") == "1"
    assert "x-ortofoto-vuota" not in c.get("/api/ortofoto/pcn2012/17/69665/47409.jpg").headers


def _jpeg_segnaposto():
    """Come la WMS della Toscana fuori dalla regione: JPEG 256×256 bianco con una riga di testo scuro."""
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (256, 256), (255, 255, 255))
    ImageDraw.Draw(im).text((4, 120), "Fonte dei dati: Regione Toscana - Base informativa T", fill=(60, 60, 60))
    b = io.BytesIO(); im.save(b, "JPEG", quality=75)
    return b.getvalue()


def test_segnaposto_della_toscana_diventa_vuoto(client, tmp_path, monkeypatch):
    """09/11/2026 b (prove di Paolo, «strane scritte sul terreno bianco»): fuori dalla Toscana la WMS risponde 200 con un JPEG
    bianco e la scritta della fonte; il proxy lo rende una tessera vuota (PNG trasparente, X-Ortofoto-Vuota: 1), anche
    quando era già nella copia; una foto vera non si tocca."""
    import numpy as np
    from PIL import Image
    c, _ = client
    seg = _jpeg_segnaposto()
    assert len(seg) < 4000 and O.segnaposto_bianco(seg)
    foto = io.BytesIO(); Image.fromarray(np.random.default_rng(1).integers(0, 255, (256, 256, 3), dtype=np.uint8)).save(foto, "JPEG")
    assert not O.segnaposto_bianco(foto.getvalue()) and not O.segnaposto_bianco(O.vuota_png())
    assert O.fonti()["toscana2023"].segnaposto and not O.fonti()["pcn2012"].segnaposto
    t = next(x for x in c.get("/api/ortofoto/fonti").json()["fonti"] if x["id"] == "toscana2023")
    assert t["tessere"].endswith(".jpg?s=1")                        # indirizzi nuovi: niente segnaposto dalle copie di prima
    monkeypatch.setattr(O, "_scarica", lambda url: httpx.Response(200, content=seg, headers={"content-type": "image/jpeg"}))
    r = c.get("/api/ortofoto/toscana2023/16/34800/23900.jpg?s=1")
    assert r.status_code == 200 and r.headers["content-type"] == "image/png" and r.headers.get("x-ortofoto-vuota") == "1"
    a = np.asarray(Image.open(io.BytesIO(r.content)).convert("RGBA"))
    assert a.shape == (256, 256, 4) and int(a[..., 3].max()) == 0
    # segnaposto copiato prima della correzione: dalla copia esce vuoto e la copia si corregge
    p = O.file_copia(O.fonti()["toscana2023"], 16, 34800, 23901)
    p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(seg)
    r = c.get("/api/ortofoto/toscana2023/16/34800/23901.jpg")
    assert r.headers["x-ortofoto-copia"] == "si" and r.headers.get("x-ortofoto-vuota") == "1" and r.headers["content-type"] == "image/png"
    assert p.read_bytes() == O.vuota_png()
    # una foto vera della Toscana passa com'è
    monkeypatch.setattr(O, "_scarica", lambda url: httpx.Response(200, content=foto.getvalue(), headers={"content-type": "image/jpeg"}))
    r = c.get("/api/ortofoto/toscana2023/16/34800/23902.jpg")
    assert r.headers["content-type"] == "image/jpeg" and "x-ortofoto-vuota" not in r.headers


# ---------------------------------------------------------------------------------------------- AGEA 2022-2024 (17/11/2026)
def _foto(colore, buco=False, formato="JPEG"):
    """Tessera finta del Geoportale AGEA: JPEG pieno di un colore, o PNG con la metà sinistra trasparente (confine)."""
    from PIL import Image
    im = Image.new("RGBA", (256, 256), colore + (255,))
    if buco:
        im.paste((0, 0, 0, 0), (0, 0, 128, 256))
    b = io.BytesIO()
    (im if buco or formato == "PNG" else im.convert("RGB")).save(b, "PNG" if buco or formato == "PNG" else "JPEG")
    return b.getvalue()


def _trasparente_agea():
    """Come le tessere MIXED dove l'anno non ha volato: PNG 256×256 tutto trasparente (876 byte dal vivo)."""
    from PIL import Image
    b = io.BytesIO(); Image.new("RGBA", (256, 256), (0, 0, 0, 0)).save(b, "PNG")
    return b.getvalue()


ROSSO, VERDE, BLU = (200, 30, 30), (30, 200, 30), (30, 30, 200)


@pytest.fixture()
def agea(client, monkeypatch):
    """Geoportale AGEA finto: per ogni anno «piena», «vuota», «buco», «404» o «errore»; registra gli anni chiesti."""
    c, _ = client
    esiti, chiesti = {2024: "vuota", 2023: "piena", 2022: "piena"}, []
    colori = {2024: ROSSO, 2023: VERDE, 2022: BLU}

    def finto(url):
        m = re.search(r"Ortofoto_AgEA_(\d{4})/ImageServer/(tile|exportImage)", url)
        assert m, url
        anno = int(m.group(1)); chiesti.append((anno, m.group(2)))
        e = esiti[anno]
        if e == "errore":
            return httpx.Response(500, content=b"<html>errore</html>", headers={"content-type": "text/html"})
        if e == "404":
            return httpx.Response(404, content=b"<html>no</html>", headers={"content-type": "text/html"})
        if e == "vuota":
            return httpx.Response(200, content=_trasparente_agea(), headers={"content-type": "image/png"})
        return httpx.Response(200, content=_foto(colori[anno], buco=e == "buco"),
                              headers={"content-type": "image/png" if e == "buco" else "image/jpeg"})

    monkeypatch.setattr(O, "_scarica", finto)
    return c, esiti, chiesti


def _vicino(px, colore):
    return all(abs(a - b) < 12 for a, b in zip(px[:3], colore))


def _colore(dati, x, y):
    from PIL import Image
    return Image.open(io.BytesIO(dati)).convert("RGBA").getpixel((x, y))


def test_agea_toml_url_e_priorita():
    tutte = {x.id: x for f in sorted(FONTI_REPO.glob("*.toml")) for x in O.leggi_toml(f)}
    a = tutte["agea"]
    assert a.tipo == "arcgis" and a.anni == (2024, 2023, 2022) and a.cache and a.nei_report and a.stato == "confermata"
    assert a.licenza == "CC BY 4.0" and "{anni}" in a.citazione and a.zoom == (10, 18) and a.zoom_tessere == 18
    assert a.citazione_generica == "AGEA – Agenzia per le Erogazioni in Agricoltura, ortofoto RGB 2022-2024 (CC BY 4.0)"
    assert not O.ESCLUSI.search(a.url)                                  # l'RGB passa…
    for u in ("https://geoportale.agea.gov.it/image/rest/services/AgEA/Ortofoto_AgEA_IRG_2023/ImageServer",
              "https://geoportale.agea.gov.it/image/rest/services/AgEA/Ortofoto_AgEA_2023_NIR/ImageServer",
              "https://geoportale.agea.gov.it/image/rest/services/AgEA/Infrarosso_AgEA_2023/ImageServer"):
        assert O.ESCLUSI.search(u), u                                   # …l'infrarosso resta escluso
    # priorità: regionali più recenti o uguali (RER 2023-24, Toscana 2023, Bolzano 2023) prima, poi AGEA, poi Trento 2015
    # (più vecchia) e il Geoportale Nazionale 2012 come ripiego, Sentinel-2 per ultima
    p = {k: v.priorita for k, v in tutte.items()}
    assert p["rer2023"] < p["agea"] and p["toscana2023"] < p["agea"] and p["bolzano2023"] < p["agea"]
    assert p["agea"] < p["trento2015"] < p["pcn2012"] < p["s2cloudless2016"]
    # tessere già pronte fino al 18 (numerazione {z}/{y}/{x} di ArcGIS), al 19 exportImage sul riquadro della tessera
    assert O.url_tessera(a, 18, 140223, 95260, anno=2022) == ("https://geoportale.agea.gov.it/image/rest/services/AgEA/"
                                                               "Ortofoto_AgEA_2022/ImageServer/tile/18/95260/140223")
    u = O.url_tessera(a, 19, 280447, 190521, anno=2023)
    w, s_, e, n = O.limiti_tessera(19, 280447, 190521)
    assert "/Ortofoto_AgEA_2023/ImageServer/exportImage?" in u and f"bbox={w:.3f},{s_:.3f},{e:.3f},{n:.3f}" in u
    assert "size=256,256" in u and "bboxSR=3857" in u and "imageSR=3857" in u and "format=jpgpng" in u
    assert O.testo_anni([2023]) == "2023" and O.testo_anni([2023, 2022]) == "2022 e 2023"


def test_agea_toml_anni_e_url_coerenti(tmp_path):
    (tmp_path / "a.toml").write_text('[[fonte]]\nid = "a"\ntipo = "arcgis"\nurl = "https://x/{anno}/ImageServer"\n', encoding="utf-8")
    with pytest.raises(ValueError, match="anni"):
        O.leggi_toml(tmp_path / "a.toml")
    (tmp_path / "b.toml").write_text('[[fonte]]\nid = "b"\ntipo = "arcgis"\nurl = "https://x/ImageServer"\nanni = [2022]\n', encoding="utf-8")
    with pytest.raises(ValueError, match="anni"):
        O.leggi_toml(tmp_path / "b.toml")


def test_agea_elenco_fonti(agea):
    c, _, _ = agea
    fs = c.get("/api/ortofoto/fonti").json()["fonti"]
    ids = [f["id"] for f in fs]
    assert ids.index("rer2023") < ids.index("agea") < ids.index("trento2015") < ids.index("pcn2012")
    a = fs[ids.index("agea")]
    assert a["anni"] == [2024, 2023, 2022] and a["citazione_anni"].count("{anni}") == 1 and "2022-2024" in a["citazione"]
    assert a["copia"] and a["nei_report"] and a["tessere"] == "/api/ortofoto/agea/{z}/{x}/{y}.jpg" and not a["spostabile"]


def test_agea_anno_piu_recente_una_sola_chiamata_e_copia(agea, tmp_path):
    c, esiti, chiesti = agea
    esiti[2024] = "piena"
    r = c.get("/api/ortofoto/agea/16/34800/23900.jpg")
    assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg" and r.headers["x-ortofoto-anno"] == "2024"
    assert chiesti == [(2024, "tile")]                                  # il più recente è pieno: niente altre chiamate
    assert "X-Ortofoto-Anno" in r.headers["access-control-expose-headers"] and r.headers["x-ortofoto-copia"] == "nuova"
    p = O.file_copia(O.fonti()["agea"], 16, 34800, 23900)
    assert p.read_bytes() == r.content and O.file_anno(p).read_text() == "2024"
    r2 = c.get("/api/ortofoto/agea/16/34800/23900.jpg")
    assert r2.headers["x-ortofoto-copia"] == "si" and r2.headers["x-ortofoto-anno"] == "2024" and len(chiesti) == 1
    # copia senza il file degli anni (scritta a metà): non vale, si richiede
    O.file_anno(p).unlink()
    assert c.get("/api/ortofoto/agea/16/34800/23900.jpg").headers["x-ortofoto-copia"] == "nuova" and len(chiesti) == 2


def test_agea_anno_precedente_e_memoria_delle_zone_vuote(agea):
    c, esiti, chiesti = agea                                            # 2024 vuota, 2023 e 2022 piene (es. Rimini)
    r = c.get("/api/ortofoto/agea/12/2190/1478.jpg")
    assert r.headers["x-ortofoto-anno"] == "2023" and _vicino(_colore(r.content, 10, 10), VERDE)
    assert sorted(chiesti) == [(2022, "tile"), (2023, "tile"), (2024, "tile")] and chiesti[0] == (2024, "tile")
    assert "x-ortofoto-vuota" not in r.headers
    # tessera figlia (zoom 14, dentro la 12/2190/1478): il 2024 non si chiede più
    chiesti.clear()
    r = c.get(f"/api/ortofoto/agea/14/{2190 * 4 + 1}/{1478 * 4 + 2}.jpg")
    assert r.headers["x-ortofoto-anno"] == "2023" and chiesti == [(2023, "tile")]
    # oltre 4 livelli sotto (zoom 17) la memoria non vale: si richiede il 2024
    chiesti.clear()
    c.get(f"/api/ortofoto/agea/17/{2190 * 32}/{1478 * 32}.jpg")
    assert (2024, "tile") in chiesti
    # (19/11/2026) zoom 19: fuori dagli zoom della fonte (exportImage dà scacchiere), 404 senza chiamare AGEA
    chiesti.clear()
    r = c.get("/api/ortofoto/agea/19/280447/190521.jpg")
    assert r.status_code == 404 and chiesti == []
    # il 404 della cache (fuori dagli zoom già pronti dell'anno) vale come «non ha volato», non come errore
    esiti[2024] = "404"
    chiesti.clear()
    r = c.get("/api/ortofoto/agea/16/34801/23901.jpg")
    assert r.status_code == 200, (r.status_code, r.text)
    assert r.headers["x-ortofoto-anno"] == "2023" and "x-ortofoto-errore" not in r.headers


def test_agea_confine_tra_anni_composto(agea):
    """Confine tra regioni volate in anni diversi (Gabicce, Emilia-Romagna 2023 e Marche 2022): il 2023 copre metà
    tessera, il 2022 riempie il resto; tessera piena → JPEG, X-Ortofoto-Anno «2023,2022»."""
    c, esiti, chiesti = agea
    esiti[2023] = "buco"
    r = c.get("/api/ortofoto/agea/14/8772/5960.jpg")
    assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg" and r.headers["x-ortofoto-anno"] == "2023,2022"
    sx, dx = _colore(r.content, 40, 128), _colore(r.content, 220, 128)
    assert _vicino(sx, BLU) and _vicino(dx, VERDE)
    p = O.file_copia(O.fonti()["agea"], 14, 8772, 5960)
    assert O.file_anno(p).read_text() == "2023,2022"


def test_agea_nessun_anno_e_tessera_vuota(agea):
    c, esiti, _ = agea
    esiti.update({2023: "vuota", 2022: "vuota"})                       # mare aperto
    r = c.get("/api/ortofoto/agea/12/2200/1500.jpg")
    assert r.status_code == 200 and r.headers["content-type"] == "image/png" and r.headers.get("x-ortofoto-vuota") == "1"
    assert "x-ortofoto-anno" not in r.headers and "x-ortofoto-errore" not in r.headers
    # un solo anno con buco (costa): PNG com'è, con il solo anno
    esiti[2022] = "buco"
    r = c.get("/api/ortofoto/agea/12/2201/1500.jpg")
    assert r.headers["content-type"] == "image/png" and r.headers["x-ortofoto-anno"] == "2022" and "x-ortofoto-vuota" not in r.headers


def test_agea_errori(agea, tmp_path):
    c, esiti, chiesti = agea
    # errore di un anno che serviva (2024 vuota, 2023 in errore): tessera vuota pulita, niente copia
    esiti[2023] = "errore"
    r = c.get("/api/ortofoto/agea/16/34800/23950.jpg")
    assert r.status_code == 200 and r.headers["x-ortofoto-errore"] == "fonte" and r.headers["cache-control"] == "no-store"
    assert not O.file_copia(O.fonti()["agea"], 16, 34800, 23950).exists()
    # errore del primo anno: gli altri non si chiedono
    esiti.update({2024: "errore", 2023: "piena"})
    chiesti.clear()
    r = c.get("/api/ortofoto/agea/16/34800/23951.jpg")
    assert r.headers["x-ortofoto-errore"] == "fonte" and chiesti == [(2024, "tile")]
    # spostamento manuale: non per le tessere già pronte
    assert c.get("/api/ortofoto/agea/16/34800/23952.jpg?de=1").status_code == 400
    # fuori zoom: 404 senza chiamare
    chiesti.clear()
    assert c.get("/api/ortofoto/agea/9/270/180.jpg").status_code == 404 and chiesti == []


def test_agea_componi():
    v = (2024, _foto(ROSSO, buco=True))
    d, tipo, usati, piena = O.componi([v, (2023, _foto(VERDE))])
    assert tipo == "image/jpeg" and usati == [2024, 2023] and piena
    d, tipo, usati, piena = O.componi([(2023, _foto(VERDE)), (2022, _foto(BLU))])
    assert usati == [2023] and piena and d == _foto(VERDE)                 # JPEG in testa: com'è
    d, tipo, usati, piena = O.componi([v])
    assert tipo == "image/png" and usati == [2024] and not piena and d == v[1]
    d, tipo, usati, piena = O.componi([])
    assert usati == [] and not piena and O.vuota(d)


def _scacchiera_jpeg(lato=16):
    from PIL import Image
    im = Image.new("RGB", (256, 256), (255, 255, 255))
    px = im.load()
    for x in range(256):
        for y in range(256):
            if (x // lato + y // lato) % 2:
                px[x, y] = (0, 0, 0)
    b = io.BytesIO()
    im.save(b, "JPEG", quality=85)
    return b.getvalue()


def test_scacchiera_riconosciuta_e_foto_no():
    """19/11/2026: l'exportImage del Geoportale AGEA dà una scacchiera bianca e nera al posto della foto."""
    assert O.scacchiera(_scacchiera_jpeg()) and O.scacchiera(_scacchiera_jpeg(8))
    assert not O.scacchiera(_foto(VERDE)) and not O.scacchiera(_trasparente_agea())
    from PIL import Image
    tutta_bianca = io.BytesIO(); Image.new("RGB", (256, 256), (255, 255, 255)).save(tutta_bianca, "JPEG")
    assert not O.scacchiera(tutta_bianca.getvalue()) and not O.scacchiera(b"non immagine")


def test_agea_tessera_a_scacchiera_scartata_e_non_copiata(agea, monkeypatch):
    c, esiti, chiesti = agea
    esiti[2024] = "piena"
    finto = O._scarica
    monkeypatch.setattr(O, "_scarica", lambda url: httpx.Response(200, content=_scacchiera_jpeg(), headers={"content-type": "image/jpeg"})
                        if "Ortofoto_AgEA_2024" in url else finto(url))
    r = c.get("/api/ortofoto/agea/16/34810/23910.jpg")
    assert r.status_code == 200 and r.headers.get("x-ortofoto-errore") == "fonte" and r.headers["cache-control"] == "no-store"
    assert not O.file_copia(O.fonti()["agea"], 16, 34810, 23910).exists()


# ---------------------------------------------------------------------------------------------- Toscana 2023 (10/12/2026)
CAMPIONI_TOSCANA = Path(__file__).resolve().parent / "campioni" / "ortofoto_toscana"


def test_toscana_toml_da_confermare_e_citazione():
    """10/12/2026 (richiesta di Paolo): licenza in conflitto (schede RNDT CC BY 4.0, vecchia pagina CC BY-NC-ND 3.0) →
    stato «da confermare» come la RER 2023-24; solo la 2023 (niente confronto tra anni); regione 09 per la scelta da sola
    nel punto; segnaposto fuori dalla regione."""
    (t,) = O.leggi_toml(FONTI_REPO / "toscana.toml")
    assert t.id == "toscana2023" and t.stato == "da confermare" and t.regione == "09" and t.tipo == "wms"
    assert t.citazione == "Ortofoto 2023 © Regione Toscana – CC BY 4.0 (da confermare)" and t.licenza == "CC BY 4.0"
    assert t.livello == "rt_ofc.5k23.32bit" and not t.anni and t.cache and t.nei_report and t.segnaposto
    assert t.priorita < O.leggi_toml(FONTI_REPO / "italia.toml")[1].priorita       # prima di AGEA dentro la Toscana


def test_toscana_getcapabilities_vera():
    """Campione vero (GetCapabilities del servizio OFC_RT, scaricato dal container il 10/12/2026): lo strato del TOML
    esiste, è il 2023 RGB a colori naturali (non falsi colori né NIR), offre EPSG:3857 e non ha vincoli di accesso."""
    import xml.etree.ElementTree as ET
    (t,) = O.leggi_toml(FONTI_REPO / "toscana.toml")
    ns = {"w": "http://www.opengis.net/wms"}
    radice = ET.parse(CAMPIONI_TOSCANA / "getcapabilities_owsofc_rt.xml").getroot()
    assert "map=owsofc_rt" in radice.find(".//w:Service/w:OnlineResource", ns).get("{http://www.w3.org/1999/xlink}href")
    assert t.url.endswith("map=owsofc_rt")
    assert (radice.findtext(".//w:Service/w:AccessConstraints", "", ns).strip().lower() == "none"
            and radice.findtext(".//w:Service/w:Fees", "", ns).strip().lower() == "none")
    strati = {s.findtext("w:Name", "", ns): s for s in radice.iter("{http://www.opengis.net/wms}Layer")}
    s = strati[t.livello]
    titolo = s.findtext("w:Title", "", ns)
    assert "OFC 2023" in titolo and "20cm" in titolo and "Regione Toscana" in titolo
    assert not re.search(r"(?i)false color|nir", titolo)
    crs = {c.text for c in radice.iter("{http://www.opengis.net/wms}CRS")}
    assert "EPSG:3857" in crs
    assert {"rt_ofc.5k23.32bit.nir", "rt_ofc.5k23.32bit.4R2G3B", "rt_ofc.5k21.32bit"} <= set(strati)   # esclusi, ma ci sono
    assert O.url_tessera(t, 17, 69634, 47774).count("LAYERS=rt_ofc.5k23.32bit&") == 1


def test_toscana_tessere_vere_foto_e_segnaposto(client, tmp_path, monkeypatch):
    """Tessere vere della WMS (GetMap 256×256 a zoom 17, 10/12/2026): a Firenze la foto passa com'è e va in copia; a
    Bagno di Romagna (fuori dalla Toscana ma nel riquadro; uguale, byte per byte, a quelle di Bologna e del mare davanti a
    Livorno) il JPEG bianco con la scritta della fonte diventa una tessera vuota. Nessuna delle due è una scacchiera."""
    c, _ = client
    foto = (CAMPIONI_TOSCANA / "firenze_duomo_17_69634_47774.jpg").read_bytes()
    seg = (CAMPIONI_TOSCANA / "bagno_di_romagna_17_69889_47741_segnaposto.jpg").read_bytes()
    assert foto[:3] == seg[:3] == b"\xff\xd8\xff" and len(seg) == 1700
    assert not O.scacchiera(foto) and not O.scacchiera(seg)
    assert not O.segnaposto_bianco(foto) and O.segnaposto_bianco(seg) and not O.vuota(foto)
    risposte = {(69634, 47774): foto, (69889, 47741): seg}

    def finto(url):
        # la tessera si riconosce dal BBOX: si confronta con quello delle due tessere vere
        for (x, y), d in risposte.items():
            w, s, e, n = O.limiti_tessera(17, x, y)
            if f"BBOX={w:.3f},{s:.3f},{e:.3f},{n:.3f}" in url:
                return httpx.Response(200, content=d, headers={"content-type": "image/jpeg"})
        raise AssertionError(url)
    monkeypatch.setattr(O, "_scarica", finto)
    t = next(x for x in c.get("/api/ortofoto/fonti").json()["fonti"] if x["id"] == "toscana2023")
    assert t["stato"] == "da confermare" and t["regione"] == "09" and "(da confermare)" in t["citazione"]
    r = c.get("/api/ortofoto/toscana2023/17/69634/47774.jpg?s=1")
    assert r.status_code == 200 and r.content == foto and r.headers["content-type"] == "image/jpeg"
    assert "x-ortofoto-vuota" not in r.headers and r.headers["x-ortofoto-copia"] == "nuova"
    assert O.file_copia(O.fonti()["toscana2023"], 17, 69634, 47774).read_bytes() == foto
    r = c.get("/api/ortofoto/toscana2023/17/69889/47741.jpg?s=1")
    assert r.status_code == 200 and r.headers.get("x-ortofoto-vuota") == "1" and r.content == O.vuota_png()


def test_toscana_spenta_con_solo_confermate(client, monkeypatch):
    """Con ORTOFOTO_SOLO_CONFERMATE=true la Toscana, ora «da confermare», si spegne insieme alla RER."""
    c, _ = client
    monkeypatch.setattr(C, "ORTOFOTO_SOLO_CONFERMATE", True)
    ids = [x["id"] for x in c.get("/api/ortofoto/fonti").json()["fonti"]]
    assert "toscana2023" not in ids and "rer2023" not in ids and "agea" in ids
    assert c.get("/api/ortofoto/toscana2023/17/69634/47774.jpg").status_code == 404


# ---------------------------------------------------------------------------------------- tessere per i tetti stimati
PADOVA = (11.8700, 45.4000, 11.8730, 45.4020)


def test_tessere_zona_dalla_fonte_poi_dalla_copia(agea):
    """(31/12/2026) Tetti stimati: le tessere allo zoom 18 vengono dalla fonte una volta, con l'anno, e poi dalla stessa copia
    su disco che serve la mappa."""
    c, esiti, chiesti = agea
    r = O.tessere_zona(PADOVA, 30, ["agea"])
    assert r["fonte"] == "agea" and r["zoom"] == 18 and r["licenza"] == "CC BY 4.0" and "AGEA" in r["citazione"]
    n = len(r["tessere"])
    assert 4 <= n <= 20 and all(d[:3] == b"\xff\xd8\xff" or d[:4] == b"\x89PNG" for d, _a in r["tessere"].values())
    fatte = len(chiesti)
    assert fatte >= n
    assert O.tessere_zona(PADOVA, 30, ["agea"])["tessere"] == r["tessere"] and len(chiesti) == fatte
    (x, y), (dati, anni) = next(iter(r["tessere"].items()))
    m = c.get(f"/api/ortofoto/agea/18/{x}/{y}.jpg")
    assert m.headers["x-ortofoto-copia"] == "si" and m.content == dati and m.headers.get("x-ortofoto-anno", "") == anni


def test_tessere_zona_solo_fonti_confermate_e_accese(agea, monkeypatch):
    _c, _e, chiesti = agea
    assert O.tessere_zona(PADOVA, 30, ["rer2023", "toscana2023"]) is None            # «da confermare»: mai lette
    assert O.tessere_zona((11.0, 45.0, 12.0, 46.0), 30, ["agea"]) is None             # riquadro troppo grande
    monkeypatch.setattr(C, "ORTOFOTO_SPENTE", {"agea"})
    assert O.tessere_zona(PADOVA, 30, ["agea"]) is None and not chiesti


def test_tessere_zona_tetto_orario_e_fonte_ferma(agea, monkeypatch):
    from servizio import protezione as P
    _c, _e, chiesti = agea
    P.limiti.clear()
    monkeypatch.setattr(C, "TETTI_TESSERE_ORA", 3)
    r = O.tessere_zona(PADOVA, 30, ["agea"])
    assert len(r["tessere"]) == 3                                                     # le altre mancano, senza errori
    P.limiti.clear()
    for _ in range(O.GUASTI_SOGLIA):
        O.guasti.errore("agea")
    fatte = len(chiesti)
    assert len(O.tessere_zona(PADOVA, 30, ["agea"])["tessere"]) == 3 and len(chiesti) == fatte
    O.guasti.svuota(); P.limiti.clear()
