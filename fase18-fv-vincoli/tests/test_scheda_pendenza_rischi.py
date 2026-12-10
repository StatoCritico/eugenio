"""Prove del 10/12/2026 (richiesta di Paolo) sulla «Valutazione vincoli per fotovoltaico a terra»: superficie per fasce di
pendenza su un DTM sintetico piccolo, scheda riassuntiva per tema (tutti i temi presenti), registro dei rischi (una riga
per elemento che esclude, condiziona o è da verificare, con la condizione per procedere) e producibilità dallo storico
giornaliero del comune (ordine di grandezza italiano: 1.100–1.700 kWh/kWp). Nessuna rete, nessun dato di mercato."""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fv_vincoli import allegati as AL, analisi, sole  # noqa: E402
from test_allegati import REG, esito_er, esito_marche  # noqa: E402
from test_rischi import A3035, ALTAMURA, quadrato  # noqa: E402

pd = pytest.importorskip("pandas")


# ---------------------------------------------------------------------------------------------- fasce di pendenza
def _gradini(x0: float, pendenze=(2.0, 7.0, 12.0, 17.0, 30.0)):
    """DTM sintetico: cinque strisce nord-sud di 40 m, ognuna con la sua pendenza verso est (quote continue)."""
    def quote(punti, fonti):
        fonti.append("dtm")
        out = []
        for lon, lat in punti:
            x = A3035.transform(lon, lat)[0] - x0
            z, resto = 100.0, x
            for p in pendenze:
                tratto = min(max(resto, -1e9), 40.0) if resto > 0 else resto
                z += tratto * p / 100.0
                resto -= 40.0
                if resto <= 0:
                    break
            out.append(z)
        return out
    return quote


def test_fasce_di_pendenza_su_dtm_sintetico():
    t = quadrato(16.55, 40.83, 200.0)
    x0 = A3035.transform(16.55, 40.83)[0]
    sole._copia.clear()
    r = sole.analisi_terreno(t, _gradini(x0), 20.0, (15.0,))
    f = r["fasce_pendenza"]
    assert [x["etichetta"] for x in f] == ["0–5 %", "5–10 %", "10–15 %", "15–20 %", "oltre 20 %"]
    assert sum(x["quota"] for x in f) == pytest.approx(1.0, abs=0.01)
    for x in f:                                    # cinque strisce uguali: un quinto ciascuna (bordi della griglia a parte)
        assert x["quota"] == pytest.approx(0.2, abs=0.06), x
    assert sum(x["area_m2"] for x in f) == pytest.approx(40000, rel=0.02)
    assert f[-1]["quota"] == pytest.approx(r["per_soglia"][20.0]["quota"], abs=1e-3)   # stessa parte ripida degli esiti
    # riassunto per l'analisi: soglia «prudente» scelta dall'utente a 12 %: diventa un confine delle fasce
    ctx = {"lettura": "prudente", "soglia_pendenza_norma_pct": 20.0, "soglia_pendenza_prudente_pct": 12.0,
           "soglia_pendenza_pct": 12.0}
    sole._copia.clear()
    p = sole.pendenza(t, ctx, quote=_gradini(x0))
    assert p["disponibile"] and p["quota_media_m"] > 100 and 10 < p["pendenza_media_pct"] < 16
    et = [x["etichetta"] for x in p["fasce"]]
    assert "10–12 %" in et and "12–15 %" in et and et[-1] == "oltre 20 %"
    assert p["soglia_lettura_pct"] == 12.0
    assert p["oltre_lettura_quota"] == pytest.approx(sum(x["quota"] for x in p["fasce"] if x["da"] >= 12), abs=1e-3)
    assert all(x["oltre_lettura"] == (x["da"] >= 12) for x in p["fasce"])
    assert "HR-DTM-5m" in p["attribuzione"] and p["licenza"] == "CC BY 4.0"
    assert not any(k.startswith("_") for k in p)
    # senza DTM: non disponibile, con la nota
    sole._copia.clear()
    assert sole.pendenza(t, ctx, quote=lambda pt, f: [None] * len(pt))["disponibile"] is False


