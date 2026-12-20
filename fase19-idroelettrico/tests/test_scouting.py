"""Motore dello scouting e approfondimento (agente E, 18/12/2026).

Archivi SINTETICI costruiti qui (dichiarati), con gli aiuti di prova degli altri agenti:
  * rete di drenaggio dal DTM sintetico dell'agente B (`conftest.py`): asta principale verso est (bacino a monte di 50 km²),
    due affluenti da nord (colonna 100) e da sud (colonna 150), gradino di 4 m alla colonna 200;
  * portate: una cella EFAS sintetica sull'asta (54 km², 5 m³/s) e una sugli affluenti (0,4 km²), curva inventata;
  * impianti: una centrale JRC sintetica (CSV nel formato del JRC) alla colonna 260 con salto 8 m → tratto sotteso stimato
    dalla colonna 220 alla 260; confini e numeri di Terna sintetici (copertura 100 % in Emilia-Romagna);
  * corpi idrici: GeoJSON nel formato vero dello strato regionale (campi di CI_fluviali_sintesi) con l'affluente nord
    «Elevato» e l'asta «Sufficiente»;
  * AMBER: CSV con i nomi dei campi del servizio EEA (guid, type, height, cc, longitude, latitude), una traversa di 3,2 m a
    20 m dal gradino (valori inventati: il file vero non si può mettere nel repository);
  * vincoli della fase 18 (formato di fv_vincoli.archivio): parco con zona A sull'asta a monte (colonne 40–90), parco
    in zona B sull'affluente sud, fascia fluviale di 150 m su tutto, tutele PTPR art. 18 sull'affluente sud.
"""
from __future__ import annotations

import json

import pytest
import shapely
from pyproj import Transformer
from shapely.geometry import LineString, mapping

from conftest import CG, NC, NR, PASSO, R0, X0, Y0
from idro import amber, canali, corpi_idrici, impianti, rete, salti
from idro import approfondisci as AP
from idro import scouting as S
from idro.portate import GIORNI_DURATA, scrivi_celle

DA3035 = Transformer.from_crs("EPSG:3035", "EPSG:4326", always_xy=True)
A3035 = Transformer.from_crs("EPSG:4326", "EPSG:3035", always_xy=True)
CAMPI_ALTERNATIVA = {"id", "tipo", "fiume", "presa", "restituzione", "tracciato", "salto_m", "lunghezza_m", "area_km2",
                     "q_media", "q_progetto", "de", "potenza_kw", "potenza_concessione_kw", "energia_mwh",
                     "ore_equivalenti", "regime", "controlli", "classe", "punteggio"}


def pt(c: float, r: float = R0) -> tuple[float, float]:
    """lon, lat del centro della cella (riga r, colonna c) della griglia sintetica."""
    return DA3035.transform(X0 + (c + 0.5) * PASSO, Y0 - (r + 0.5) * PASSO)


def colonna(lon, lat) -> float:
    return (A3035.transform(lon, lat)[0] - X0) / PASSO - 0.5


def riquadro(c1, r1, c2, r2):
    """Poligono 4326 delle celle fra le colonne c1–c2 e le righe r1–r2."""
    g = shapely.box(X0 + c1 * PASSO, Y0 - r2 * PASSO, X0 + c2 * PASSO, Y0 - r1 * PASSO).segmentize(50)
    return shapely.transform(g, lambda co: __import__("numpy").column_stack(DA3035.transform(co[:, 0], co[:, 1])))


CURVA = [5.0 * (2.2 - 1.8 * g / 365) for g in GIORNI_DURATA]       # sintetica, decrescente, media ≈ 5 m³/s


