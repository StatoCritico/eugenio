"""«Download anni tipo» (24/12/2026): calcolo (fase 3, meteo_storico/anno_tipo.py), formati dei file e rotte /api/anno-tipo.

  cd fase4-server && python -m pytest tests/test_anno_tipo.py -q
Giornaliero SINTETICO, niente rete. I formati EPW e TMY3 si rileggono con pvlib."""
from __future__ import annotations

import io
import json
import zipfile

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("pyarrow")
pvlib = pytest.importorskip("pvlib")
from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from meteo_storico import anno_tipo as A, anno_tipo_file as F  # noqa: E402
from servizio import anno_tipo as R, config as C, meteo, orizzonte as O, protezione as P, psicro  # noqa: E402

LAT, LON, Q = 44.06, 12.565, 11.0


def giornaliero(da=2015, a=2025) -> pd.DataFrame:
    """Undici anni inventati: stagioni, giorni sereni e coperti con memoria, anni più caldi e più freddi."""
    rng = np.random.default_rng(1)
    d = pd.date_range(f"{da}-01-01", f"{a}-12-31")
    n, g = len(d), d.dayofyear.to_numpy()
    s = A.sole(LAT, LON)
    gc = A.sereno(s, np.full(12, 3.5), Q)[0].sum(axis=1) / 1000
    k, x = np.empty(n), 0.0
    for i in range(n):
        x = 0.5 * x + rng.normal(0, 0.9)
        k[i] = 0.12 + 0.88 / (1 + np.exp(-(1.2 + 1.6 * x)))
    ghi = gc[np.minimum(g, 365) - 1] * np.minimum(k, 1.0)
    t = 14.5 - 10 * np.cos(2 * np.pi * (g - 20) / 365) + np.convolve(rng.normal(0, 2.4, n), [.5, .3, .2], "same") + (d.year - 2020) * 0.1
    e = 3 + 7 * k
    p = np.where(k < 0.4, rng.gamma(1.2, 7, n), 0)
    return pd.DataFrame({"data": d.date, "t_media": t, "t_min": t - e / 2, "t_max": t + e / 2, "ur_media": 85 - 22 * k,
                         "rad_globale_kwh_m2": ghi, "rad_diffusa_kwh_m2": ghi * (1 - 0.7 * k), "vento_medio_kmh": rng.gamma(4, 2.5, n),
                         "nuvolosita_media": 100 * (1 - k), "pioggia_mm": p, "neve_cm": np.where(t < 1, p * 0.7, 0), "gg20": 0.0, "gc24": 0.0})


@pytest.fixture(scope="module")
def st():
    return A.statistiche(giornaliero(), LAT, LON, Q)


@pytest.fixture(scope="module")
def anno(st):
    return A.genera(st, LAT, LON, chiave="099014")


# ---------------------------------------------------------------------------------------------- calcolo
def test_sole_e_cielo_sereno_contro_pvlib():
    s = A.sole(LAT, LON)
    t = pd.date_range("2023-01-01", periods=8760 * 6, freq="10min", tz="Etc/GMT-1") + pd.Timedelta(minutes=5)
    p = pvlib.solarposition.get_solarposition(t, LAT, LON)
    d = np.abs(s.sub_h.ravel() - p.elevation.to_numpy())
    assert d.max() < 0.6 and d.mean() < 0.3
    su = p.elevation.to_numpy() > 5
    az = np.abs((s.sub_az.ravel() - p.azimuth.to_numpy() + 180) % 360 - 180)
    assert np.quantile(az[su], 0.99) < 1.0
    for m in A.SERENO:
        g, dif = A.sereno(s, np.full(12, 3.0), Q, m)
        assert 7.3 < g.sum(axis=1)[171] / 1000 < 8.9 and (g >= dif - 1e-9).all() and (g[s.luce == 0] == 0).all()


def test_medie_mensili_conservate(st, anno):
    m = A.mensile(anno)
    assert len(anno) == 8760 and not anno.isna().any().any()
    assert np.allclose(m.ghi, st.gh * A.GIORNI, rtol=2e-3)
    assert np.allclose(m.t, st.t, atol=0.02)
    assert np.allclose(m.ur, st.ur, atol=1.0) and np.allclose(m.vento, st.vento, rtol=0.01)
    assert np.allclose(m.t_min, st.t_min, atol=0.9) and np.allclose(m.t_max, st.t_max, atol=0.9)