def test_confini_delle_fasce():
    assert sole.confini_fasce() == [5.0, 10.0, 15.0, 20.0]
    assert sole.confini_fasce((20, 15)) == [5.0, 10.0, 15.0, 20.0]
    assert sole.confini_fasce((25, 7.5)) == [5.0, 7.5, 10.0, 15.0, 20.0, 25.0]
    f = sole.fasce_pendenza(np.array([0.0, 5.0, 5.01, 20.0, 20.5]), 500.0)
    assert [x["quota"] for x in f] == [0.4, 0.2, 0.0, 0.2, 0.2]       # (da, a]: 5 % nella prima fascia, 20 % nella quarta


# ---------------------------------------------------------------------------------------------- scheda riassuntiva
def test_scheda_riassuntiva_ha_tutti_i_temi(monkeypatch, tmp_path):
    x0 = A3035.transform(16.55, 40.83)[0]
    sole._copia.clear()
    monkeypatch.setattr(sole, "quote_server", _gradini(x0))
    monkeypatch.setattr(sole, "_pvcalc", lambda p: (_ for _ in ()).throw(RuntimeError("niente rete")))
    monkeypatch.setattr(sole, "da_clima", lambda istat: None)
    monkeypatch.setattr(sole, "da_era5", lambda istat, lat, **k: None)
    r = analisi.analizza(ALTAMURA, 999.0, dati=tmp_path, lettura="norma")
    assert set(r["scheda"]) == {"norma", "prudente"}
    for l in ("norma", "prudente"):
        sc = r["scheda"][l]
        assert [x["id"] for x in sc] == [t["id"] for t in analisi.TEMI_SCHEDA]
        assert len(sc) == 8 and all(x["classe"] in analisi.CLASSI_SCHEDA and x["frase"] and x["tema"] for x in sc)
        assert all(x["classe_testo"] == analisi.CLASSI_SCHEDA[x["classe"]] for x in sc)
    temi = {x["id"]: x for x in r["scheda"]["norma"]}
    assert {"paesaggio", "ambiente", "rischi", "pendenza", "suolo", "idonee", "rete", "cumulo"} == set(temi)
    # pendenza: il 20 % del terreno oltre il 20 % (lettura «norma»), il 40 % oltre il 15 % («prudente»)
    assert temi["pendenza"]["classe"] == "da_verificare" and "oltre il 20 %" in temi["pendenza"]["frase"]
    assert r["pendenza"]["disponibile"] and len(r["pendenza"]["fasce"]) == 5
    assert "oltre il 15 %" in {x["id"]: x for x in r["scheda"]["prudente"]}["pendenza"]["frase"]
    # archivi assenti: paesaggio e rischi da verificare, mai «idonea»
    assert temi["paesaggio"]["classe"] == "da_verificare" and temi["rischi"]["classe"] == "da_verificare"
    assert temi["rete"]["classe"] == "da_verificare"                           # nessuna cabina in questa prova
    # la scheda riassume il giudizio, non lo cambia
    assert r["giudizio"] in analisi.GIUDIZI