@pytest.fixture(scope="module")
def ambiente(tmp_path_factory):
    import rasterio
    from conftest import dtm_sintetico, trasformazione
    base = tmp_path_factory.mktemp("scouting")
    dati, fvd = base / "idro", base / "fv"
    # DTM e bacini (stessi aiuti dell'agente B)
    f = base / "dtm.tif"
    with rasterio.open(f, "w", driver="GTiff", width=NC, height=NR, count=1, dtype="float32", crs="EPSG:3035",
                       transform=trasformazione(), nodata=-9999.0) as ds:
        ds.write(dtm_sintetico(), 1)
    from conftest import poligono_colonne
    from conftest import CU
    fs = [{"type": "Feature", "geometry": mapping(poligono_colonne(-5, CU)),
           "properties": {"HYBAS_ID": 2080000001, "NEXT_DOWN": 2080000002, "SUB_AREA": 50.0, "UP_AREA": 50.0}},
          {"type": "Feature", "geometry": mapping(poligono_colonne(CU, NC + 5)),
           "properties": {"HYBAS_ID": 2080000002, "NEXT_DOWN": 0, "SUB_AREA": 4.2, "UP_AREA": 54.2}}]
    hb = base / "hybas.geojson"
    hb.write_text(json.dumps({"type": "FeatureCollection", "features": fs}), encoding="utf-8")
    par = rete.parametri(area_min_km2=0.05, passo_nodi_m=50.0)
    r = rete.costruisci("emilia-romagna", hb, dtm=f, dest=dati, lavoro=base / "lavoro", riquadro=(10, 44, 13, 45), par=par)
    assert r["mancano"] == 0
    # portate (sintetiche)
    scrivi_celle(dati / "portate_efas.sqlite", {"id": "efas"}, [
        {"lon": pt(200)[0], "lat": pt(200)[1], "area_ups_km2": 54.0, "q_media": 5.0, "durata": CURVA,
         "mensili": [8, 8, 7, 6, 5, 3, 2, 2, 3, 5, 7, 8], "anni": "1992-2025"},
        {"lon": pt(100, 40)[0], "lat": pt(100, 40)[1], "area_ups_km2": 0.4, "q_media": 0.04,
         "durata": [v * 0.008 for v in CURVA], "mensili": [0.04] * 12, "anni": "1992-2025"}])
    # impianti: centrale sintetica nel formato del CSV JRC, confini e Terna sintetici
    lon, lat = pt(260)
    j = base / "jrc.csv"
    j.write_text("id,name,installed_capacity_MW,pumping_MW,type,country_code,lat,lon,dam_height_m,volume_Mm3,"
                 f"storage_capacity_MWh,avg_annual_generation_GWh,pypsa_id,GEO,WRI\nH900,Centrale Prova,0.2,,HROR,IT,"
                 f"{lat:.7f},{lon:.7f},8,,,,,,\n", encoding="utf-8")
    terna = base / "terna.csv"
    terna.write_text("# numeri SINTETICI delle prove\nregione,impianti_idro\nEmilia Romagna,1\n", encoding="utf-8")
    impianti.costruisci(dest=dati, jrc=j, regioni=[("Emilia-Romagna", shapely.box(11.0, 44.3, 11.7, 44.8))], terna=terna)
    # corpi idrici (formato vero dello strato regionale, valori sintetici)
    ci = base / "ci.geojson"
    feats = [{"type": "Feature", "properties": {"thematicId": "IT08TEST_NORD", "Asta_fluviale": "Rio Nord",
                                                 "Natura_C_I_": "Naturale", "Stato_Potenziale_Ecologico_PdG_2021": "Elevato"},
              "geometry": mapping(LineString([pt(100, 0), pt(100, R0 - 3)]))},
             {"type": "Feature", "properties": {"thematicId": "IT08TEST_ASTA", "Asta_fluviale": "Torrente Prova",
                                                 "Natura_C_I_": "Naturale", "Stato_Potenziale_Ecologico_PdG_2021": "Sufficiente"},
              "geometry": mapping(LineString([pt(0), pt(NC - 1)]))}]
    ci.write_text(json.dumps({"type": "FeatureCollection", "features": feats}), encoding="utf-8")
    corpi_idrici.costruisci(ci, dati)
    # AMBER (struttura dei campi EEA, valori sintetici): traversa di 3,2 m a 20 m dal gradino, più una diga isolata
    ga = next(g for g in salti.leggi_rete(dati / "rete_emilia-romagna.sqlite").gradini if abs(colonna(g["lon"], g["lat"]) - CG) < 6)
    x, y = A3035.transform(ga["lon"], ga["lat"])
    alon, alat = DA3035.transform(x + 12, y + 16)
    ilon, ilat = pt(120, 20)
    am = base / "amber.csv"
    am.write_text(f"guid,type,height,h_class,cc,longitude,latitude\nAMB-PROVA-1,weir,3.2,2-5,IT,{alon:.7f},{alat:.7f}\n"
                  f"AMB-PROVA-2,dam,12,10+,IT,{ilon:.7f},{ilat:.7f}\nAMB-FR,weir,2,,FR,5.0,45.0\n", encoding="utf-8")
    amber.costruisci(am, dati)
    # vincoli della fase 18 (formato fv_vincoli.archivio)
    fv = S.importa_fv()
    from fv_vincoli.archivio import scrivi_archivio
    info = {"fonte": "sintetico", "licenza": "CC BY 4.0"}
    scrivi_archivio(fvd / "aree_protette.sqlite", {**info, "id": "aree_protette"}, [
        (riquadro(40, 60, 90, 100), "Parco regionale Prova – zona A", "parco regionale", {"zona": "A"}),
        (riquadro(140, 82, 160, 160), "Parco regionale Prova", "parco regionale", {"zona": "B"})])
    scrivi_archivio(fvd / "paesaggio_142_acque.sqlite", {**info, "id": "paesaggio_142_acque"},
                    [(riquadro(0, 0, NC, NR), "Fascia di 150 m", "fiume", {})])
    scrivi_archivio(fvd / "er_tutele_ptpr.sqlite", {**info, "id": "er_tutele_ptpr"},
                    [(riquadro(140, 82, 160, 160), "PTPR/PTCP Invasi ed alvei", "art. 18", {"articolo": "18"})])
    assert fv is not None
    return {"dati": dati, "fv": fvd, "gradino": ga, "amber": (alon, alat), "amber_isolata": (ilon, ilat)}