def test_ore_fisicamente_possibili(anno):
    a = anno
    assert (a.ghi >= 0).all() and (a.dhi <= a.ghi + 1e-6).all() and (a.ghi <= 1.13 * a.sereno.clip(lower=1) + 25).all()
    assert (a.ghi[a.g0h == 0] == 0).all() and (a.dni <= 1200).all()
    chiude = a.dni * np.sin(np.radians(a.h_sole)) + a.dhi
    alto = a.h_sole > 10
    assert np.abs(chiude - a.ghi)[alto].max() < 0.06 * a.ghi[alto].max()
    assert a.ur.between(0, 100).all() and (a.td <= a.t + 0.05).all() and (a.vento >= 0).all() and a.nubi.between(0, 8).all()
    ore = a.groupby("ora").t.mean()
    assert 13 <= ore.idxmax() <= 16 and 4 <= ore.idxmin() <= 8
    assert np.abs(np.diff(a.t)).max() < 12                       # nessun gradino, neppure a mezzanotte


def test_giorni_come_quelli_veri(st, anno):
    """Distribuzione e persistenza dei giorni di sole vicine a quelle del comune."""
    g = giornaliero()
    s = A.sole(LAT, LON)
    g0 = s.g0h.sum(axis=1) / 1000
    t = pd.DatetimeIndex(pd.to_datetime(g.data))
    vero = g.rad_globale_kwh_m2.to_numpy() / g0[np.minimum(t.dayofyear, 365) - 1]
    gen = np.concatenate([A.genera(st, LAT, LON, A.Scelte(seme=k)).ghi.to_numpy().reshape(365, 24).sum(axis=1) / 1000 / g0 for k in range(1, 7)])

    def ac(x, mese):                 # senza la media di ogni mese: un anno tipo non ha mesi più o meno soleggiati del solito
        x = x - pd.Series(x).groupby(mese).transform("mean").to_numpy()
        i = np.where(mese[1:] == mese[:-1])[0]
        return np.corrcoef(x[i + 1], x[i])[0, 1]
    assert abs(vero.std() - gen.std()) < 0.03
    assert np.abs(np.quantile(vero, [.1, .5, .9]) - np.quantile(gen, [.1, .5, .9])).max() < 0.08
    a, b = ac(vero, np.asarray(t.year * 12 + t.month)), ac(gen, np.repeat(np.arange(72), np.tile(A.GIORNI, 6)))
    assert abs(a - b) < 0.10, (a, b)


def orario(anni=3) -> pd.DataFrame:
    """Archivio orario inventato: piove solo la sera (18-22, ora solare) un giorno su tre."""
    t = pd.date_range("2022-12-31T23:00Z", periods=anni * 8760, freq="h")
    loc = t + pd.Timedelta(minutes=30)                       # etichetta = fine dell'ora; ora solare UTC+1
    piove = ((loc.dayofyear % 3 == 0) & (loc.hour >= 18) & (loc.hour < 22)).astype(float)
    rng = np.random.default_rng(3)
    return pd.DataFrame({"time": t, "wind_speed_10m": rng.gamma(4, 2.5, len(t)), "precipitation": piove * rng.gamma(2, 2, len(t))})


def test_pioggia_oraria(st, anno):
    m = A.mensile(anno)
    assert np.allclose(m.pioggia, st.pioggia, rtol=0.02, atol=0.5) and np.abs(m.giorni_pioggia - st.giorni_pioggia).max() <= 1.6
    assert any("distribuzione generica" in x for x in st.note)
    s = A.statistiche(giornaliero(), LAT, LON, Q, orario=orario())
    a = A.genera(s, LAT, LON)
    ore = a.groupby("ora").pioggia.sum()
    assert not s.note and ore[[19, 20, 21, 22]].sum() > 0.99 * ore.sum()      # le ore dei giorni veri
    assert np.allclose(A.mensile(a).pioggia, s.pioggia, rtol=0.02, atol=0.5)
    assert a.ur[a.pioggia > 1].mean() > a.ur[a.pioggia == 0].mean() + 5
    assert A.genera(s, LAT, LON, A.Scelte(modello="sereno")).pioggia.sum() == 0


