"""Prove delle decisioni di Paolo del 18/12/2026 (agente «decisioni»): polizia idraulica, DBSN fonte ufficiale, fasce
del Codice della strada per tipo, licenze di Lazio e Friuli Venezia Giulia, art. 30-ter della Sardegna, livello di tutela 3
della Sicilia, articoli del PTCP ligure, aree di crisi liguri. Campioni veri già nel repository (WFS dell'IGM a Rimini,
regimi normativi del SITR a Ragusa); nessuna rete."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

QUI = Path(__file__).resolve().parent
sys.path.insert(0, str(QUI.parent))

shapely = pytest.importorskip("shapely")
from shapely.geometry import LineString, Point, box  # noqa: E402

import fv_vincoli as FV  # noqa: E402
from fv_vincoli import allegati, idonee, regioni as RG, strati_infrastrutture_igm as I  # noqa: E402
from fv_vincoli.archivio import in_gradi, in_metri, scrivi_archivio, valuta_strato  # noqa: E402
from fv_vincoli.regioni import costruisci_strato, sicilia  # noqa: E402

CAMPIONI = QUI / "campioni"
FRASE = "Fascia misurata dall'asse del corso d'acqua, non dalla sponda o dal confine demaniale"
RETICOLI = {"cam_reticolo_polizia_idraulica", "sic_reticolo_ctr", "sar_reticolo", "er_dbtr_idrografia",
            "pie_reticolo_polizia_idraulica", "lig_reticolo_polizia_idraulica", "lom_reticolo_polizia_idraulica",
            "bz_reticolo_polizia_idraulica", "ven_reticolo", "fvg_reticolo", "mrc_reticolo", "lzo_acque_pubbliche"}


@pytest.fixture(scope="module")
def reg():
    return {s["id"]: s for s in FV.registro()}


# ------------------------------------------------------------------------------------------------ 1. polizia idraulica
def test_reticoli_ufficiali_escludono_per_legge(reg):
    sost = {sid for sid, s in reg.items() if "reticolo_polizia_idraulica" in (s.get("sostituisce") or [])}
    assert sost == RETICOLI | {"tn_reticolo_polizia_idraulica"}           # nessun altro reticolo regionale
    for sid in RETICOLI:
        s = reg[sid]
        assert s["effetto"] == s["effetto_prudente"] == "esclude" and s["origine_effetto"] == "legge", sid
        assert not s.get("effetto_legge") and not s.get("nota_scelta"), sid
        assert FRASE in s["note"] and "(Genio civile, Consorzio di bonifica)" in s["note"], sid
        assert s["fascia_m"] == 10 and "523" in s["norma"] and "96" in s["norma"], sid
        assert FV.legge(s)["effetto"] == "esclude"
    # Trento resta com'è (L.P. 18/1976)
    tn = reg["tn_reticolo_polizia_idraulica"]
    assert (tn["effetto"], tn["effetto_prudente"], tn["origine_effetto"]) == ("condiziona", "esclude", "legge")
    # nazionale da OpenStreetMap: segnala, prudente condiziona, tracciato indicativo
    n = reg["reticolo_polizia_idraulica"]
    assert (n["effetto"], n["effetto_prudente"], n["origine_effetto"]) == ("segnala", "condiziona", "legge")
    assert "indicativo" in n["note"]


# ------------------------------------------------------------------------------------------------ 2. DBSN ufficiale
def test_dbsn_fuori_dai_non_ufficiali():
    nu = set((idonee.carica_regole().get("fonti") or {}).get("non_ufficiali") or [])
    assert not nu & {"igm_autostrade", "igm_strade_principali", "igm_ferrovie", "igm_aeroporti"}
    assert {"autostrade", "strade_principali", "ferrovie", "aeroporti"} <= nu          # OpenStreetMap resta non ufficiale
    assert I.ORIGINE_OSM == {"03", "21", "23"}


# ------------------------------------------------------------------------------------------------ 3. fasce stradali
def test_registro_fasce_stradali(reg):
    s = reg["igm_fasce_stradali"]
    assert (s["effetto"], s["effetto_prudente"], s["origine_effetto"], s["effetto_legge"]) == \
        ("condiziona", "condiziona", "decisione", "condiziona")
    assert s["archivi"] == ["igm_autostrade", "igm_strade_principali"] and not s.get("regione")
    f = s["fasce_per_tipo"]
    assert f["autostrada"] == 60 and f["superstrada"] == 40 and f["extraurbana_secondaria"] == 30
    assert f["igm_autostrade:svincolo"] == 60 and f["igm_strade_principali:svincolo"] == 40
    assert "centri abitati" in s["note"] and "non è un dato aperto" in s["note"]
    assert reg["er_dbtr_strade"]["sostituisce"] == ["igm_fasce_stradali"] and reg["er_dbtr_strade"]["effetto"] == "esclude"
    assert FV.archivi_strato(s) == s["archivi"] and FV.archivi_strato(reg["er_dbtr_strade"]) == ["er_dbtr_strade"]
    # le regole «informa» delle fasce di tipo B e C sono tolte (non contano due volte)
    ids = {r["id"] for r in idonee.carica_regole().get("regola", [])}
    assert not {"naz_fascia_extraurbana_principale", "naz_fascia_extraurbana_secondaria"} & ids
    assert "naz_fascia_autostrada" in ids


def test_registro_rifiuta_fasce_per_tipo_scritte_male(tmp_path):
    base = 'id = "x"\nnome = "x"\ngruppo = "idonee"\neffetto = "condiziona"\nfonte = "f"\nlicenza = "l"\nmodulo = "m"\n'
    p = tmp_path / "r.toml"
    p.write_text("[[strato]]\n" + base + 'fasce_per_tipo = { a = "sessanta" }\n', encoding="utf-8")
    with pytest.raises(ValueError, match="fasce_per_tipo"):
        FV.registro(p)
    p.write_text("[[strato]]\n" + base + "archivi = []\n", encoding="utf-8")
    with pytest.raises(ValueError, match="archivi"):
        FV.registro(p)


def _linea_a(d_m: float, lung_m: float = 200):
    """Linea orizzontale a nord di un terreno quadrato di 100 m, alla distanza d_m (in metri, poi in gradi)."""
    t = in_metri(box(12.0, 44.0, 12.0001, 44.0001)).centroid
    terreno = in_gradi(box(t.x - 50, t.y - 50, t.x + 50, t.y + 50))
    linea = in_gradi(LineString([(t.x - lung_m, t.y + 50 + d_m), (t.x + lung_m, t.y + 50 + d_m)]))
    return terreno, linea


def test_fasce_per_tipo_e_per_archivio(tmp_path):
    """Lo stesso tipo («svincolo») in due archivi con fasce diverse; un tipo non elencato non ha fascia."""
    terreno, linea = _linea_a(50)
    info = {"id": "a", "licenza": "ODbL 1.0"}
    scrivi_archivio(tmp_path / "arch_a.sqlite", info, [(linea, "rampa A", "svincolo", {})])
    scrivi_archivio(tmp_path / "arch_b.sqlite", info, [(linea, "rampa B", "svincolo", {}),
                                                       (linea, "strada locale", "locale", {})])
    s = {"id": "fasce", "nome": "fasce", "effetto": "condiziona", "fascia_m": 0, "vicino_m": 100,
         "archivi": ["arch_a", "arch_b", "arch_c"], "fasce_per_tipo": {"arch_a:svincolo": 60, "arch_b:svincolo": 40}}
    e = valuta_strato(s, terreno, {"dati": tmp_path})
    assert e["esito"] == "fascia" and 990 < e["area_m2"] < 1010           # 10 m × 100 m dalla fascia di 60 m
    el = {x["nome"]: x for x in e["elementi"]}
    assert el["rampa A"]["fascia_m"] == 60 and el["rampa B"]["fascia_m"] == 40 and el["strada locale"]["fascia_m"] == 0
    assert "60 m (svincolo)" in e["nota"] and "Archivi non ancora pronti: arch_c" in e["nota"]
    # nessun archivio: non disponibile (mai «nessun vincolo»)
    assert valuta_strato({**s, "archivi": ["arch_x"]}, terreno, {"dati": tmp_path})["esito"] == "non_disponibile"


@pytest.fixture(scope="module")
def dati_igm(tmp_path_factory):
    d = tmp_path_factory.mktemp("igm_fasce")
    w = json.loads((CAMPIONI / "igm_dbsn_wfs_rimini.json").read_text(encoding="utf-8"))
    I.costruisci_wfs(None, d, risposte={k: v for k, v in w.items() if not k.startswith("_")})
    return d


def test_fasce_stradali_campione_vero_rimini(dati_igm):
    """A14 a ~37 m: dentro la fascia di 60 m. SP31 (tipo C): a 20 m dentro i 30 m, a 35 m solo «vicino»."""
    t_a14 = box(12.59385, 44.01158, 12.59515, 44.01278)
    e = next(x for x in I.valuta(t_a14, {"dati": dati_igm}) if x["strato"] == "igm_fasce_stradali")
    assert e["esito"] == "fascia" and e["effetto"] == "condiziona" and e["effetto_prudente"] == "condiziona"
    assert "60 m (autostrada)" in e["nota"] and e["area_m2"] > 0 and "_geom" in e and e["mostrabile"] is True
    sp31 = in_metri(LineString([(12.59645, 44.01335), (12.59862, 44.01005)]))    # tratto vero della SP31 (405 m)
    p = sp31.interpolate(0.5, normalized=True)
    (x0, y0), (x1, y1) = sp31.coords
    lung = ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
    nx, ny = (y1 - y0) / lung, -(x1 - x0) / lung                                  # normale al tratto
    for d, atteso in ((20, "fascia"), (35, "vicino")):
        t = in_gradi(Point(p.x + nx * (d + 10), p.y + ny * (d + 10)).buffer(10))  # cerchio a d metri dalla strada
        e = next(x for x in I.valuta(t, {"dati": dati_igm}) if x["strato"] == "igm_fasce_stradali")
        assert e["esito"] == atteso, (d, e)
        if atteso == "fascia":
            assert "30 m (extraurbana_secondaria)" in e["nota"]
            assert all(x["fascia_m"] == 30 for x in e["elementi"] if x["tipo"] == "extraurbana_secondaria")


def test_fasce_stradali_non_contano_due_volte_in_emilia_romagna(reg):
    strati = list(reg.values())
    igm = {"strato": "igm_fasce_stradali", "esito": "fascia", "nota": ""}
    er = {"strato": "er_dbtr_strade", "esito": "fascia", "nota": ""}
    dentro = [x["strato"] for x in RG.applica([dict(igm), dict(er)], strati, {"regione": "Emilia-Romagna"})]
    assert dentro == ["er_dbtr_strade"]
    fuori = [x["strato"] for x in RG.applica([dict(igm), dict(er)], strati, {"regione": "Marche"})]
    assert fuori == ["igm_fasce_stradali"]
    # DBTR non raggiungibile: restano le fasce dal DBSN
    nd = {**er, "esito": "non_disponibile"}
    ids = [x["strato"] for x in RG.applica([dict(igm), nd], strati, {"regione": "Emilia-Romagna"})]
    assert "igm_fasce_stradali" in ids


def test_allegati_fasce_stradali():
    t = allegati.testi()
    v = next(x for x in t["verifica"] if x["id"] == "fasce_strade_igm")
    assert "trovato:igm_fasce_stradali" in v["quando"]


# ------------------------------------------------------------------------------------------------ 4–5. licenze
def test_lazio_e_fvg_mostrabili(reg):
    lz = [s for sid, s in reg.items() if sid.startswith("lzo_")]
    assert len(lz) == 10
    for s in lz:
        assert s["mostrabile"] is True and s["licenza"] == ("Regione Lazio – Geoportale: unico vincolo d'uso citare la "
                                                            "fonte (vincolo dichiarato nei metadati GeoNode)")
        assert s["attribuzione"].startswith("Regione Lazio – Geoportale regionale")
    fvg = [s for sid, s in reg.items() if sid.startswith("fvg_ppr_") and s["licenza"].startswith("IODL")]
    assert len(fvg) == 6 and all(s["mostrabile"] and "2626/2014" in s["licenza"] and "«Dato pubblico»" in s["licenza"]
                                 for s in fvg)
    t = {v["id"]: v for v in allegati.testi()["verifica"]}
    assert t["lzo_licenza_geoportale"]["categoria"] == "letture" and "non si mostra" not in t["lzo_licenza_geoportale"]["motivo"]
    assert "IODL 2.0" in t["fvg_licenza_ppr"]["voce"] and "non ne mostra" not in t["fvg_licenza_ppr"]["motivo"]


# ------------------------------------------------------------------------------------------------ 6. Sardegna
def test_sardegna_30ter_condiziona(reg):
    s = reg["sar_pai_fascia_30ter"]
    assert (s["effetto"], s["effetto_prudente"], s["origine_effetto"]) == ("condiziona", "condiziona", "decisione")
    assert FV.legge(s)["effetto"] == "condiziona"


# ------------------------------------------------------------------------------------------------ 7. Sicilia
def test_sicilia_livello_3_esclude_per_legge(reg, tmp_path):
    """Archivio dei regimi costruito dal campione VERO di Ragusa (tre aree di livello 3) più un poligono sintetico di
    livello 2: il livello 3 lo vede solo sic_ppr_livello_3 (esclude per legge), il 2 solo sic_ppr_regimi_normativi."""
    l3, r = reg["sic_ppr_livello_3"], reg["sic_ppr_regimi_normativi"]
    assert (l3["effetto"], l3["effetto_prudente"], l3["origine_effetto"]) == ("esclude", "esclude", "legge")
    assert l3["archivi"] == ["sic_ppr_regimi_normativi"] and l3["solo_tipi"] == ["livello di tutela 3"]
    assert r["senza_tipi"] == ["livello di tutela 3"] and (r["effetto"], r["effetto_prudente"]) == ("condiziona", "esclude")
    fs = sicilia.feature_esri(json.loads((CAMPIONI / "sicilia_rg_regimi.json").read_bytes().decode("utf-8")))
    righe = [(g, f"Ragusa: livello di tutela {sicilia.livello_tutela(a)}", f"livello di tutela {sicilia.livello_tutela(a)}",
              {"livello": sicilia.livello_tutela(a)}) for g, a in fs]
    g3 = fs[0][0]
    c = in_metri(g3.representative_point())
    accanto = in_gradi(box(c.x + 5000, c.y, c.x + 5200, c.y + 200))
    righe.append((accanto, "Ragusa: livello di tutela 2", "livello di tutela 2", {"livello": 2}))
    costruisci_strato(r, righe, tmp_path)
    ctx = {"regione": "Sicilia", "dati": str(tmp_path)}
    dentro3 = g3.intersection(in_gradi(box(c.x - 20, c.y - 20, c.x + 20, c.y + 20)))
    e = {x["strato"]: x for x in sicilia.valuta(dentro3, ctx)}
    assert e["sic_ppr_livello_3"]["esito"] == "interferenza" and e["sic_ppr_regimi_normativi"]["esito"] == "nessuna"
    assert e["sic_ppr_livello_3"]["letture"]["norma"]["effetto"] == "esclude"
    assert e["sic_ppr_livello_3"]["letture"]["norma"]["quota_esclusa"] > 0.99
    assert "Livello di tutela 3" in e["sic_ppr_livello_3"]["nota"]
    e2 = {x["strato"]: x for x in sicilia.valuta(in_gradi(box(c.x + 5050, c.y + 50, c.x + 5100, c.y + 100)), ctx)}
    assert e2["sic_ppr_regimi_normativi"]["esito"] == "interferenza" and e2["sic_ppr_livello_3"]["esito"] == "nessuna"
    assert "Livelli di tutela 1–2" in e2["sic_ppr_regimi_normativi"]["nota"]
    # nessun archivio proprio: la costruzione lo salta (nessuno scarico nuovo)
    assert RG.costruisci_tutti("regioni.sicilia", {}, tmp_path, solo=["sic_ppr_livello_3"]) == \
        {"sic_ppr_livello_3": "nessun archivio proprio: legge sic_ppr_regimi_normativi"}


# ------------------------------------------------------------------------------------------------ 8–9. Liguria
def test_liguria_articoli_ptcp_e_aree_di_crisi(reg):
    c, m = reg["lig_ptcp_conservazione"]["norma"], reg["lig_ptcp_mantenimento"]["norma"]
    for art in ("art. 39", "art. 43", "art. 48", "art. 51"):
        assert art in c
    assert "art. 52" in m and "art. 49 ter" in m
    assert "ptcp_ass_ins_norme.pdf" in reg["lig_ptcp_conservazione"]["note"]
    assert (reg["lig_ptcp_conservazione"]["effetto"], reg["lig_ptcp_conservazione"]["effetto_prudente"]) == \
        ("condiziona", "esclude")
    r = next(x for x in idonee.carica_regole()["regola"] if x["id"] == "lig_3a12_crisi")
    assert "Perimetro per comune intero: verificare la delimitazione nel decreto MIMIT dell'area di crisi" in r["nota"]