def test_scheda_classi_dagli_esiti():
    e = {"lettura": "norma", "paesaggio_verificato": True, "tipo": "terra",
         "esiti": [{"strato": "a", "nome": "Parco", "gruppo": "ambiente", "effetto": "esclude", "esito": "interferenza", "quota": 0.7},
                   {"strato": "b", "nome": "Vincolo 136", "gruppo": "paesaggio", "effetto": "condiziona", "esito": "interferenza", "quota": 0.1},
                   {"strato": "c", "nome": "Frane", "gruppo": "rischi", "effetto": "esclude", "esito": "nessuna"},
                   {"strato": "d", "nome": "Alluvioni", "gruppo": "rischi", "effetto": "esclude", "esito": "non_disponibile"}],
         "idoneita": {"classe": "non_idonea", "motivi": ["area non idonea (prova)"],
                      "agricolo": {"fv_a_terra": "vietato", "zona_agricola": "si", "quota": 1.0, "nota": "zona agricola: FV a terra non ammesso"}},
         "rete": {"piu_vicina": {"nome": "CP X", "distanza_m": 2500, "livello": "ROSSO"}},
         "cumulo": {"fasce": [{"km": 1, "n": 0, "mwp": 0}, {"km": 10, "n": 4, "mwp": 6.0}]},
         "pendenza": {"disponibile": True, "pendenza_media_pct": 3.2, "quota_media_m": 40, "soglia_lettura_pct": 20, "oltre_lettura_quota": 0}}
    sc = {x["id"]: x for x in analisi.scheda_riassuntiva(e, "norma")}
    assert sc["ambiente"]["classe"] == "non_idonea" and "70 %" in sc["ambiente"]["frase"]
    assert sc["paesaggio"]["classe"] == "da_verificare"
    assert sc["rischi"]["classe"] == "idonea_da_confermare"                     # uno strato letto, uno mancante
    assert sc["idonee"]["classe"] == "non_idonea" and sc["suolo"]["classe"] == "non_idonea"
    assert sc["rete"]["classe"] == "da_verificare" and "2,5 km" in sc["rete"]["frase"]
    assert sc["cumulo"]["classe"] == "ordinaria" and "0 impianti FV entro 1 km" in sc["cumulo"]["frase"]
    assert sc["pendenza"]["classe"] == "idonea"


def test_scheda_non_idonea_solo_sotto_il_pezzo_minimo():
    """(10/12/2026, decisione di Paolo, scelta B) «non idonea» solo se la parte libera dal tema è sotto il pezzo minimo,
    come il giudizio: 70 % escluso su 10 ha lascia 3 ha (pezzo 2.000 m²) → da verificare; su 6.000 m² ne lascia 1.800 → non
    idonea. Senza superficie nell'esito resta la vecchia regola della metà."""
    es = [{"strato": "a", "nome": "Parco", "gruppo": "ambiente", "effetto": "esclude", "esito": "interferenza", "quota": 0.7}]
    pend = {"disponibile": True, "pendenza_media_pct": 12.0, "quota_media_m": 300, "soglia_lettura_pct": 20,
            "fasce": [{"da": 0, "a": 20, "quota": 0.4}, {"da": 20, "a": None, "quota": 0.6}]}
    base = {"lettura": "norma", "paesaggio_verificato": True, "tipo": "terra", "esiti": es, "pendenza": pend}
    def temi(**k):
        return {x["id"]: x["classe"] for x in analisi.scheda_riassuntiva({**base, **k}, "norma")}
    grande = temi(superficie_m2=100000.0, pezzo_min_m2=2000.0)
    assert grande["ambiente"] == "da_verificare" and grande["pendenza"] == "da_verificare"
    piccolo = temi(superficie_m2=6000.0, pezzo_min_m2=2000.0)
    assert piccolo["ambiente"] == "non_idonea" and piccolo["pendenza"] == "da_verificare"   # 40 % libero = 2.400 m²
    assert temi()["ambiente"] == "non_idonea"                                                # senza superficie: metà