def test_direzione_del_vento(st):
    n, cambi = st.direzione
    assert n.shape == (12, 8, 3, 16) and n.sum() > 80000 and cambi.shape == (3, 33) and (np.diff(cambi) >= 0).all() and cambi.max() <= 180
    a = pd.concat([A.genera(st, LAT, LON, A.Scelte(seme=k)) for k in range(1, 7)])
    d = a.direzione.to_numpy()
    assert ((d >= 0) & (d <= 360)).all() and (a.vento[d == 0] < 0.3).all() and (d[a.vento >= 0.3] > 0).all()
    gen = np.bincount((np.floor(d[d > 0] / 22.5 + 0.5) % 16).astype(int), minlength=16) / (d > 0).sum()
    assert np.abs(gen - n.sum((0, 1, 2)) / n.sum()).max() < 0.04
    salto = np.abs((np.diff(d) + 180) % 360 - 180)[(d[1:] > 0) & (d[:-1] > 0)]
    assert 6 < salto.mean() < 22                                              # vero a Rimini: 15°
    assert A.rosa(38.115, 13.355)[0].sum((0, 1, 2)).tolist() != n.sum((0, 1, 2)).tolist()


def test_ripetibile_e_seme(st, anno):
    assert A.genera(st, LAT, LON, chiave="099014").equals(anno)
    b = A.genera(st, LAT, LON, A.Scelte(seme=2), chiave="099014")
    assert not np.allclose(b.ghi, anno.ghi) and np.isclose(b.ghi.sum(), anno.ghi.sum(), rtol=2e-3)


def test_scelte_del_clima(st):
    G = lambda x: A.prepara(st, x, LAT)[0]                          # noqa: E731
    base, S = st.gh @ A.GIORNI, A.Scelte
    assert G(S(estremi_rad="mesi_p90")).gh @ A.GIORNI < G(S(estremi_rad="anno_p90")).gh @ A.GIORNI < base < G(S(estremi_rad="anno_p10")).gh @ A.GIORNI
    x = G(S(estremi_t="inverno_freddo_estate_calda")).t - st.t
    assert (x[[0, 1, 2, 9, 10, 11]] < 0).all() and (x[3:9] > 0).all()
    assert np.allclose(G(S(altitudine=1011.0)).t - st.t, -6.5)
    f = [np.mean(G(S(scenario=k, decennio=2090)).t - st.t) for k in ("ssp126", "ssp245", "ssp370", "ssp585")]
    assert f == sorted(f) and 0.4 < f[0] < 1.2 and 3.8 < f[3] < 5.5
    gh = tuple(np.arange(12) * 5.0 + 60)
    assert np.allclose(G(S(gh_mensile=gh)).gh * A.GIORNI, gh)
    y = G(S(periodo="storico")) if False else A.prepara(st, S(periodo="storico"), LAT, {"dt": np.full(12, -1.5), "rg": np.full(12, 0.95)})[0]
    assert np.allclose(y.t, st.t - 1.5) and np.allclose(y.gh, st.gh * 0.95)
    with pytest.raises(A.DatiInsufficienti):
        A.prepara(st, S(periodo="storico"), LAT, None)
    with pytest.raises(A.DatiInsufficienti):
        A.statistiche(giornaliero(2022, 2025), LAT, LON, Q)


def test_piano_inclinato_e_orizzonte(st):
    tot = lambda **k: A.genera(st, LAT, LON, A.Scelte(**k)).gti.sum()      # noqa: E731
    piano, sud, nord = tot(), tot(inclinazione=30), tot(inclinazione=30, azimut=180)
    assert 1.08 < sud / piano < 1.30 and nord < 0.85 * piano
    est, ovest = tot(inclinazione=90, azimut=-90), tot(inclinazione=90, azimut=90)
    a = A.genera(st, LAT, LON, A.Scelte(inclinazione=90, azimut=-90))
    assert a[a.ora <= 11].gti.sum() > 2 * a[a.ora >= 15].gti.sum() and 0.8 < est / ovest < 1.25
    for m in A.INCLINATO:
        assert 0.90 < tot(inclinazione=30, inclinato=m) / sud < 1.05, m
    b = A.genera(st, LAT, LON, A.Scelte(inclinazione=30), orizzonte=[25] * 72)
    assert b.gti.sum() < 0.9 * sud and np.allclose(b.ghi, A.genera(st, LAT, LON).ghi) and (b.ghi_orizz <= b.ghi + 1e-9).all()


