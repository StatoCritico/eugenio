"""Impianti e derivazioni esistenti (agente D): lettura JRC e OSM su campioni VERI (tests/campioni), fusione dei
doppioni, archivi, copertura e soglia, lettore configurabile, presa stimata sulla rete sintetica dell'agente B.

Campioni veri, scaricati il 18/12/2026:
  * `jrc_estratto.csv`: 14 righe del CSV JRC (commit 3e8a837), fra cui Suviana, Bargi, Le Piane, Bilancino, quattro
    righe italiane a 0 MW («Contributo …»), Chievo (coordinate con 2 decimali), Solkan (SI, vicino al confine),
    Dravograd (SI, lontano) e Kellerberg (AT, due righe doppie);
  * `overpass_suviana.json`: risposta di ovp.dresel.systems per il riquadro 10,95–11,25 E × 44,05–44,25 N (Suviana,
    Bargi, Pavana, Le Piane) con la query di `query_overpass`;
  * `overpass_dismessi_it.json`: risposta per disused/abandoned:power in tutta Italia (65 oggetti, 12 idroelettrici).
Sintetici (dichiarati): i confini regionali (riquadri grossolani), i numeri di Terna delle prove (scritti nella cartella
temporanea, MAI nel CSV del repository) e la tabella «tipo IAR-HP» (struttura inventata solo per provare il lettore
configurabile: i nomi veri delle colonne non si sono potuti leggere).
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest
import shapely
from pyproj import Transformer

from conftest import PASSO, R0, X0, Y0
from idro import impianti as I

CAMPIONI = Path(__file__).resolve().parent / "campioni"
JRC = CAMPIONI / "jrc_estratto.csv"
OSM = CAMPIONI / "overpass_suviana.json"
OSM_DISMESSI = CAMPIONI / "overpass_dismessi_it.json"
DA3035 = Transformer.from_crs("EPSG:3035", "EPSG:4326", always_xy=True)

# confini regionali SINTETICI (riquadri grossolani): bastano per regione, copertura e distanza dal confine
REGIONI = [("Emilia-Romagna", shapely.box(9.2, 43.7, 12.8, 45.1)), ("Toscana", shapely.box(9.6, 42.2, 12.4, 43.7)),
           ("Friuli-Venezia Giulia", shapely.box(12.3, 45.6, 13.92, 46.65)), ("Piemonte", shapely.box(6.6, 44.0, 9.2, 46.5)),
           ("Marche", shapely.box(12.8, 42.6, 13.95, 43.97)), ("Veneto", shapely.box(10.6, 44.8, 12.3, 46.6))]


def _per_id(el):
    return {e["id_fonte"]: e for e in el}


# ------------------------------------------------------------------------------------------------------ JRC
def test_jrc_opere_salto_posizioni_e_paesi():
    el = I.leggi_jrc(JRC, I.Regioni(REGIONI))
    d = _per_id(el)
    # 10 righe italiane + Solkan (SI, ~1 km dal confine) + Kellerberg (AT, due righe); Dravograd (SI, ~80 km) fuori
    assert sum(1 for e in el if e["attributi"]["paese"] == "IT") == 10
    assert "H1111" in d and "H1212" not in d and {"H1245", "H1262"} <= set(d)
    # righe italiane a 0 MW («Contributo …»): opere idrauliche, non centrali, senza potenza
    opere = {k for k, e in d.items() if e["tipo"] == "opera_idraulica"}
    assert opere == {"H3686", "H3688", "H3689", "H3696"}
    assert all("potenza_mw" not in d[k]["attributi"] for k in opere)
    # dam_height_m = salto nominale
    assert d["H10"]["attributi"]["salto_m"] == 130 and d["H10"]["attributi"]["tipo_impianto"] == "HPHS"
    assert d["H159"]["tipo"] == "centrale" and d["H159"]["attributi"]["potenza_mw"] == 330
    assert "salto_m" not in d["H159"]["attributi"]
    # coordinate condivise (Marche-1 (1) e (2)) e coordinate con 2 decimali (Chievo 45.45)
    assert d["H3688"]["attributi"]["posizione"] == "approssimata (coordinate condivise)"
    assert d["H3689"]["attributi"]["posizione"] == "approssimata (coordinate condivise)"
    assert d["H1159"]["attributi"]["posizione"] == "approssimata"
    assert d["H10"]["attributi"]["posizione"] == "esatta"
    assert all(e["attributi"]["licenza"] == "CC BY 4.0" for e in el)


def test_jrc_senza_confini_solo_italia():
    el = I.leggi_jrc(JRC, None)
    assert {e["attributi"]["paese"] for e in el} == {"IT"} and len(el) == 10


# ------------------------------------------------------------------------------------------------------ OSM
def test_osm_tipi_dal_campione_vero():
    el = I.leggi_osm(OSM)
    from collections import Counter
    c = Counter(e["tipo"] for e in el)
    # 5 power=plant + 3 power=generator idroelettrici, 34 traverse + 10 dighe, 12 mulini + 2 mulini dismessi
    assert c == {"centrale": 8, "sbarramento": 44, "mulino": 14}
    d = _per_id(el)
    assert d["w1220030460"]["attributi"]["potenza_mw"] == 330 and d["w1220030460"]["attributi"]["tipo_impianto"] == "HPHS"
    assert d["r14593078"]["nome"] == "Centrale di Suviana" and d["r14593078"]["attributi"]["tipo_impianto"] == "HDAM"
    assert d["r14593079"]["tipo"] == "sbarramento" and d["r14593079"]["attributi"]["oggetto"] == "dam"
    # «Centrale di Bargi» (power=generator) a 349 m dalla centrale di Bargi (power=plant): parte della stessa centrale
    assert d["w259565911"]["attributi"]["doppione_di"] == "osm:w1220030460"
    assert sum(1 for e in el if e["tipo"] == "mulino" and e["attributi"].get("stato") == "dismesso") == 2
    assert all(e["attributi"]["licenza"] == "ODbL 1.0" for e in el)


def test_osm_dismessi_solo_idroelettrici():
    el = I.leggi_osm(OSM_DISMESSI)
    d = _per_id(el)
    # 65 oggetti disused/abandoned:power in Italia: tengo solo gli idroelettrici (niente nafta, nucleare, carbone)
    assert {e["tipo"] for e in el} == {"dismesso"}
    assert d["r16835297"]["tipo"] == "dismesso" and "Temù" in d["r16835297"]["nome"]
    assert d["n1218587085"]["tipo"] == "dismesso" and d["n2393002712"]["tipo"] == "dismesso"
    # power=plant idroelettrica con disused=yes (asta Malnisio – Giais – Partidor): dismessa anche lei
    assert d["r14654269"]["tipo"] == "dismesso"
    assert len(el) == 13          # 12 con *source=hydro più uno con «idroelettrica» nel nome


def test_potenza_osm():
    assert I._potenza_osm("330 MW") == 330 and I._potenza_osm("500 kW") == 0.5 and I._potenza_osm("1,5 MW") == 1.5
    assert I._potenza_osm("yes") is None and I._potenza_osm("") is None


# ------------------------------------------------------------------------------------------------------ fusione
def test_fusione_jrc_osm():
    el = I.leggi_jrc(JRC, I.Regioni(REGIONI)) + I.leggi_osm(OSM)
    gruppi = I.fondi(el)
    per = {g["chiave"]: [m["chiave"] for m in g["membri"]] for g in gruppi}
    # Bargi: 330 MW in entrambe, 7 m → un impianto, JRC principale
    assert per["jrc:H159"] == ["jrc:H159", "osm:w1220030460"]
    # Le Piane: 10 MW in entrambe ma 7,1 km (coordinate JRC lontane): stesso nome → fusi con la regola dei nomi
    assert per["jrc:H1756"] == ["jrc:H1756", "osm:w1194306519"]
    # Suviana: JRC 27 MW, OSM senza potenza a 5,4 km, stesso nome → fusi
    assert per["jrc:H1202"] == ["jrc:H1202", "osm:r14593078"]
    # Kellerberg: due righe JRC uguali (25 MW, ~100 m) → una
    assert per["jrc:H1245"] == ["jrc:H1245", "jrc:H1262"]
    # Pavana resta da sola (nessuna fonte CC BY), le opere idrauliche non si fondono mai
    assert per["osm:w1558073351"] == ["osm:w1558073351"]
    assert all(len(m) == 1 for k, m in per.items() if k in ("jrc:H3688", "jrc:H3689"))


def _e(fonte, idf, lon, lat, mw=None, nome="", tipo="centrale"):
    return I._elemento(fonte, idf, tipo, lon, lat, nome, potenza_mw=mw, posizione="esatta")


def test_fusione_regole_potenza_e_nomi():
    # a ~500 m (0,0065° di longitudine a 44° N)
    base = _e("jrc", "A", 11.0, 44.0, 10.0, "Centrale Alfa")
    casi = {
        "potenza_entro_20": _e("gem", "B", 11.0065, 44.0, 8.5, "Beta"),            # 15 % → fusa
        "potenza_fuori_20": _e("gem", "C", 11.0065, 44.0, 7.0, "Alfa"),            # 30 % → no, anche con lo stesso nome
        "senza_potenza_nome": _e("osm", "D", 11.0065, 44.0, None, "Impianto idroelettrico Alfa"),   # nome simile → sì
        "senza_potenza_altro_nome": _e("osm", "E", 11.0065, 44.0, None, "Gamma"),  # no
        "senza_potenza_vicinissima": _e("osm", "F", 11.0005, 44.0, None, ""),      # ~40 m → sì
        "lontana_stesso_nome": _e("osm", "G", 11.08, 44.0, 10.0, "Alfa"),          # ~6,4 km, nome e potenza → sì
        "troppo_lontana": _e("osm", "H", 11.2, 44.0, 10.0, "Alfa"),               # ~16 km → no
        "lontana_altra_potenza": _e("osm", "K", 11.08, 44.0, 30.0, "Alfa"),        # no
    }
    attesi = {"potenza_entro_20": True, "potenza_fuori_20": False, "senza_potenza_nome": True,
              "senza_potenza_altro_nome": False, "senza_potenza_vicinissima": True, "lontana_stesso_nome": True,
              "troppo_lontana": False, "lontana_altra_potenza": False}
    for caso, e in casi.items():
        g = I.fondi([dict(base, attributi=dict(base["attributi"])), e])
        assert (len(g) == 1) is attesi[caso], caso


def test_elemento_fuso_priorita_dei_campi():
    a = I._elemento("jrc", "H1", "centrale", 11.0, 44.0, "Alfa", potenza_mw=10.0, salto_m=50.0, posizione="approssimata")
    b = I._elemento("iarhp", "7", "centrale", 11.001, 44.0, "Alfa", potenza_mw=11.0, qmax_m3s=3.0, posizione="esatta")
    c = I._elemento("gem", "G1", "centrale", 11.002, 44.0, "Alfa", potenza_mw=10.5, stato="esercizio", posizione="esatta")
    g = I.fondi([a, b, c])
    assert len(g) == 1 and [m["fonte"] for m in g[0]["membri"]] == ["iarhp", "jrc", "gem"]
    f = I.elemento_fuso(g[0]["membri"])
    a_ = f["attributi"]
    assert a_["fonte"] == "iarhp" and a_["potenza_mw"] == 11.0 and a_["salto_m"] == 50.0 and a_["qmax_m3s"] == 3.0
    assert a_["stato"] == "esercizio" and a_["campi_da"] == {"salto_m": "jrc:H1", "stato": "gem:G1"}
    assert a_["fonti"] == ["iarhp:7", "jrc:H1", "gem:G1"] and (f["lon"], f["lat"]) == (11.001, 44.0)


# ------------------------------------------------------------------------------------------------------ archivi
@pytest.fixture
def archivi(tmp_path):
    terna = tmp_path / "terna_sintetica.csv"
    # numeri SINTETICI delle prove (non sono quelli di Terna)
    terna.write_text("# numeri sintetici delle prove\nregione,impianti_idro\nEmilia Romagna,10\nPiemonte,20\n"
                     "Bolzano,3\nTrento,4\n", encoding="utf-8")
    r = I.costruisci(dest=tmp_path / "dati", jrc=JRC, osm=OSM, regioni=REGIONI, terna=terna)
    return tmp_path / "dati", r


def test_archivi_separati_e_vicini(archivi):
    dati, r = archivi
    assert (dati / "impianti.sqlite").exists() and (dati / "impianti_osm.sqlite").exists()
    db = sqlite3.connect(dati / "impianti.sqlite")
    info = dict(db.execute("SELECT chiave, valore FROM info").fetchall())
    tabelle = {x[0] for x in db.execute("SELECT name FROM sqlite_master")}
    attr = [json.loads(a) for (a,) in db.execute("SELECT attributi FROM elementi")]
    db.close()
    assert {"info", "elementi", "elementi_rt", "copertura"} <= tabelle
    assert info["licenza"] == "CC BY 4.0" and info["mostrabile"] == "true" and "JRC" in info["attribuzione"]
    # nessun dato OSM nell'archivio CC BY: solo gli id degli oggetti OSM fusi
    assert all(a["licenza"] == "CC BY 4.0" and not a["fonte"].startswith("osm") for a in attr)
    bargi = next(a for a in attr if a["chiave"] == "jrc:H159")
    assert bargi["osm"] == ["w1220030460"] and bargi["regione"] == "Emilia-Romagna"
    suv = next(a for a in attr if a["chiave"] == "jrc:H1202")
    assert suv["posizione"] == "approssimata (fonti distanti)" and suv["distanza_fonti_m"] > 5000
    info_osm = dict(sqlite3.connect(dati / "impianti_osm.sqlite").execute("SELECT chiave, valore FROM info").fetchall())
    assert info_osm["licenza"] == "ODbL 1.0" and "OpenStreetMap" in info_osm["attribuzione"]
    # unione alla lettura: i doppioni OSM spariscono, ogni elemento dice la sua licenza
    v = I.vicini(dati, (10.95, 44.05, 11.25, 44.25), tipi=["centrale"])
    chiavi = {x["chiave"] for x in v}
    assert {"jrc:H159", "jrc:H1202", "jrc:H1756", "osm:w1558073351"} <= chiavi
    assert not {"osm:w1220030460", "osm:r14593078", "osm:w1194306519", "osm:w259565911"} & chiavi
    assert {x["licenza"] for x in v} == {"CC BY 4.0", "ODbL 1.0"}
    assert len(I.vicini(dati, (10.95, 44.05, 11.25, 44.25), osm=False, tipi=["centrale"])) == 3
    assert I.vicini(Path("/non/esiste/impianti.sqlite"), (10.95, 44.05, 11.25, 44.25)) == []


def test_copertura_e_soglia(archivi):
    dati, r = archivi
    c = {x["regione"]: x for x in I.copertura(dati)}
    er = c["Emilia-Romagna"]
    # in ER: Bargi, Suviana, Le Piane (JRC+OSM), Pavana, Molino Rizzoni e un generatore senza nome (solo OSM); Bilancino
    # cade nel riquadro sintetico dell'ER
    assert er["localizzati"] == 7 and er["terna"] == 10 and er["quota"] == pytest.approx(0.7)
    assert er["sufficiente"] and er["copertura_min"] == 0.70
    assert c["Piemonte"]["localizzati"] == 1 and c["Piemonte"]["quota"] == pytest.approx(0.05)
    assert c["Trentino-Alto Adige"]["terna"] == 7          # Bolzano + Trento
    assert c["Lazio"]["terna"] is None and c["Lazio"]["quota"] is None
    assert I.esito_tratto(dati, "Emilia Romagna", False)["stato"] == "libero"
    assert I.esito_tratto(dati, "Piemonte", False)["stato"] == "da verificare"
    assert I.esito_tratto(dati, "Lazio", False)["stato"] == "da verificare"
    assert I.esito_tratto(dati, "Piemonte", True)["stato"] == "sfruttato"


def test_terna_csv_del_repository_senza_numeri_inventati():
    # il PDF di Terna non si è potuto leggere: il CSV ha la sola intestazione (e i commenti con la fonte)
    testo = I.TERNA_CSV.read_text(encoding="utf-8")
    assert "Fonte: Terna S.p.A., Dati statistici 2025" in testo
    assert I.leggi_terna() == {} or all(isinstance(v, int) for v in I.leggi_terna().values())


def test_nomi_regione():
    assert I.nome_regione("Valle d'Aosta/Vallée d'Aoste") == "Valle d'Aosta"
    assert I.nome_regione("Trentino-Alto Adige/Südtirol") == "Trentino-Alto Adige"
    assert I.nome_regione("EMILIA ROMAGNA") == "Emilia-Romagna" and I.nome_regione("Friuli Venezia Giulia")
    assert I.nome_regione("Baviera") is None


def test_regioni_da_geojson(tmp_path):
    f = tmp_path / "reg.geojson"
    f.write_text(json.dumps({"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": {"DEN_REG": nome}, "geometry": shapely.geometry.mapping(g)}
        for nome, g in REGIONI]}), encoding="utf-8")
    r = I.Regioni(I.leggi_regioni(f))
    assert r.trova(11.04, 44.12) == "Emilia-Romagna" and r.trova(2.0, 48.0) is None
    assert r.distanza_italia_m(11.04, 44.12) == 0


# ------------------------------------------------------------------------------------------------------ lettori
def test_lettore_configurabile_e_errore(tmp_path):
    # tabella SINTETICA con una struttura inventata (i nomi veri di IAR-HP non si sono potuti leggere)
    f = tmp_path / "nodi.csv"
    f.write_text("ID;type;lon;lat;downstream;QMAX;DMV;H\n1;reservoir;11.0;46.0;2;;;\n2;intake;11.01;46.0;3;4.5;0.3;\n"
                 "3;power plant;11.05;45.98;;4.5;;320\n", encoding="utf-8")
    el = I.leggi_iarhp(f)
    d = _per_id(el)
    assert [d[k]["tipo"] for k in "123"] == ["serbatoio", "presa", "centrale"]
    assert d["2"]["attributi"]["collegato_a"] == [{"verso": "valle", "id": "3"}]
    assert d["2"]["attributi"]["qmax_m3s"] == 4.5 and d["2"]["attributi"]["dmv_m3s"] == 0.3
    assert d["3"]["attributi"]["salto_m"] == 320
    g = tmp_path / "altro.csv"
    g.write_text("codice,x_utm\n1,650000\n", encoding="utf-8")
    with pytest.raises(ValueError, match="x_utm"):
        I.leggi_iarhp(g)


def test_coordinate_in_metri(tmp_path):
    f = tmp_path / "polimi.csv"
    f.write_text("ID,Name,X,Y,Capacity (MW),Head (m)\nP1,Prova,686000,4930000,12,85\n", encoding="utf-8")
    el = I.leggi_polimi(f)
    assert len(el) == 1 and 11.2 < el[0]["lon"] < 11.4 and 44.4 < el[0]["lat"] < 44.6     # UTM 32N → gradi
    assert el[0]["attributi"]["potenza_mw"] == 12 and el[0]["attributi"]["salto_m"] == 85


def test_atlaimpianti_spento():
    with pytest.raises(RuntimeError, match="in attesa"):
        I.leggi_atlaimpianti()


# ------------------------------------------------------------------------------------------------------ sottesi
@pytest.fixture
def rete_prova(tmp_path, dtm_tif, bacini_geojson):
    from idro import rete, salti
    par = rete.parametri(area_min_km2=0.05, passo_nodi_m=50.0)
    r = rete.costruisci("prova", bacini_geojson, dtm=dtm_tif, dest=tmp_path / "dati", lavoro=tmp_path / "lavoro",
                        riquadro=(10, 44, 13, 45), par=par)
    assert r["mancano"] == 0
    return salti.leggi_rete(tmp_path / "dati" / "rete_prova.sqlite")


def _asta(colonna: float):
    """lon, lat del centro dell'asta principale alla colonna della griglia sintetica (agente B)."""
    return DA3035.transform(X0 + (colonna + 0.5) * PASSO, Y0 - (R0 + 0.5) * PASSO)