def rete_elettrica(lon, lat):
    return {"disponibile": True, "piu_vicina": {"nome": "CP Prova", "codice_cp": "CP0001", "distanza_m": 3200,
                                                "livello": "VERDE", "inversione": False}, "fonti": ["sintetica"]}


AREA = None


def _area():
    return mapping(riquadro(5, 0, NC - 5, NR))


@pytest.fixture(scope="module")
def risposta(ambiente):
    return S.analizza(_area(), {"regione": "Emilia-Romagna", "tipo_area": "poligono"}, ambiente["dati"],
                      dati_fv=ambiente["fv"], rete_elettrica=rete_elettrica)


def _ctrl(a, cid):
    return next(c for c in a["controlli"] if c["id"] == cid)


def _per_colonna(r, tipo, c1, c2, r1=0, r2=NR):
    out = []
    for a in r["alternative"]:
        if a["tipo"] != tipo:
            continue
        x, y = A3035.transform(*a["presa"])
        c, rr = (x - X0) / PASSO, (Y0 - y) / PASSO
        if c1 <= c <= c2 and r1 <= rr <= r2:
            out.append(a)
    return out


# ------------------------------------------------------------------------------------------------ risposta
def test_copertura_al_massimo_100(ambiente, monkeypatch):
    """(20/12/2026, Paolo) Più impianti localizzati che nel conteggio di Terna (Emilia-Romagna 237 su 225 con Arpae):
    la copertura dell'analisi è 1, non 1,05."""
    vera = S.impianti.copertura

    def piena(archivio, regione=None):
        c = vera(archivio, regione)
        return {**c, "localizzati": 237, "terna": 225, "quota": 237 / 225} if isinstance(c, dict) else c
    monkeypatch.setattr(S.impianti, "copertura", piena)
    r = S.analizza(_area(), {"regione": "Emilia-Romagna", "tipo_area": "poligono"}, ambiente["dati"],
                   dati_fv=ambiente["fv"], rete_elettrica=rete_elettrica)
    assert r["sfruttamento"]["copertura"] == 1.0