@pytest.mark.parametrize("k", [dict(modello="sereno"), dict(modello="variabile"), dict(diffusa="perez"), dict(cielo="ineichen"), dict(tempo="solare"),
                               dict(situazione="citta"), dict(ore_estreme=True), dict(albedo=0.5), dict(torbidita=(3.0,) * 12)])
def test_ogni_modello_da_un_anno_intero(st, k):
    a = A.genera(A.prepara(st, A.Scelte(**k), LAT)[0], LAT, LON, A.Scelte(**k))
    assert len(a) == 8760 and not a.isna().any().any() and 1000 < a.ghi.sum() / 1000 < 2400
    if k.get("modello") == "sereno":
        assert np.allclose(a.ghi, a.sereno)
    if k.get("tempo") == "solare":
        g = a[a.mese == 6].groupby("ora").sereno.mean()
        assert abs(g[12] - g[13]) < 5


def test_scenari_file():
    d = A.scenari()
    assert set(d["scenari"]) == {"ssp126", "ssp245", "ssp370", "ssp585"} and "CC BY 4.0" in d["fonte"]
    for s in d["scenari"].values():
        assert set(s) == {str(y) for y in range(2030, 2091, 10)}
        assert all(len(v[r][c]) == 12 for v in s.values() for r in ("MED", "WCE") for c in ("dt", "rp")) and min(v["modelli_tas"] for v in s.values()) >= 25


# ---------------------------------------------------------------------------------------------- file
INFO = {"istat": "099014", "comune": "Rimini", "lat": LAT, "lon": LON, "quota": Q, "righe": ["Fonte: EuGEnio, CC BY 4.0", "prova"]}


def test_epw_e_tmy3_si_rileggono(anno):
    d, meta = pvlib.iotools.read_epw(io.StringIO(F.scrivi("epw", anno, INFO).decode()))
    assert len(d) == 8760 and meta["latitude"] == LAT and meta["TZ"] == 1.0
    assert np.allclose(d.ghi, anno.ghi_orizz, atol=0.51) and np.allclose(d.temp_air, anno.t, atol=0.051)
    assert np.allclose(d.wind_direction, anno.direzione) and np.allclose(d.liquid_precipitation_depth, anno.pioggia, atol=0.051) and d.ghi_infrared.between(120, 480).all() and d.atmospheric_pressure.between(9e4, 1.05e5).all()
    d, meta = pvlib.iotools.read_tmy3(io.StringIO(F.scrivi("tmy3", anno, INFO).decode()), map_variables=True)
    assert len(d) == 8760 and meta["TZ"] == 1.0 and np.allclose(d.dni, anno.dni_orizz, atol=0.51) and np.allclose(d.wind_speed, anno.vento, atol=0.051)
    assert np.allclose(d.wind_direction, anno.direzione) and np.allclose(d["Lprecip depth (mm)"], anno.pioggia, atol=0.051)
    assert np.allclose(d.pressure, anno.pressione / 100, atol=0.6) and np.allclose(d.relative_humidity, anno.ur, atol=0.51)


def test_csv_e_pvsyst(anno):
    t = F.scrivi("csv", anno, INFO).decode("utf-8-sig")
    d = pd.read_csv(io.StringIO(t), sep=";", decimal=",", comment="#")
    assert len(d) == 8760 and "CC BY 4.0" in t.split("\n")[0] and np.allclose(d["temperatura °C"], anno.t, atol=0.051)
    d = pd.read_csv(io.StringIO(F.scrivi("csv-en", anno, INFO).decode()), comment="#")
    assert len(d) == 8760 and {"ghi", "dhi", "dni", "gti", "temp_air", "wind_speed"} <= set(d)
    for f, n in (("giorno", 365), ("mese", 12)):
        assert len(pd.read_csv(io.StringIO(F.scrivi(f, anno, INFO).decode("utf-8-sig")), sep=";", decimal=",", comment="#")) == n
    r = F.scrivi("pvsyst", anno, INFO).decode("ascii").splitlines()
    i = next(k for k, x in enumerate(r) if x.startswith("Year,"))
    assert len(r) - i - 2 == 8760 and len(r[i + 2].split(",")) == 9 and r[i + 2].startswith("2023,1,1,0,30,0,0,")