def _colonna(lon, lat):
    x, _ = Transformer.from_crs("EPSG:4326", "EPSG:3035", always_xy=True).transform(lon, lat)
    return (x - X0) / PASSO - 0.5


def test_presa_stimata(rete_prova):
    lon, lat = _asta(260)
    # quota dell'asta: 200 − 0,2·c (− 4 m a valle del gradino a colonna 200); salto 10 m → presa verso colonna 210
    r = I.tratto_sotteso(rete_prova, {"chiave": "jrc:X", "lon": lon, "lat": lat, "salto_m": 10.0})
    assert r["stato"] == "sotteso stimato"
    assert _colonna(*r["presa"]) == pytest.approx(210, abs=6)
    assert r["lunghezza_m"] == pytest.approx(500, abs=60) and r["salto_m"] == pytest.approx(10, abs=1.2)
    assert r["tracciato"]["type"] == "LineString"
    # salto 14 m: la presa sta subito a monte del gradino di 4 m
    r = I.tratto_sotteso(rete_prova, {"lon": lon, "lat": lat, "salto_m": 14.0})
    assert _colonna(*r["presa"]) == pytest.approx(200, abs=6)
    # salto che la valle non ha: tratto risalito fino in cima, presa non raggiunta
    r = I.tratto_sotteso(rete_prova, {"lon": lon, "lat": lat, "salto_m": 500.0})
    assert r["stato"] == "sotteso stimato (presa non raggiunta)" and r["salto_m"] < 500
    # entro risalita_max_m
    r = I.tratto_sotteso(rete_prova, {"lon": lon, "lat": lat, "salto_m": 500.0}, par=I.parametri(risalita_max_m=300.0))
    assert r["lunghezza_m"] == pytest.approx(300, abs=1)
    # senza salto o lontano dalla rete: niente
    assert I.tratto_sotteso(rete_prova, {"lon": lon, "lat": lat}) is None
    lon2, lat2 = DA3035.transform(X0 + 260 * PASSO, Y0 + 5000)
    assert I.tratto_sotteso(rete_prova, {"lon": lon2, "lat": lat2, "salto_m": 10.0}) is None