def test_formato_della_risposta(risposta):
    r = risposta
    assert r["versione"] == 1 and r["regione"] == "Emilia-Romagna" and r["lettura"] == "prudente"
    assert {"area_km2", "parametri", "alternative", "sfruttamento", "avvisi", "licenze", "fonti"} <= set(r)
    assert r["parametri"]["H_min_m"] == 5.0 and r["parametri"]["P_min_kw"] == 50.0
    assert r["alternative"]
    for a in r["alternative"]:
        assert CAMPI_ALTERNATIVA <= set(a), a["id"]
        assert [c["id"] for c in a["controlli"]] == [f"H{i}" for i in range(1, 12)]
        for c in a["controlli"]:
            assert c["esito"] in S.ESITI and set(c["letture"]) == {"norma", "prudente"}
            assert c["esito"] == c["letture"]["prudente"]
        assert a["classe"] in S.CLASSI and a["classe"] == a["classi"]["prudente"]
    s = r["sfruttamento"]
    assert s["potenza_nota_mw"] == pytest.approx(0.2) and s["copertura"] == pytest.approx(1.0)
    assert s["indice"] is not None and 0 < s["indice"] < 1
    assert any("Acquedotti" in x for x in r["avvisi"])        # tipo D: solo voce informativa
    json.dumps(r)                                             # tutto serializzabile


def test_gradino_confermato_da_amber_senza_geometrie(risposta, ambiente):
    a = next(x for x in risposta["alternative"] if x["tipo"] == "A" and x.get("origine") == "gradino_dtm"
             and abs(colonna(*x["posizione"]) - CG) < 6)
    assert a["confermato"] and a["conferma"]["esito"] == "traversa censita, 3,2 m, fonte AMBER"
    assert a["salto_m"] == 3.2 and a["salto_dtm_m"] > 3.5
    assert set(a["conferma"]) == {"tipo", "tipo_it", "altezza_m", "distanza_m", "esito", "fonte"}
    assert _ctrl(a, "H1")["esito"] == "ok" and _ctrl(a, "H8")["esito"] == "ok" and _ctrl(a, "H8")["favorisce"]
    # nessuna coordinata, nessun id AMBER nella risposta
    testo = json.dumps(risposta)
    for lon, lat in (ambiente["amber"], ambiente["amber_isolata"]):
        assert f"{lon:.5f}" not in testo and f"{lat:.5f}" not in testo
    assert "AMB-PROVA" not in testo and "guid" not in testo
    assert any("AMBER" in x and "non mostrati" in x for x in risposta["avvisi"])
    assert any(f["id"] == "amber" and not f["mostrabile"] for f in risposta["fonti"])
    # la salto esistente confermato è idoneo in tutte e due le letture (impianto noto a 600 m, sotteso non toccato)
    assert a["classi"] == {"norma": "idonea speditiva", "prudente": "idonea speditiva"}, a["controlli"]
    assert _ctrl(a, "H7")["esito"] == "segnala" and "150 m" in _ctrl(a, "H7")["motivo"]
    assert _ctrl(a, "H10")["esito"] == "ok" and _ctrl(a, "H11")["esito"] == "non_disponibile"
    assert a["potenza_kw"] >= 50 and a["energia_mwh"] > 0 and a["regime"]["fer_x"] == "accesso diretto"


def test_tratto_sotteso_esclude(risposta):
    # derivazioni sull'asta che passano sul tratto sotteso dalla centrale (colonne 220–260)
    sottese = [a for a in risposta["alternative"] if a["tipo"] == "B" and colonna(*a["presa"]) <= 255
               and colonna(*a["restituzione"]) >= 225 and abs(A3035.transform(*a["presa"])[1] - (Y0 - (R0 + 0.5) * PASSO)) < 50]
    assert sottese
    for a in sottese:
        assert _ctrl(a, "H3")["esito"] == "esclude" and a["classe"] == "non idonea"


def test_era_elevato_sempre_non_idonea(risposta):
    nord = _per_colonna(risposta, "B", 95, 105, 0, R0 - 5)
    assert nord, "nessuna derivazione sull'affluente nord"
    for a in nord:
        h4 = _ctrl(a, "H4")
        assert h4["letture"] == {"norma": "esclude", "prudente": "esclude"} and "elevato" in h4["motivo"]
        assert a["classi"] == {"norma": "non idonea", "prudente": "non idonea"}


def test_parco_zona_a_e_letture(risposta):
    monte = _per_colonna(risposta, "B", 40, 88, R0 - 3, R0 + 3)
    assert monte
    for a in monte:
        assert _ctrl(a, "H6")["letture"] == {"norma": "esclude", "prudente": "esclude"}
    sud = _per_colonna(risposta, "B", 145, 155, R0 + 5, NR)
    for a in sud:
        h6 = _ctrl(a, "H6")
        assert h6["letture"] == {"norma": "condiziona", "prudente": "esclude"}, h6
        assert a["classi"]["prudente"] == "non idonea" and a["classi"]["norma"] in ("da verificare", "non idonea")
        assert _ctrl(a, "H5")["letture"]["norma"] in ("condiziona", "esclude") and "PTPR art. 18" in _ctrl(a, "H5")["motivo"]