# ---------------------------------------------------------------------------------------------- registro dei rischi
def test_registro_dei_rischi_una_riga_per_elemento():
    e = {**esito_er(), "lettura": "norma"}
    a = AL.allegati(e, REG)
    rr = a["rischi"]
    assert rr["titolo"] == "Allegato 4 – Registro dei rischi" and set(rr["letture"]) == {"norma", "prudente"}
    attesi = []
    for x in e["esiti"]:                          # stessa regola del giudizio: sul terreno esclude/condiziona/segnala,
        eff = x["effetto"]                        # vicino solo esclude/condiziona
        if (x["esito"] in ("interferenza", "fascia") and eff in ("esclude", "condiziona", "segnala")) or \
                (x["esito"] == "vicino" and eff in ("esclude", "condiziona")):
            attesi.append(x["strato"])
    righe = [r for r in rr["righe"] if r["strato"] not in ("aree_idonee", "zona_agricola")]
    assert sorted(r["strato"] for r in righe) == sorted(attesi) and len(righe) >= 4
    for r in rr["righe"]:
        assert r["rischio"] and r["fonte"] and r["condizione"].strip() and r["ufficio_nome"], r
        assert r["effetto_testo"] in ("esclude", "condiziona", "da verificare", "non idonea", "idonea da confermare")
        assert r["licenza"] in r["fonte"]
    per = {r["strato"]: r for r in righe}
    assert "Autorizzazione paesaggistica" in per["er_paesaggio_136"]["condizione"]
    assert "Soprintendenza" in per["er_paesaggio_136"]["ufficio_nome"]
    assert "Autorità di bacino" in per["er_alluvioni_pgra3_p2"]["condizione"]
    assert "fiume Po" in per["er_alluvioni_pgra3_p2"]["ufficio_nome"] and per["er_alluvioni_pgra3_p2"]["in_allegato_2"]
    assert per["er_dbtr_strade"]["condizione"].startswith("Tenere la parte coperta fuori dall'impianto")
    assert per["er_paesaggio_136"]["norma"]                                       # la norma dello strato dal registro
    assert "er_siti_contaminati" not in per and "econnextion" not in per          # vicino «da verificare», informativo
    # righe per la tabella del PDF: sei colonne
    assert all(len(x) == 6 for x in AL.righe_registro(a, "norma"))
    # aree idonee e zona agricola, quando sono condizioni
    e2 = {**esito_marche(), "lettura": "prudente", "idoneita": {"classe": "non_idonea", "motivi": ["prova"],
                                                                 "agricolo": {"fv_a_terra": "vietato"}}, "tipo": "terra"}
    rr2 = AL.allegati(e2, REG)["rischi"]
    ids = [r["strato"] for r in rr2["righe"]]
    assert "aree_idonee" in ids and "zona_agricola" in ids
    agr = next(r for r in rr2["righe"] if r["strato"] == "zona_agricola")
    assert "agrivoltaico" in agr["condizione"] and agr["effetto"] == "esclude"


def test_registro_vuoto_e_testi():
    rr = AL.registro_rischi({"esiti": [], "idoneita": {"classe": "idonea"}, "lettura": "norma"}, REG)
    assert rr["righe"] == [] and rr["nessuno"]
    d = AL.testi()
    for c in d["condizione"]:
        assert c.get("testo") and c.get("chi") and (c.get("strati") or c.get("gruppi")), c
    for x in ("PUN", "PSV", "TTF", "GME", "EEX"):                                 # niente dati di mercato nei testi
        assert all(f" {x} " not in c["testo"] for c in d["condizione"])


# ---------------------------------------------------------------------------------------------- producibilità
def _storico(lat: float, kt: float, anni=range(2013, 2026)) -> "pd.DataFrame":
    """Storico giornaliero sintetico: globale = kt × radiazione fuori atmosfera, diffusa 40 %, temperatura stagionale."""
    d = pd.date_range(f"{anni[0]}-01-01", f"{anni[-1]}-12-31", freq="D")
    n = d.day_of_year.values.astype(float)
    phi, dec = math.radians(lat), sole.declinazione(n)
    ws = np.arccos(np.clip(-math.tan(phi) * np.tan(dec), -1, 1))
    h0 = 24 / math.pi * 1.367 * (1 + 0.033 * np.cos(np.radians(360 * n / 365))) * (
        math.cos(phi) * np.cos(dec) * np.sin(ws) + ws * math.sin(phi) * np.sin(dec))
    t = 13 + (46 - lat) * 0.6 - 10 * np.cos(2 * np.pi * (n - 20) / 365)
    return pd.DataFrame({"data": d.date, "rad_globale_kwh_m2": kt * h0, "rad_diffusa_kwh_m2": 0.4 * kt * h0,
                         "t_media": t, "t_max": t + 6})