def test_sotteso_con_presa_vera(rete_prova, tmp_path):
    (pl, pa), (cl, ca) = _asta(150), _asta(260)
    r = I.tratto_sotteso(rete_prova, {"lon": cl, "lat": ca}, presa={"lon": pl, "lat": pa})
    assert r["stato"] == "sotteso"
    assert r["lunghezza_m"] == pytest.approx(1100, abs=30)
    assert r["salto_m"] == pytest.approx(0.2 * 110 + 4, abs=1.0)
    # presa a valle della «centrale»: restituzione fuori asta, si scende dalla presa fino alla quota della centrale
    r = I.tratto_sotteso(rete_prova, {"lon": pl, "lat": pa}, presa={"lon": cl, "lat": ca})
    assert r["stato"] == "sotteso (restituzione fuori asta)"


def test_sottesi_dall_archivio(rete_prova, tmp_path):
    (pl, pa), (cl, ca), (jl, ja) = _asta(150), _asta(260), _asta(120)
    # tabella SINTETICA (struttura inventata, vedi sopra): una presa collegata a valle a una centrale
    f = tmp_path / "iarhp.csv"
    f.write_text(f"ID,type,lon,lat,downstream\n10,intake,{pl},{pa},20\n20,power plant,{cl},{ca},\n", encoding="utf-8")
    j = tmp_path / "jrc.csv"
    j.write_text("id,name,installed_capacity_MW,pumping_MW,type,country_code,lat,lon,dam_height_m,volume_Mm3,"
                 f"storage_capacity_MWh,avg_annual_generation_GWh,pypsa_id,GEO,WRI\nH9,Prova,5,,HROR,IT,{ja:.7f},{jl:.7f},"
                 "8,,,,,,\n", encoding="utf-8")
    I.costruisci(dest=tmp_path / "imp", jrc=j, iarhp=f)
    o, s = min(pl, cl, jl) - 0.01, min(pa, ca, ja) - 0.01
    e, n = max(pl, cl, jl) + 0.01, max(pa, ca, ja) + 0.01
    out = {x["impianto"]: x for x in I.sottesi(tmp_path / "imp", rete_prova, (o, s, e, n))}
    assert out["iarhp:20"]["stato"] == "sotteso" and out["iarhp:20"]["presa_da"] == "iarhp:10"
    assert out["jrc:H9"]["stato"] == "sotteso stimato" and _colonna(*out["jrc:H9"]["presa"]) == pytest.approx(80, abs=6)