def test_er_regole_regionali_e_de(risposta):
    b = [a for a in risposta["alternative"] if a["tipo"] == "B"]
    assert b
    for a in b:
        assert "PTA ER" in a["de"]["metodo"]
        h5 = _ctrl(a, "H5")
        assert h5["esito"] != "non_disponibile"
        assert "DGR 1793/2008" in h5["fonte"]
    # potenza minima 50 kW: le derivazioni sotto sono escluse da H2
    for a in risposta["alternative"]:
        if a.get("potenza_kw") is not None and a["potenza_kw"] < 50:
            assert _ctrl(a, "H2")["esito"] == "esclude"


def test_fuori_er_de_20_e_h5_non_disponibile(ambiente):
    r = S.analizza(_area(), {"regione": "Toscana", "lettura": "norma", "tipi": ["A", "B"]}, ambiente["dati"],
                   dati_fv=ambiente["fv"], rete_elettrica=rete_elettrica)
    assert r["regione"] == "Toscana" and r["lettura"] == "norma"
    a = next(x for x in r["alternative"] if x["q_media"])
    assert a["de"]["mensile"] == [pytest.approx(0.2 * a["q_media"], rel=1e-3)] * 12
    assert _ctrl(a, "H5")["esito"] == "non_disponibile"
    assert all(x["classe"] != "idonea speditiva" for x in r["alternative"])
    assert any("regione pilota" in x for x in r["avvisi"])


def test_senza_archivi_non_disponibile(tmp_path):
    r = S.analizza(_area(), {"tipo_area": "comune"}, tmp_path, dati_fv=tmp_path)
    assert r["alternative"] == [] and any("rete di drenaggio" in x for x in r["avvisi"])


def test_area_massima_un_comune():
    grande = mapping(shapely.box(10.0, 44.0, 10.4, 44.4))          # ~1.400 km²
    with pytest.raises(S.AreaNonAmmessa, match="300"):
        S.analizza(grande, {"tipo_area": "poligono"}, "/non/esiste")
    with pytest.raises(S.AreaNonAmmessa, match="comune"):
        S.analizza(mapping(shapely.box(10.0, 44.0, 10.01, 44.01)), {"tipo_area": "provincia"}, "/non/esiste")
    r = S.analizza(grande, {"tipo_area": "comune", "nome_area": "Comune grande"}, "/non/esiste")
    assert r["area"] == {"tipo": "comune", "km2": r["area_km2"], "nome": "Comune grande"}
    c = S.analizza(mapping(shapely.box(10.0, 44.0, 10.05, 44.05)), {"tipo_area": "cabina", "cod_ac": "AC001"}, "/non/esiste")
    assert c["area"] == {"tipo": "cabina", "km2": c["area_km2"], "cod_ac": "AC001"}     # mai il poligono GSE
    assert "coordinates" not in json.dumps(c["area"])


def test_parametri_modificabili_e_controlli():
    p = S.parametri({"H_min_m": 3, "P_min_kw": 20, "lettura": "norma", "sconosciuto": 1})
    assert p["H_min_m"] == 3.0 and p["P_min_kw"] == 20.0 and "sconosciuto" not in p
    with pytest.raises(ValueError):
        S.parametri({"lettura": "altra"})
    with pytest.raises(ValueError):
        S.parametri({"rendimento": 1.5})


def test_regime_casi_soglia():
    R = S.regime
    assert R(100, 120, "B")["titolo"].startswith("PAS (all. B lett. i,")
    assert R(100.1, 120, "B")["titolo"].startswith("AU")
    assert R(250, 300, "C")["titolo"].startswith("PAS (all. B lett. i-quater")
    assert R(251, 300, "C")["titolo"].startswith("AU")
    assert R(600, 700, "D")["titolo"].startswith("PAS (all. B lett. i-bis")
    assert R(200, 200, "D")["titolo"].startswith("PAS (all. B lett. i-ter")
    assert R(400, 400, "D")["titolo"].startswith("AU")
    assert R(5000, 5000, "E")["titolo"].startswith("attività libera")
    assert R(2500, 3000, "B")["derivazione"] == "piccola" and R(2500, 3000.1, "B")["derivazione"] == "grande"
    assert R(1000, 1000, "B")["fer_x"] == "accesso diretto" and R(1000.1, 1000.1, "B")["fer_x"] == "asta"
    assert R(None, None, "C")["titolo"].startswith("da definire")