# ---------------------------------------------------------------------------------------------- rotte
@pytest.fixture
def cl(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "DATI", tmp_path)
    monkeypatch.setattr(C, "CARTELLA_PSICRO", tmp_path / "psicro")
    monkeypatch.setattr(C, "SITO_DATI", tmp_path / "sito")
    monkeypatch.setattr(C, "SOLO_COMUNI", [])
    monkeypatch.setattr(C, "REGIONI", [])
    monkeypatch.setattr(C, "ANNO_TIPO_ORA", 60)
    pd.DataFrame({"istat": ["099014"], "nome": ["Rimini"], "lat": [LAT], "lon": [LON], "regione_cod": ["08"]}).to_parquet(tmp_path / "comuni.parquet")
    giornaliero().assign(istat="099014").to_parquet(tmp_path / "giornaliero.parquet", index=False)
    monkeypatch.setattr(psicro, "quota", lambda i, q=None: (Q, None))
    for f in (R._anno, R._statistiche, meteo._giornaliero_comune, meteo._indice):
        f.cache_clear()
    R._visti.clear()
    P.limiti.azzera() if hasattr(P.limiti, "azzera") else None
    app = FastAPI()
    app.include_router(R.router)
    return TestClient(app)


def test_rotte_riepilogo_e_file(cl):
    r = cl.get("/api/anno-tipo/099014?inclinazione=30")
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["comune"] == "Rimini" and d["anni"] == [2016, 2025] and len(d["giorni"]["t"]) == 365 and len(d["mensile"]["ghi"]) == 12
    assert d["licenza"] == "CC BY 4.0" and "UNI 10349" in d["avviso"] and d["anno"]["gti"] > d["anno"]["ghi"]
    assert len(d["vento_da"]) == 8 and abs(sum(d["vento_da"]) - 100) < 0.5 and d["anno"]["pioggia"] > 100
    for f in F.FORMATI:
        x = cl.get(f"/api/anno-tipo/099014/file?inclinazione=30&formato={f}")
        assert x.status_code == 200 and "attachment" in x.headers["content-disposition"] and len(x.content) > 800, f
    x = cl.get("/api/anno-tipo/099014/file?serie=10anni&formato=epw")
    z = zipfile.ZipFile(io.BytesIO(x.content))
    assert len(z.namelist()) == 10 and len({z.read(n) for n in z.namelist()}) == 10
    x = cl.get("/api/anno-tipo/099014/file?scenario=ssp245&decennio=2050&formato=mese")
    assert "ssp245-2050" in x.headers["content-disposition"] and "IPCC" in x.content.decode()


@pytest.mark.parametrize("q", ["periodo=20", "scenario=ssp999", "decennio=2055", "seme=11", "seme=1.5", "inclinazione=91", "inclinazione=nan", "gh=1,2,3",
                               "t=" + ",".join(["x"] * 12), "orizzonte=90", "orizzonte=90:95", "albedo=2", "periodo=storico&scenario=ssp245",
                               "gh=" + ",".join(["100"] * 12) + "&scenario=ssp245"])
def test_scelte_sbagliate_422(cl, q):
    r = cl.get(f"/api/anno-tipo/099014?{q}")
    assert r.status_code == 422 and isinstance(r.json()["detail"], str)


def test_comune_ignoto_formato_e_storico_mancante(cl):
    assert cl.get("/api/anno-tipo/000000").status_code == 404
    assert cl.get("/api/anno-tipo/099014/file?formato=doc").status_code == 422
    r = cl.get("/api/anno-tipo/099014?periodo=storico")
    assert r.status_code == 503 and "1961-1990" in r.json()["detail"]


def test_storico_dal_clima_1940(cl, tmp_path):
    b = tmp_path / "sito" / "clima" / "08"
    b.mkdir(parents=True)
    (b.parent / "regioni.json").write_text(json.dumps({"099014": "08"}))
    (b / "099014.json").write_text("{}")
    anni = range(1940, 2026)
    (b / "099014_mensili.json").write_text(json.dumps({"da": 1940, "a": 2025, "scala": {"t_media": 10, "h_glob": 10},
        "t_media": [int(100 + (20 if y >= 2000 else 0)) for y in anni for _ in range(12)], "h_glob": [(110 if y >= 2000 else 99) for y in anni for _ in range(12)]}))
    oggi, r = cl.get("/api/anno-tipo/099014").json(), cl.get("/api/anno-tipo/099014?periodo=storico").json()
    assert abs(oggi["anno"]["t"] - r["anno"]["t"] - 2.0) < 0.15 and abs(r["anno"]["ghi"] / oggi["anno"]["ghi"] - 0.9) < 0.01