def test_comandi_registrati():
    import argparse
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="c")
    I.aggiungi_comandi(sub)
    a = ap.parse_args(["impianti", "--jrc", "scarica", "--osm", "x.json"])
    assert a.jrc == "scarica" and callable(a.funzione)
    assert ap.parse_args(["impianti-osm", "--uscita", "o.json"]).tasselli == 0.0


# ------------------------------------------------------------------------------- IAR-HP e PoliMi: struttura vera
# Intestazioni e prime righe copiate dai file veri scaricati da Paolo il 18/12/2026 (IAR-HP Zenodo record 15056372,
# PoliMi record 14006948); i valori delle righe sono quelli del file, ridotti alle colonne che servono.
def _xlsx(percorso, fogli):
    from openpyxl import Workbook
    wb = Workbook()
    wb.remove(wb.active)
    for nome, righe in fogli.items():
        ws = wb.create_sheet(nome)
        for r in righe:
            ws.append(r)
    wb.save(percorso)


def _iarhp_vero(cartella):
    cartella.mkdir(parents=True, exist_ok=True)
    nodi = [["ID_NODE", "X_Coord", "Y_Coord", "Z_Coord", "Name", "Type", "Basin", "Province", "Region", "#link_down",
             "ID_DOWN1", "#link_up", "ID_UP1", "ID_UP2", "#plt_ref", "ID_ref1", "ID_ref2"],
            [1, 624142, 5132727, 1804.1, "Pian Palù", "R", "NOCE", "TRENTO", "TAA", 1, 2, None, None, None, None, None, None],
            [2, 624742, 5133557, 1797.78, "Presa_palu - OP1", "I", "NOCE", "TRENTO", "TAA", 1, 3, 1, 1, None, None, None, None],
            [3, 626282, 5135347, 1893.27, "Presa_palu - OP2", "I", "NOCE", "TRENTO", "TAA", 1, 4, 1, 2, None, None, None, None],
            [4, 626636.83, 5136076.39, 1846.2, "Presa_palu - OP3", "I", "NOCE", "TRENTO", "TAA", 1, 13, 1, 3, None, None, None, None],
            [13, 629997, 5136097, None, "Cogolo 1&2", "P", "NOCE", "TRENTO", "TAA", None, None, 2, 4, None, 2, 1, 9],
            [14, 650000, 5131000, 700.0, "Nodo strano", "X", "NOCE", "TRENTO", "TAA", None, None, None, None, None, None, None, None]]
    plt = [["ID_NODE", "X_Coord", "Y_Coord", "Name", "Type", "Basin", "Province", "Region", "#link_up", "ID_UP1", "ID_UP2",
            "#plt_ref", "ID_ref1", "ID_ref2", "Subtype", "Subtype_2", "H", "H2", "PSH", "W_inst (MW)"],
           [13, 629997, 5136097, "Cogolo 1&2", "P", "NOCE", "TRENTO", "TAA", 2, 4, 12, 2, 1, 9, "R", "R", 1200, 1200, "NO", 59.8]]
    itk = [["ID_NODE", "X_Coord", "Y_Coord", "Z_Coord", "Name", "Type", "Basin", "Province", "Region", "#link_down",
            "ID_DOWN1", "#link_up", "ID_UP1", "ID_UP2", "Q_MAX [m^3s^-1]"],
           [2, 624742, 5133557, 1797.78, "Presa_palu - OP1", "I", "NOCE", "TRENTO", "TAA", 1, 3, 1, 1, None, 3]]
    res = [["ID_NODE", "X_Coord", "Y_Coord", "Name", "Type", "Basin", "Province", "Region", "#link_down", "ID_DOWN1",
            "H_maxinv", "H_maxreg", "H_minreg", "H_work", "Q_work", "Q_spill", "H_zero", "H_AVG", "E_AVG", "Q_AVG", "ndisc",
            "h1", "v1", "h2", "v2", "h3", "v3"],
           [1, 624142, 5132727, "Pian Palù", "R", "NOCE", "TRENTO", "TAA", 1, 2, 1801, 1800, 1752, 1795.2, 6, 80.7, 1776,
            567.6, 71.6, 1.8349, 3, 1740, 0, 1745, 0.049587, 1750, 0.22314]]
    mef = [["ID_NODE", "Name", "Type"] + ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"],
           [2, "Presa_palu - OP1", "I", 0.00611808, 0.00505205, 0.00460792, 0.00440519, 0.01434879, 0.06326301, 0.03696629,
            0.02212946, 0.01706919, 0.01671662, 0.01197333, 0.00732101]]
    _xlsx(cartella / "IAR-HP.xlsx", {"Nomenclature": [[None] * 5], "IAR-HP": nodi, "RES_data": res, "PLT_data": plt,
                                     "ITK_data": itk, "Q_MEF": mef})
    # gli altri file del record non vanno letti: dd.csv è un raster ASCII di direzioni di drenaggio (545 MB nel vero)
    (cartella / "dd.csv").write_text("north: 5248019.77\nsouth: 4833248.55\nrows: 2\ncols: 3\n2 3 2\n1 8 8\n")
    return cartella