def test_classe_dagli_esiti():
    c = lambda i, e: {"id": i, "letture": {"norma": e, "prudente": e}}       # noqa: E731
    assert S.classe([c("H1", "ok"), c("H10", "non_disponibile")], "norma") == "idonea speditiva"
    assert S.classe([c("H1", "ok"), c("H4", "non_disponibile")], "norma") == "da verificare"
    assert S.classe([c("H1", "segnala"), c("H7", "condiziona")], "norma") == "da verificare"
    assert S.classe([c("H1", "ok"), c("H4", "esclude")], "norma") == "non idonea"


def test_economia_solo_con_valori_dell_utente(ambiente):
    r = S.analizza(_area(), {"regione": "Emilia-Romagna", "tipi": ["A"], "costo_eur_kw": 4000, "ricavo_eur_mwh": 100},
                   ambiente["dati"], dati_fv=ambiente["fv"])
    a = next(x for x in r["alternative"] if x.get("energia_mwh"))
    e = a["economia"]
    assert e["nota"] == "valori inseriti dall'utente"
    assert e["investimento_eur"] == round(4000 * a["potenza_kw"]) and e["ricavo_annuo_eur"] == round(100 * a["energia_mwh"])
    r2 = S.analizza(_area(), {"regione": "Emilia-Romagna", "tipi": ["A"]}, ambiente["dati"], dati_fv=ambiente["fv"])
    assert all("economia" not in x for x in r2["alternative"])


def test_tipi_e_f_c(ambiente, tmp_path):
    r = S.analizza(_area(), {"regione": "Emilia-Romagna", "tipi": ["E"]}, ambiente["dati"], dati_fv=ambiente["fv"])
    e = r["alternative"]
    assert len(e) == 1 and e[0]["tipo"] == "E" and e[0]["potenza_nota_kw"] == 200.0
    assert e[0]["regime"]["titolo"].startswith("attività libera") and e[0]["classe"] == "da verificare"
    # canali (tipo C) dal campione vero di Overpass (Bologna): salti sui canali nell'area
    canali.costruisci(__import__("pathlib").Path(__file__).parent / "campioni" / "overpass_canali_bologna.json", tmp_path)
    for f in ("impianti.sqlite", "impianti_osm.sqlite"):
        if (ambiente["dati"] / f).exists():
            (tmp_path / f).write_bytes((ambiente["dati"] / f).read_bytes())
    bo = mapping(shapely.box(11.25, 44.47, 11.36, 44.52))
    r = S.analizza(bo, {"regione": "Emilia-Romagna", "tipi": ["C"]}, tmp_path)
    cc = r["alternative"]
    assert cc and all(a["tipo"] == "C" for a in cc)
    scaletta = [a for a in cc if a.get("nome") == "Paraporto Scaletta"]
    assert scaletta and scaletta[0]["fiume"] == "Canale di Reno" and scaletta[0]["opera"] == "chiusa"
    assert _ctrl(scaletta[0], "H2")["esito"] == "non_disponibile" and scaletta[0]["classe"] != "idonea speditiva"
    assert scaletta[0]["regime"]["titolo"].startswith("da definire")
    assert r["licenze"] and any("OpenStreetMap" in f["nome"] for f in r["fonti"])


# ------------------------------------------------------------------------------------------------ lettori
def test_corpi_idrici_campione_vero(tmp_path):
    from pathlib import Path
    f = Path(__file__).parent / "campioni" / "ci_er_estratto.geojson"
    r = corpi_idrici.costruisci(f, tmp_path)
    assert r["corpi_idrici"] == 7
    elevato = corpi_idrici.stato(tmp_path, "IT081101010000001_IR")
    assert elevato["stato_ecologico"] == "elevato" and elevato["natura"] == "naturale"
    assert corpi_idrici.stato(tmp_path, "IT080120090000001ER")["stato_ecologico"] == "buono"
    assert corpi_idrici.stato(tmp_path, "IT03POSEPMCA1LO")["natura"] == "artificiale"
    assert corpi_idrici.stato(tmp_path, "IT00-I019T_TAVOLLO_TR01-A")["natura"] == "fortemente modificato"
    assert corpi_idrici.stato(tmp_path, "IT07RW2081LI")["stato_ecologico"] is None
    assert corpi_idrici.stato_normale("Buono ") == "buono" and corpi_idrici.stato_normale("") is None
    assert corpi_idrici.stato(tmp_path / "non_esiste") is None