@pytest.mark.parametrize("lat,kt", [(46.4, 0.46), (44.5, 0.50), (41.9, 0.54), (38.1, 0.58)])
def test_producibilita_ordine_di_grandezza_italiano(lat, kt):
    r = sole.da_era5("000000", lat, giornaliero=_storico(lat, kt))
    assert 1100 <= r["kwh_kwp"] <= 1700, r["kwh_kwp"]
    assert r["anni"] == [2016, 2025] and r["n_anni"] == 10 and r["inclinazione"] == 30 and r["perdite_pct"] == 14
    assert r["irradiazione_piano_kwh_m2"] > r["ghi_kwh_m2"]                         # 30° verso sud guadagna sull'orizzontale
    assert len(r["kwh_kwp_mensili"]) == 12 and max(r["kwh_kwp_mensili"][4:7]) > max(r["kwh_kwp_mensili"][:1] + r["kwh_kwp_mensili"][11:])
    assert "ERA5" in r["fonte"] and "CC BY 4.0" in r["fonte"] and "Liu e Jordan" in r["metodo"]


def test_producibilita_dallo_storico_prima_di_pvgis():
    sole._copia.clear()
    chiamato = []

    def pv(p):
        chiamato.append(p)
        raise AssertionError("PVGIS non deve servire se c'è lo storico del comune")
    c = {"potenza_kwp": 999.0, "comune_istat": "072006", "centroide": None, "lettura": "prudente"}
    r = sole.producibilita(ALTAMURA, c, pvcalc=pv, orizzonte=None, quote=lambda p, f: [100.0] * len(p),
                           era5=lambda istat, lat: sole.da_era5(istat, lat, giornaliero=_storico(lat, 0.56)))
    assert not chiamato and 1100 <= r["kwh_kwp"] <= 1700
    assert r["mwh_anno"] == pytest.approx(999 * r["kwh_kwp"] / 1000, abs=0.1)
    assert r["nota"] == "Stima indicativa, non sostituisce un calcolo di producibilità."
    # senza storico: si passa a PVGIS (ripiego) e la nota resta
    from test_rischi import PVGIS
    r = sole.producibilita(ALTAMURA, c, pvcalc=lambda p: PVGIS, orizzonte=None, quote=lambda p, f: [100.0] * len(p),
                           era5=lambda istat, lat: None)
    assert r["kwh_kwp"] == pytest.approx(1469.3) and "PVGIS" in r["metodo"] and r["nota"]
    # stima per latitudine dell'analisi: anche lei con la nota
    assert "non sostituisce" in analisi.producibilita_indicativa(41.0)["nota"]


def test_storico_incompleto_e_senza_diffusa():
    g = _storico(44.5, 0.5, anni=range(2024, 2026))
    g = g[~((pd.to_datetime(g["data"]).dt.year == 2025) & (pd.to_datetime(g["data"]).dt.month == 12))]  # 2025 senza dicembre
    r = sole.da_era5("x", 44.5, giornaliero=g)
    assert r["anni"] == [2024, 2024] and r["n_anni"] == 1                           # solo gli anni con almeno 360 giorni
    r2 = sole.da_era5("x", 44.5, giornaliero=_storico(44.5, 0.5).drop(columns="rad_diffusa_kwh_m2"))
    assert 1100 <= r2["kwh_kwp"] <= 1700                                              # diffusa stimata (Erbs)
    assert sole.da_era5("x", 44.5, giornaliero=g.iloc[:100]) is None                 # nessun anno completo