def test_iarhp_file_vero(tmp_path):
    el = I.leggi_iarhp(_iarhp_vero(tmp_path / "iarhp"))
    d = _per_id(el)
    assert len(el) == 6 and {d[k]["tipo"] for k in "1234"} == {"serbatoio", "presa"}
    assert d["13"]["tipo"] == "centrale" and d["14"]["tipo"] == "opera_idraulica"
    c = d["13"]["attributi"]
    assert c["potenza_mw"] == 59.8 and c["salto_m"] == 1200 and {"verso": "monte", "id": "4"} in c["collegato_a"]
    assert d["13"]["lon"] == pytest.approx(10.69, abs=0.01) and d["13"]["lat"] == pytest.approx(46.36, abs=0.01)   # Cogolo di Peio
    p = d["2"]["attributi"]
    assert p["qmax_m3s"] == 3 and p["dmv_m3s"] == pytest.approx(0.00440519) and len(p["dmv_mensile_m3s"]) == 12
    assert p["collegato_a"][0] == {"verso": "valle", "id": "3"}
    r = d["1"]["attributi"]
    assert r["volume_mm3"] == pytest.approx(0.22314) and r["q_media_m3s"] == pytest.approx(1.8349) and r["quota_m"] == 1804.1


def test_prese_in_catena_fino_alla_centrale(tmp_path):
    el = I.leggi_iarhp(_iarhp_vero(tmp_path / "iarhp"))
    tutti = [{**e["attributi"], **{k: e[k] for k in ("fonte", "id_fonte", "chiave", "tipo", "lon", "lat")}} for e in el]
    per_id = {(x["fonte"], x["id_fonte"]): x for x in tutti}
    centrale = per_id[("iarhp", "13")]
    prese = I._prese_a_monte(centrale, tutti, per_id)
    assert sorted(x["id_fonte"] for x in prese) == ["1", "2", "3", "4"]    # OP3, OP2, OP1 e il serbatoio Pian Palù


