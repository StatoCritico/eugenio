"""Prove dell'agente `centro` (18/12/2026): lacune dei vincoli FV in Toscana (PIT, vincolo idrogeologico), Marche
(reticolo idrografico) e Lazio (PTPR, acque pubbliche, elettrodotti della carta tecnica). Nessuna rete.

Campioni (tests/campioni/):
  toscana_pit/…              pochi elementi VERI degli shapefile del PIT (Regione Toscana, CC BY-SA 4.0) vicino a
                             Fiesole, nelle cartelle dell'archivio 7z; più una copia «storica» da ignorare
  toscana_pit_elenco_7z.txt  elenco VERO dei membri dell'archivio 7z del PIT (senza i font)
  toscana_rd3267/            ritaglio VERO del vincolo idrogeologico (CC BY 4.0), senza .prj come l'originale
  marche_reticolo/           ritaglio VERO del reticolo idrografico 2019 delle Marche (CC BY 4.0) vicino a Jesi
  lazio/                     risposte del GeoServer della Regione Lazio con la STRUTTURA vera e valori e geometrie
                             SINTETICI (licenza non dichiarata), più un estratto vero del GetCapabilities
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

QUI = Path(__file__).resolve().parent
sys.path.insert(0, str(QUI.parent))

import fv_vincoli as FV  # noqa: E402
from fv_vincoli import regioni as RG  # noqa: E402

CAMPIONI = QUI / "campioni"
pytest.importorskip("pyogrio")
toscana = pytest.importorskip("fv_vincoli.regioni.toscana")
marche = pytest.importorskip("fv_vincoli.regioni.marche")
lazio = pytest.importorskip("fv_vincoli.regioni.lazio")

MIEI = {"tos_pit_136", "tos_pit_142_acque", "tos_pit_142_montagne", "tos_pit_142_boschi", "tos_pit_142_umide",
        "tos_pit_142_archeo", "tos_vincolo_idrogeologico", "mrc_reticolo", "lzo_ptpr_136", "lzo_ptpr_142_acque",
        "lzo_ptpr_142_montagne", "lzo_ptpr_142_boschi", "lzo_ptpr_142_usi_civici", "lzo_ptpr_142_umide",
        "lzo_ptpr_142_archeo", "lzo_ptpr_134c", "lzo_acque_pubbliche", "lzo_dbgt_elettrodotti"}


def _strati():
    return {s["id"]: s for s in FV.registro()}


# ------------------------------------------------------------------------------------------------ registro
def test_registro_strati_del_centro():
    s = _strati()
    assert MIEI <= set(s)
    for sid in MIEI:
        x = s[sid]
        assert x["copertura"] == x["regione"] in ("Toscana", "Marche", "Lazio"), sid
        assert FV.modulo(x["modulo"]) is not None, sid
        assert x.get("origine_effetto") == "legge" and x.get("valore_legale"), sid
        if sid.startswith("lzo_"):        # decisione di Paolo del 18/12/2026: mostrabili con l'attribuzione
            assert x["licenza"].startswith("Regione Lazio – Geoportale: unico vincolo d'uso citare la fonte"), sid
            assert x["mostrabile"] is True and x["attribuzione"].startswith("Regione Lazio – Geoportale regionale"), sid
        elif "non dichiarata" in x["licenza"]:
            assert x["mostrabile"] is False, sid
        else:
            assert x["licenza"] in ("CC BY 4.0", "CC BY-SA 4.0") and x["mostrabile"] is True, sid
    # Toscana e Lazio: un regionale per ogni strato paesaggistico nazionale (vulcani e usi civici toscani esclusi)
    tos = {y for sid in MIEI if sid.startswith("tos_") for y in s[sid].get("sostituisce") or []}
    assert tos == {"paesaggio_136", "paesaggio_142_acque", "paesaggio_142_montagne", "paesaggio_142_boschi",
                   "paesaggio_142_umide", "paesaggio_142_archeo", "vincolo_idrogeologico"}
    lzo = {y for sid in MIEI if sid.startswith("lzo_") for y in s[sid].get("sostituisce") or []}
    assert "paesaggio_142_usi_civici" in lzo and "paesaggio_142_vulcani" not in lzo
    # strati di linee con la fascia di polizia idraulica di 10 m
    assert s["mrc_reticolo"]["fascia_m"] == s["lzo_acque_pubbliche"]["fascia_m"] == 10
    # nessuna regola nuova delle aree idonee per le Marche (le fa un altro ramo)
    from fv_vincoli.idonee import carica_regole
    assert not [r for r in carica_regole().get("regola", []) if str(r.get("id", "")).startswith("mar_")
                and (r.get("condizione") or {}).get("strato", "").startswith("mrc_")]


def test_reticoli_regionali_sostituiscono_il_nazionale():
    """Lo strato nazionale `reticolo_polizia_idraulica` arriva da un altro ramo del 18/12/2026: quando c'è, i reticoli
    regionali delle Marche e del Lazio lo devono sostituire (si aggiunge `sostituisce` all'unione dei rami)."""
    s = _strati()
    if "reticolo_polizia_idraulica" not in s:
        pytest.skip("strato nazionale non ancora unito")
    for sid in ("mrc_reticolo", "lzo_acque_pubbliche"):
        assert "reticolo_polizia_idraulica" in (s[sid].get("sostituisce") or []), sid


# ------------------------------------------------------------------------------------------------ Toscana
def test_pit_si_estraggono_solo_gli_shapefile_vigenti():
    nomi = [r for r in (CAMPIONI / "toscana_pit_elenco_7z.txt").read_text().splitlines() if r and not r.startswith("#")]
    scelti = toscana.file_pit_da_estrarre(nomi)
    shp = sorted(Path(m).name for m in scelti if m.endswith(".shp"))
    assert shp == sorted(f"{n}.shp" for n in toscana.CARTELLE_PIT)          # uno per file, nessuna copia storica
    assert not [m for m in scelti if "validi fino" in m or "_dal_" in m]
    assert all(m.rsplit(".", 1)[1] in ("shp", "shx", "dbf", "prj", "cpg") for m in scelti)


def test_pit_righe_dai_campioni_veri():
    cartella = CAMPIONI / "toscana_pit"
    for sid in toscana.PIT:
        righe, extra = toscana.righe_pit(sid, cartella)
        assert righe, sid
        for g, nome, tipo, _a in righe:
            assert g.geom_type in ("Polygon", "MultiPolygon") and 9.5 < g.centroid.x < 12.5 and 42.2 < g.centroid.y < 44.5
            assert nome.startswith("art. 1")
    boschi, _ = toscana.righe_pit("tos_pit_142_boschi", cartella)
    import pyogrio
    vigenti = len(pyogrio.read_dataframe(cartella / "Lett_g_territori_coperti_da_foreste_e_da_boschi" /
                                         "vt_pae_lett_g_2018.shp", read_geometry=False))
    assert len(boschi) == vigenti                                           # la copia storica non si legge
    r136, _ = toscana.righe_pit("tos_pit_136", cartella)
    assert all("vincolo" in n for _g, n, _t, _a in r136) and all(a.get("vin_cod") for *_x, a in r136)
    acque, _ = toscana.righe_pit("tos_pit_142_acque", cartella)
    assert {t for _g, _n, t, _a in acque} == {"vt_pae_lett_a", "vt_pae_lett_b", "vt_pae_lett_c"}


def test_vincolo_idrogeologico_senza_prj(tmp_path):
    c = tmp_path / "rd"
    shutil.copytree(CAMPIONI / "toscana_rd3267", c)
    assert not list(c.glob("*.prj"))
    righe, extra = toscana.righe_vincolo_da_cartella(c)
    assert (c / "vt_idg_rd3267_1923_multipart.prj").exists() and "3003" in extra["nota_geometria"]
    g = righe[0][0]
    assert 11.2 < g.centroid.x < 11.4 and 43.7 < g.centroid.y < 43.9          # Fiesole: Gauss-Boaga letto bene


def _archivio(tmp_path, sid, righe):
    RG.costruisci_strato(_strati()[sid], righe, tmp_path)


def test_toscana_valuta_e_sostituisce(tmp_path):
    from shapely.geometry import box
    from fv_vincoli.archivio import in_gradi, in_metri
    c = tmp_path / "rd"
    shutil.copytree(CAMPIONI / "toscana_rd3267", c)
    righe, _ = toscana.righe_vincolo_da_cartella(c)
    _archivio(tmp_path, "tos_vincolo_idrogeologico", righe)
    _archivio(tmp_path, "tos_pit_136", toscana.righe_pit("tos_pit_136", CAMPIONI / "toscana_pit")[0])
    p = in_metri(righe[0][0].representative_point())
    terreno = in_gradi(box(p.x - 50, p.y - 50, p.x + 50, p.y + 50))
    ctx = {"regione": "Toscana", "dati": str(tmp_path)}
    es = toscana.valuta(terreno, ctx)
    e = next(x for x in es if x["strato"] == "tos_vincolo_idrogeologico")
    assert e["esito"] == "interferenza" and "ente competente" in e["nota"]
    naz = [{"strato": "vincolo_idrogeologico", "esito": "non_disponibile", "nome": "Vincolo idrogeologico"}]
    out = RG.applica(naz + es, list(_strati().values()), ctx)
    ids = [x["strato"] for x in out]
    assert "vincolo_idrogeologico" not in ids and "tos_vincolo_idrogeologico" in ids
    # fuori dalla Toscana gli strati del PIT non valgono
    fuori = toscana.valuta(terreno, {"regione": "Umbria", "dati": str(tmp_path)})
    assert all(x.get("pertinente") is False for x in fuori if x["strato"].startswith("tos_pit_"))


# ------------------------------------------------------------------------------------------------ Marche
def test_marche_reticolo_dal_campione_vero():
    righe, extra = marche.righe_reticolo_da_cartella(CAMPIONI / "marche_reticolo")
    assert extra["sistema"] == "EPSG:7792"
    tipi = {t for _g, _n, t, _a in righe}
    assert tipi == {"corso_acqua_naturale", "canale"}
    g = righe[0][0]
    assert g.geom_type in ("LineString", "MultiLineString") and 12.0 < g.centroid.x < 14.0 and 42.6 < g.centroid.y < 44.0
    nomi = {n for _g, n, _t, _a in righe}
    assert "Fosso dei Pratacci" in nomi
    assert not [n for n in nomi if n.startswith("esino_")]                    # i codici non sono nomi
    assert marche.nome_tratto({"NOME_SCR": "esino_C11", "BACINO": "esino"}, "canale") == "canale senza nome (bacino esino)"


def test_marche_fascia_di_10_m(tmp_path):
    from shapely.geometry import box
    from fv_vincoli.archivio import in_gradi, in_metri
    righe, _ = marche.righe_reticolo_da_cartella(CAMPIONI / "marche_reticolo")
    _archivio(tmp_path, "mrc_reticolo", righe)
    linea = next(g for g, n, *_ in righe if n == "Fosso dei Pratacci")
    p = in_metri(linea.interpolate(0.5, normalized=True))
    # quadrato che parte a 6 m dal punto della linea: dentro la fascia di 10 m, fuori dall'alveo
    terreno = in_gradi(box(p.x + 6, p.y + 6, p.x + 60, p.y + 60))
    es = marche.valuta(terreno, {"regione": "Marche", "dati": str(tmp_path)})
    e = next(x for x in es if x["strato"] == "mrc_reticolo")
    assert e["esito"] in ("fascia", "interferenza") and e["effetto"] == "esclude" and "Genio civile" in e["nota"]


# ------------------------------------------------------------------------------------------------ Lazio
def _lazio(nome):
    return json.loads((CAMPIONI / "lazio" / f"{nome}.json").read_text())


def test_lazio_righe_in_25833_trasformate():
    d = _lazio("ex_1497_ab")
    assert d["crs"]["properties"]["name"].endswith("25833")                  # struttura vera della risposta
    righe = lazio.righe_da_pagina(d["features"], "art. 136", "geonode:ex_1497_ab")
    assert len(righe) == len(d["features"]) and righe[0][1].startswith("art. 136: ")
    g = righe[0][0]
    assert 12.3 < g.centroid.x < 12.7 and 41.7 < g.centroid.y < 42.0          # Roma, da EPSG:25833
    assert righe[0][3].get("id_rl")
    linee = lazio.righe_da_pagina(_lazio("acque_pubbliche0")["features"], "acqua pubblica", "geonode:acque_pubbliche0",
                                  linee=True)
    assert linee and all(g.geom_type in ("LineString", "MultiLineString") for g, *_ in linee)
    # le linee con la quota (DBGT) perdono la terza dimensione; i poligoni in uno strato di linee si scartano
    el = lazio.righe_da_pagina(_lazio("web_070301_tr_ele_l")["features"], "linea", "x", linee=True)
    assert el and not el[0][0].has_z and el[0][3]["tr_ele_pos"] == "01"
    assert lazio.righe_da_pagina(d["features"], "x", "x", linee=True) == []


class _Risposta:
    def __init__(self, d): self.d = d
    def raise_for_status(self): pass
    def json(self): return self.d


def test_lazio_pagine_e_scelta_degli_strati():
    caps = RG.typenames_da_capabilities((CAMPIONI / "lazio" / "capabilities_estratto.xml").read_text())
    chieste = []
    base = _lazio("boschi")["features"]
    tutte = [dict(f, id=f"boschi.{i}") for i in range(5) for f in base[:1]]

    class Client:
        def get(self, url, params=None):
            chieste.append(params)
            a, n = int(params["startIndex"]), int(params["maxFeatures"])
            return _Risposta({"type": "FeatureCollection", "totalFeatures": len(tutte), "features": tutte[a:a + n]})

    lazio.PAGINA["lzo_ptpr_142_boschi"] = 2
    try:
        righe, extra = lazio.righe_fonte("lzo_ptpr_142_boschi", Client(), bbox=(12.4, 41.8, 12.6, 41.9), capabilities=caps)
    finally:
        lazio.PAGINA["lzo_ptpr_142_boschi"] = 1000
    assert len(righe) == 5 and [p["startIndex"] for p in chieste] == ["0", "2", "4"]
    assert all(p["srsName"] == "EPSG:25833" and p["bbox"].endswith(",EPSG:4326") for p in chieste)
    assert extra["typenames"] == ["geonode:boschi"]
    # strati che mancano nel GetCapabilities: si va avanti con gli altri; nessuno → errore
    chieste.clear()
    righe, extra = lazio.righe_fonte("lzo_ptpr_142_acque", Client(), capabilities=caps)
    assert extra["typenames"] == ["geonode:costa_mare"] and len(extra["mancanti"]) == 2
    with pytest.raises(RuntimeError):
        lazio.righe_fonte("lzo_ptpr_142_umide", Client(), capabilities=caps)


def test_lazio_valuta_fuori_e_dentro(tmp_path):
    from shapely.geometry import box
    from fv_vincoli.archivio import in_gradi, in_metri
    righe = lazio.righe_da_pagina(_lazio("acque_pubbliche0")["features"], "acqua pubblica", "geonode:acque_pubbliche0",
                                  linee=True)
    _archivio(tmp_path, "lzo_acque_pubbliche", righe)
    p = in_metri(righe[0][0].interpolate(0.5, normalized=True))
    terreno = in_gradi(box(p.x - 30, p.y + 5, p.x + 30, p.y + 60))           # a 5 m dalla linea
    es = lazio.valuta(terreno, {"regione": "Lazio", "dati": str(tmp_path)})
    e = next(x for x in es if x["strato"] == "lzo_acque_pubbliche")
    assert e["esito"] == "fascia" and e["mostrabile"] is True and "demanio idrico" in e["nota"]     # 18/12/2026
    nd = next(x for x in es if x["strato"] == "lzo_ptpr_136")
    assert nd["esito"] == "non_disponibile"                                   # archivio non preparato: ripiego nazionale
    out = RG.applica([{"strato": "paesaggio_136", "esito": "nessuna"}] + es, list(_strati().values()), {"regione": "Lazio"})
    assert "paesaggio_136" in [x["strato"] for x in out]


# ------------------------------------------------------------------------------------------------ Allegato 2
def test_allegato_2_voci_delle_lacune():
    import tomllib
    d = tomllib.loads((QUI.parent / "fv_vincoli" / "allegati.toml").read_text())
    v = {x["id"]: x for x in d["verifica"]}
    for vid, reg in (("tos_reticolo_lr79", "Toscana"), ("mrc_ppar", "Marche"), ("mrc_vincolo_idrogeologico", "Marche"),
                     ("mrc_siti_contaminati", "Marche"), ("lzo_aree_idonee", "Lazio"),
                     ("lzo_vincolo_idrogeologico", "Lazio"), ("lzo_siti_contaminati", "Lazio")):
        assert v[vid]["regioni"] == [reg] and v[vid]["quando"] == ["sempre"] and "18/12/2026" in v[vid]["motivo"], vid
    assert "strati" not in v["mrc_vincolo_idrogeologico"]        # la voce generica «non disponibile» resta