def test_amber_lettore_e_colonne(tmp_path):
    f = tmp_path / "a.csv"
    f.write_text("guid;type;height;cc;longitude;latitude\nG1;weir;0;IT;11,1;44,5\nG2;Ramp/Bed sill;1.5;IT;11.2;44.5\n"
                 "G3;dam;30;AT;11.3;46.5\n", encoding="utf-8")
    el = amber.leggi(f)
    assert [x["id"] for x in el] == ["G1", "G2"] and el[0]["altezza_m"] is None and el[1]["tipo"] == "ramp/bed sill"
    g = tmp_path / "b.csv"
    g.write_text("codice,x_utm\n1,650000\n", encoding="utf-8")
    with pytest.raises(ValueError, match="x_utm"):
        amber.leggi(g)
    assert amber.esito_testo({"tipo": "dam", "altezza_m": 12.0}) == "diga censita, 12,0 m, fonte AMBER"
    r = amber.costruisci(f, tmp_path)
    assert r["sbarramenti"] == 2 and amber.info(tmp_path)["mostrabile"] == "false"


def test_canali_campione_vero():
    from pathlib import Path
    el = canali.leggi_osm(Path(__file__).parent / "campioni" / "overpass_canali_bologna.json")
    salti_ = [x for x in el if x[2] != "canale"]
    nomi = {x[1]: x[3]["canale"] for x in salti_}
    assert nomi["Paraporto Scaletta"] == "Canale di Reno" and nomi["Sgrigliatore"] == "Canale di Reno"
    # la Chiusa di Casalecchio è la traversa sul Reno (fiume) che alimenta il canale: a 59 m dal canale, non è un salto
    # del canale (tipo C) ma un salto esistente del fiume (tipo A)
    assert "Chiusa di Casalecchio" not in nomi
    assert {x[2] for x in salti_} <= {"traversa", "chiusa", "diga", "paratoia", "salto"}
    assert "out tags geom" in canali.query((11.25, 44.47, 11.36, 44.52))


# ------------------------------------------------------------------------------------------------ approfondimento
def test_approfondisci(risposta, ambiente):
    a = next(x for x in risposta["alternative"] if x["tipo"] == "A" and x.get("confermato") and x.get("energia_mwh"))
    r = AP.approfondisci(a, {"regione": "Emilia-Romagna"}, ambiente["dati"], dati_fv=ambiente["fv"],
                         rete_elettrica=rete_elettrica)
    alt = r["alternativa"]
    assert alt["classe"] == a["classe"] and alt["potenza_kw"] == pytest.approx(a["potenza_kw"])
    assert r["profilo"]["punti"] and r["profilo"]["salto_m"] > 0
    assert len(r["curva_durata"]) == 37 and all(c["q_turbinata"] <= alt["q_progetto"] + 1e-9 for c in r["curva_durata"])
    assert len(r["mesi"]) == 12 and r["mesi"][0]["mese"] == "gennaio" and r["mesi"][0]["de"] is not None
    assert sum(m["energia_mwh"] for m in r["mesi"]) == pytest.approx(alt["energia_mwh"], rel=1e-2)
    assert r["turbina"]["scelta"]["id"] in ("kaplan", "coclea")
    passi = [p["passo"] for p in r["iter"]]
    assert passi[0].startswith("Concessione di derivazione") and any("ERA" in p for p in passi)
    assert any("paesaggistica" in p for p in passi) and any("FER X" in p for p in passi)
    rr = r["registro_rischi"]
    assert set(rr["letture"]) == {"norma", "prudente"} and rr["righe"] == rr["letture"]["prudente"]
    assert any(x["controllo"] == "H7" for x in rr["righe"]) and any(x["controllo"] == "idrologia" for x in rr["righe"])
    json.dumps(r)