def test_polimi_file_vero(tmp_path):
    f = tmp_path / "Italian Hydropower Programmable Plants Database v2.xlsx"
    _xlsx(f, {"List of Plants": [
        ["type", "id", "region", "name", "installed_capacity_[MW]", "pumping_[MW]", "Latitude", "Longitude", "Head_[m]",
         "volume_[Mm3]", "storage_capacity_[GWh]", "pypsa_id", "Capacity_source", "Head_source", "Volume_source",
         "Change_hydro_category", None],
        ["HPHS", "H10", 1, "Chiotas entracque", 1064, 1184, 44.1775758, 7.4165053, 1022, 30.18, 16.86, 831, None,
         "wikipedia", "MIT", None, None],
        ["HDAM", "H1001", 4, "Pracomune", 42, 35.6, 46.5478079, 11.0070771, 357.6, 12.8, 10.85, 3234, None, "alperia",
         "MIT", None, None]],
        "Region codes": [["Code", "Region"], [1, "Piemonte"], [2, "Valle d'Aosta"]]})
    d = _per_id(I.leggi_polimi(f))
    assert set(d) == {"H10", "H1001"}
    a = d["H10"]["attributi"]
    assert d["H10"]["tipo"] == "centrale" and a["potenza_mw"] == 1064 and a["salto_m"] == 1022
    assert a["volume_mm3"] == 30.18 and a["tipo_impianto"] == "HPHS" and d["H10"]["lat"] == pytest.approx(44.1775758)