def test_orizzonte_del_terreno_e_dell_utente(cl, monkeypatch):
    monkeypatch.setattr(O, "orizzonte", lambda request, lat, lon, h=0.0, direzioni=72: {"angoli": [10.0] * 72})
    d = cl.get("/api/anno-tipo/099014?terreno=1&orizzonte=90:30,95:30,100:0,85:0").json()
    assert max(d["orizzonte"]) == 30 and min(d["orizzonte"]) == 10 and d["anno"]["gti"] < d["anno"]["ghi"]


def test_limite_conta_solo_i_calcoli_nuovi(cl, monkeypatch):
    monkeypatch.setattr(C, "ANNO_TIPO_ORA", 2)
    P.limiti.__init__()
    try:
        assert [cl.get(f"/api/anno-tipo/099014?inclinazione={i}").status_code for i in (1, 2, 1, 2)] == [200] * 4
        assert cl.get("/api/anno-tipo/099014/file?inclinazione=2&formato=epw").status_code == 200
        assert cl.get("/api/anno-tipo/099014?inclinazione=3").status_code == 429
    finally:
        P.limiti.__init__()


def test_ore_in_json(cl):
    """26/12/2026, «Calcolo FV in autoconsumo»: le stesse 8.760 ore del CSV, in JSON, con gli stessi limiti."""
    r = cl.get("/api/anno-tipo/099014/ore")
    assert r.status_code == 200, r.text
    d = r.json()
    assert len(d["ghi"]) == len(d["dhi"]) == len(d["t"]) == 8760 and (d["riferimento"], d["tempo"], d["passo_ore"]) == ("inizio", "solare", 1) and not d["con_orizzonte"]
    assert d["comune"] == "Rimini" and d["licenza"] == "CC BY 4.0" and d["anni"] == [2016, 2025] and d["quota_m"] == Q
    righe = [x for x in cl.get("/api/anno-tipo/099014/file?formato=csv-en").text.lstrip("\ufeff").splitlines() if not x.startswith("#")]
    csv = pd.read_csv(io.StringIO("\n".join(righe)))
    assert np.abs(csv.ghi - np.array(d["ghi"])).max() <= 0.56 and np.abs(csv.temp_air - np.array(d["t"])).max() < 0.06
    # (30/12/2026) umidità relativa in % per il Trattamento aria: le stesse ore del CSV, in ora solare come la temperatura
    assert len(d["ur"]) == 8760 and 5 <= min(d["ur"]) and max(d["ur"]) <= 100 and np.abs(csv.relative_humidity - np.array(d["ur"])).max() <= 1
    notte, giorno = (np.array(d["ur"]).reshape(365, 24)[:, o].mean() for o in (4, 14))
    assert notte > giorno + 5 and "umidità relativa in %" in d["nota"]
    assert np.abs(sum(d["ghi"]) / 1000 - cl.get("/api/anno-tipo/099014").json()["anno"]["ghi"]) < 1
    # con l'orizzonte arriva meno sole; anno P90 più basso
    basso = cl.get("/api/anno-tipo/099014/ore?orizzonte=0:25,180:25").json()
    assert basso["con_orizzonte"] and sum(basso["ghi"]) < 0.97 * sum(d["ghi"])
    assert sum(cl.get("/api/anno-tipo/099014/ore?estremi_rad=anno_p90").json()["ghi"]) < sum(d["ghi"])
    for q in ("serie=10anni", "tempo=solare", "periodo=boh"):
        assert cl.get(f"/api/anno-tipo/099014/ore?{q}").status_code == 422, q
    assert cl.get("/api/anno-tipo/999999/ore").status_code == 404


def test_ore_contano_nel_limite_per_ip(cl, monkeypatch):
    monkeypatch.setattr(C, "ANNO_TIPO_ORA", 2)
    P.limiti.__init__()
    try:
        s = [cl.get(f"/api/anno-tipo/099014/ore?seme={i}&estremi_rad={e}").status_code
             for i, e in ((1, "media"), (2, "media"), (1, "anno_p90"), (1, "anno_p10"))]
        assert s == [200, 200, 200, 429]                                 # il seme non conta, le altre scelte sì
    finally:
        P.limiti.__init__()