def test_approfondisci_con_dtm_fine(risposta, ambiente):
    b = next(x for x in risposta["alternative"] if x["tipo"] == "B")
    r = AP.approfondisci(b, {"regione": "Emilia-Romagna"}, ambiente["dati"], dati_fv=ambiente["fv"],
                         dtm_fine=lambda lon, lat: __import__("numpy").full(len(lon), 100.0))
    assert r["profilo"]["fonte"] == "<lambda>"


def test_scelta_turbina():
    T = AP.scegli_turbina
    assert T(300, 0.05)["scelta"]["id"] == "pelton"
    assert T(4, 8)["scelta"]["id"] in ("kaplan", "coclea")
    assert T(2, 3)["scelta"]["id"] == "coclea"
    assert T(100, 2)["scelta"]["id"] in ("francis", "banki")
    assert T(None, 1)["scelta"] is None
    assert T(3000, 1).get("fuori_campo")


def test_comandi_registrati():
    import argparse
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="c")
    for m in (S, AP, amber, canali, corpi_idrici):
        m.aggiungi_comandi(sub)
    assert callable(ap.parse_args(["scouting", "--area", "a.geojson"]).funzione)
    assert callable(ap.parse_args(["approfondisci", "--alternativa", "a.json", "--dtm-fine", "pst"]).funzione)
    assert ap.parse_args(["amber", "--sorgente", "x.csv"]).sorgente == "x.csv"


# ------------------------------------------------------------------------- punteggio (rifatto il 19/12/2026)
def _controlli_finti(**esiti):
    return [{"id": f"H{i}", "letture": {"prudente": esiti.get(f"H{i}", "ok"), "norma": esiti.get(f"H{i}", "ok")}}
            for i in range(1, 12)]


def test_punteggio_non_si_azzera_con_i_condiziona_comuni():
    """A Bardi la formula vecchia dava 0 a quasi tutte: H3 (copertura < 70 %), H5 e H7 condizionano ogni derivazione."""
    sc = S.sezione("scouting")
    comuni = dict(H3="condiziona", H5="condiziona", H7="condiziona", H8="segnala", H9="segnala", H11="non_disponibile")
    grande = S.punteggio({"potenza_kw": 951, "ore_equivalenti": 4179}, _controlli_finti(**comuni), "prudente", sc, 50)
    medio = S.punteggio({"potenza_kw": 485, "ore_equivalenti": 4175}, _controlli_finti(**comuni, H6="condiziona"), "prudente", sc, 50)
    piccolo = S.punteggio({"potenza_kw": 87, "ore_equivalenti": 4138}, _controlli_finti(**comuni, H4="condiziona"), "prudente", sc, 50)
    assert 55 <= grande <= 80 and grande > medio > piccolo > 20


def test_punteggio_regole():
    sc = S.sezione("scouting")
    a = {"potenza_kw": 500, "ore_equivalenti": 4000}
    pulito = S.punteggio(a, _controlli_finti(), "prudente", sc, 50)
    assert pulito > S.punteggio(a, _controlli_finti(H5="condiziona"), "prudente", sc, 50) > S.punteggio(a, _controlli_finti(H5="condiziona", H7="condiziona"), "prudente", sc, 50)
    assert S.punteggio(a, _controlli_finti(H6="esclude"), "prudente", sc, 50) == 0
    # sotto la potenza minima la parte della potenza vale 0; oltre la potenza piena non cresce più
    assert S.punteggio({"potenza_kw": 30, "ore_equivalenti": 0}, _controlli_finti(), "prudente", sc, 50) == 30
    assert S.punteggio({"potenza_kw": 5000, "ore_equivalenti": 5000}, _controlli_finti(), "prudente", sc, 50) == 100
    assert S.punteggio({"potenza_kw": 9000, "ore_equivalenti": 9000}, _controlli_finti(), "prudente", sc, 50) == 100
    # presa su uno sbarramento esistente: meno ostacoli
    c = _controlli_finti(H5="condiziona", H8="segnala")
    c[7]["favorisce"] = True
    assert S.punteggio(a, c, "prudente", sc, 50) > S.punteggio(a, _controlli_finti(H5="condiziona", H8="segnala"), "prudente", sc, 50)