# ------------------------------------------------------------------------------------------------- Arpae ER
CAMPIONE_ARPAE = Path(__file__).parent / "dati" / "arpae_er_campione.json"


def test_arpae_er_campione_vero():
    """Campione vero del servizio Arpae ENERGIAImpianti (19/12/2026): centrali con potenza, salto e portate; prese
    collegate alla centrale con il codice pratica; niente titolari."""
    el = I.leggi_arpae_er(CAMPIONE_ARPAE)
    d = {e["id_fonte"]: e for e in el}
    assert {e["tipo"] for e in el} == {"centrale", "presa"} and len(el) == 5
    c = d["imp-6"]
    assert c["nome"] == "Capoponte" and c["lon"] == pytest.approx(10.2318, abs=1e-4)
    a = c["attributi"]
    assert a["potenza_mw"] == pytest.approx(0.09) and a["potenza_concessione_kw"] == 37.23 and a["salto_m"] == 5.5
    assert a["q_media_m3s"] == 0.69 and a["producibilita_gwh"] == pytest.approx(0.326, abs=1e-3) and a["anno"] == 2016 and a["pratica"] == "PR15A0015"
    assert d["imp-7"]["attributi"].get("potenza_mw") is None and d["imp-7"]["attributi"]["potenza_concessione_kw"] == 79
    assert d["der-170"]["attributi"]["collegato_a"] == [{"verso": "valle", "id": "imp-6"}]
    assert d["der-170"]["attributi"]["corpo_idrico"] == "IT080117040000001ER"
    assert d["der-103"]["attributi"]["fiume"] == "Can. d'Enza" and d["der-103"]["attributi"]["scadenza"].startswith("2035")
    assert "collegato_a" not in d["der-999"]["attributi"]                       # presa senza centrale nel servizio
    testo = json.dumps(el, ensure_ascii=False)
    assert "Parmossa S.r.l." not in testo.replace("Parmossa S.r.l. -", "")      # né TITOLARE né NOME delle derivazioni
    assert "TITOLARE" not in testo and "Prova senza impianto" not in testo


def test_arpae_er_condotte_sulla_presa():
    """Strato 7: la condotta va sulla presa della stessa pratica, parte dalla presa e arriva vicino alla centrale."""
    el = I.leggi_arpae_er(CAMPIONE_ARPAE)
    per = {e["id_fonte"]: e for e in el}
    p = per["der-170"]["attributi"]                       # pratica PR15A0015, centrale imp-6 (Capoponte)
    assert p["condotta"] and 5 < p["condotta_m"] < 2000 and p["stato_condotta"] == "assentita"
    x0, y0 = p["condotta"][0][0]
    xc, yc = p["condotta"][-1][-1]
    c = per["imp-6"]
    assert abs(x0 - per["der-170"]["lon"]) < 1e-4 and abs(y0 - per["der-170"]["lat"]) < 1e-4
    assert abs(xc - c["lon"]) < 5e-3 and abs(yc - c["lat"]) < 5e-3
    assert "condotta" in per["der-103"]["attributi"] and "condotta" not in per["der-999"]["attributi"]
    assert not any("Busana" in json.dumps(e, ensure_ascii=False) for e in el)      # mai il nome del titolare


def test_arpae_er_nell_archivio(tmp_path):
    r = I.costruisci(dest=tmp_path, arpae_er=CAMPIONE_ARPAE)
    db = sqlite3.connect(tmp_path / "impianti.sqlite")
    info = dict(db.execute("SELECT chiave, valore FROM info"))
    assert "Arpae Emilia-Romagna" in info["attribuzione"] and "arpae_er" in info["fonte"]
    assert json.loads(info["fonti"])["arpae_er"]["righe"] == 5
    assert r is not None


def test_rse_campione_vero():
    """Campione vero del WFS dell'Atlante Integrato RSE (19/12/2026): coordinate EPSG:32632, valori in testo."""
    el = I.leggi_rse(Path(__file__).parent / "dati" / "rse_campione.json")
    d = {e["id_fonte"]: e for e in el}
    n = d["1925"]
    assert n["nome"] == "Naturno" and n["tipo"] == "centrale"
    assert n["lon"] == pytest.approx(10.99, abs=0.03) and n["lat"] == pytest.approx(46.65, abs=0.03)    # Naturno (BZ)
    a = n["attributi"]
    assert a["potenza_mw"] == 230 and a["salto_m"] == 1130 and a["qmax_m3s"] == 18.15 and a["turbina"] == "Pelton"
    assert a["tipo_impianto"] == "HDAM" and "anno" not in a                     # anno_costr 0 = non noto
    s = d["1044"]["attributi"]
    assert "qmax_m3s" not in s and s["tipo_impianto"] == "HROR" and "producibilita_gwh" not in s
    assert "Alperia" not in json.dumps(el) and "A2A" not in json.dumps(el)     # niente concessionari
