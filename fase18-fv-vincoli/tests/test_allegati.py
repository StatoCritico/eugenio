"""Prove degli allegati della relazione (decisione di Paolo, 02/12/2026, D9): Allegato 1 (legislazione regionale),
Allegato 2 (verifiche non fatte automaticamente), Allegato 3 (licenze), con il registro vero e esiti sintetici di un
terreno in Emilia-Romagna, uno in Puglia, uno in una regione senza modulo regionale (Marche) e una regione ignota.
Nessuna rete."""
from __future__ import annotations

import sys
import tomllib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import fv_vincoli as FV  # noqa: E402
from fv_vincoli import allegati as AL, avvisi  # noqa: E402
from fv_vincoli.idonee import REGIONI  # noqa: E402

REG = FV.registro()
PER_ID = {s["id"]: s for s in REG}


def _e(sid, esito="nessuna", **k):
    s = PER_ID[sid]
    return {"strato": sid, "nome": s["nome"], "gruppo": s["gruppo"], "effetto": s["effetto"], "esito": esito,
            "licenza": s["licenza"], "fonte": s["fonte"], **k}


def _esito(regione, esiti, comune="", **k):
    out = {"regione": regione, "esiti": esiti, "comune": {"nome": comune, "regione": regione} if comune else None,
           "idoneita": {"classe": "ordinaria"}, "agrivoltaico": False, "cer": False,
           "cumulo": {"disponibile": True, "fasce": [{"km": 5, "n": 3, "mwp": 2.0}], "nota_nc": "include TZ-SAM"},
           "concorrenza": {"disponibile": True, "fasce": [{"km": 5, "econnextion": {"mw": 12.0},
                                                           "via": {"n": 1, "a_parte": [{"stato": "scaduto", "n": 1}]}}],
                           "archivi": [{"id": "econnextion", "attribuzione": "Elaborazione su dati Terna", "licenza": "dati Terna"},
                                       {"id": "progetti_via_mase", "attribuzione": "Portale VIA MASE", "licenza": "non dichiarata"},
                                       {"id": "impianti_fer_puglia", "attribuzione": "Anagrafe FER Puglia", "licenza": "non dichiarata"}]}}
    out.update(k)
    out["licenze"] = avvisi.licenze(out["esiti"], REG, out["cumulo"])
    return out


def esito_er():
    return _esito("Emilia-Romagna", [
        _e("er_dbtr_strade", "fascia"), _e("er_paesaggio_136", "interferenza"),
        _e("er_frane_p3", "non_disponibile", nota="fuori dalle Unità di gestione della variante PAI 2025 (Reno, …)"),
        _e("er_fasce_pai_var_a", "non_disponibile", nota="archivio non ancora preparato sul server"),
        _e("er_siti_contaminati", "vicino"), _e("er_alluvioni_pgra3_p2", "interferenza"),
        _e("iffi_frane", "interferenza"), _e("beni_culturali_vincolati", "vicino"), _e("econnextion", "vicino"),
        _e("impianti_fv_osm", "vicino", licenza="ODbL 1.0 (© OpenStreetMap contributors) + CC BY-NC 4.0 (TZ-SAM)"),
        _e("impianti_fv_tzsam", "vicino"), _e("vincolo_idrogeologico", "non_disponibile")], comune="Rimini", cer=True)


def esito_puglia():
    return _esito("Puglia", [
        _e("pug_pptr_ucp_esclude", "interferenza", nota="Contesti: Coni visuali (NTA art. 88); Rete tratturi (NTA art. 82)",
           elementi=[{"nome": "Cono visuale", "tipo": "UCP – Coni visuali"}]),
        _e("pug_rr24_non_idonee", "interferenza"), _e("pug_pptr_bp_142", "nessuna"), _e("pug_pai_alluvioni_ap", "nessuna")],
        comune="Altamura", agrivoltaico=True)


def esito_marche():
    return _esito("Marche", [_e("paesaggio_142_acque", "interferenza"), _e("frane_pai_p2", "vicino"),
                             _e("alluvioni_p2", "nessuna"), _e("strade_principali", "vicino")], comune="Tavullia")


def _voci(a):
    return {x["id"]: x for x in a["verifiche"]["voci"]}


def test_testi_coprono_tutte_le_regioni():
    d = AL.testi()
    nomi = {r["nome"] for r in d["regione"]}
    assert nomi == set(REGIONI)                                  # 20 regioni, ognuna col suo testo
    for r in d["regione"]:
        for k in ("legge_aree_idonee", "stato_legge", "paesaggio", "bacino", "autorita_bacino", "verificata", "affidabilita"):
            assert r.get(k), (r["nome"], k)
    moduli = {r["nome"] for r in d["regione"] if r.get("modulo")}
    assert {"Emilia-Romagna", "Puglia", "Basilicata", "Umbria", "Toscana", "Sicilia", "Sardegna", "Piemonte",
            "Liguria", "Trentino-Alto Adige"} <= moduli   # 18/12/2026
    # verifica del 02/12/2026 (REGIONI_ALLEGATO1.md): le 16 regioni senza modulo e la Basilicata hanno piano paesaggistico
    # e bacino letti sulle fonti ufficiali, con quello che resta da confermare scritto a parte
    for r in d["regione"]:
        if r["nome"] in ("Emilia-Romagna", "Puglia", "Umbria"):
            continue
        assert "02/12/2026" in r["verificata"] and "ancora_da_verificare" in r, r["nome"]
        assert "informazioni generali" not in r["affidabilita"], r["nome"]
        assert r.get("autorita_bacino", "").startswith("Autorità di bacino"), r["nome"]
    per_nome = {r["nome"]: r for r in d["regione"]}
    assert "NON è approvato" in per_nome["Basilicata"]["paesaggio"] and "D.G.R. 814" in per_nome["Basilicata"]["paesaggio"]
    assert "D.C.R. n. 951" in per_nome["Lombardia"]["paesaggio"] and "D.C.R. n. 5 del 21/04/2021" in per_nome["Lazio"]["paesaggio"]
    assert "D.P.C.M. 29/01/2026" in per_nome["Toscana"]["bacino"] and "Delibere CIP n. 68 e 67" in per_nome["Lazio"]["salvaguardia"]
    assert "D.A. 25/GAB" in per_nome["Sicilia"]["paesaggio"] and "L.R. 21/03/2024 n. 4" in per_nome["Marche"]["legge_aree_idonee"]
    assert per_nome["Lazio"]["ancora_da_verificare"] == "" and per_nome["Piemonte"]["ancora_da_verificare"] == ""
    for r in d["regione"]:                                       # i moduli dichiarati esistono
        if r.get("modulo"):
            assert FV.modulo(r["modulo"]) is not None
    # voci dell'allegato 2: id unici, categorie note, condizioni scritte bene
    ids = [v["id"] for v in d["verifica"]]
    assert len(ids) == len(set(ids))
    for v in d["verifica"]:
        assert v["categoria"] in AL.ORDINE_CATEGORIE and v["quando"] and v["voce"] and v["chi"], v["id"]
        for c in v["quando"]:
            assert c.split(":")[0] in ("sempre", "presente", "trovato", "non_disponibile", "letto", "testo", "agrivoltaico",
                                       "cer", "idonea", "cumulo", "via_a_parte", "senza_modulo", "legge_regionale"), c
        for r in v.get("regioni") or []:
            assert r in REGIONI
    # niente dati GME/EEX nei testi
    testo = (Path(AL.TESTI)).read_text(encoding="utf-8")
    for x in ("PUN", "PSV", "TTF", "GME", "EEX"):
        assert f" {x} " not in testo and f"{x}," not in testo
    tomllib.loads(testo)


def test_emilia_romagna():
    a = AL.allegati(esito_er(), REG)
    assert set(a) == {"versione", "regione", "legislazione", "verifiche", "licenze", "rischi"} and a["regione"] == "Emilia-Romagna"
    g = a["legislazione"]
    assert g["titolo"] == "Allegato 1 – Nota sulla legislazione regionale" and g["specifica"] and g["modulo"]
    testo = " ".join(v["testo"] for v in g["voci"])
    assert "L.R. 29/05/2026 n. 5" in testo and "L.R. 27/10/2026 n. 15" in testo and "DGR 1018/2026" in testo
    assert "III ciclo" in testo and "variante al PAI 2025" in testo
    assert "Autorità di bacino distrettuale del fiume Po" in g["autorita_bacino"] and g["verificata"]
    classi = {c["classe"]: c for c in g["cartografie"]}
    assert {"salvaguardia", "ricognitivo", "ufficiale"} <= set(classi)
    assert any(x["strato"] == "er_alluvioni_pgra3_p2" for x in classi["salvaguardia"]["strati"])
    assert any(x["strato"] == "er_paesaggio_136" and x["trovato"] for x in classi["ricognitivo"]["strati"])
    assert all(x["strato"] != "er_frane_p3" for c in g["cartografie"] for x in c["strati"])     # non disponibile: non letto
    assert "art. 11-bis" in " ".join(g["nazionale"]["paragrafi"])
    # Allegato 2: strati non disponibili, copertura parziale, D13, variante PAI con gli strati mancanti dentro, CER
    v = _voci(a)
    assert v["strato:er_frane_p3"]["categoria"] == "copertura" and "Unità di gestione" in v["strato:er_frane_p3"]["motivo"]
    assert "strato:er_fasce_pai_var_a" not in v and "Non disponibili su questo server" in v["er_fasce_variante"]["motivo"]
    assert "strato:vincolo_idrogeologico" not in v and "er_vincolo_idrogeologico" in v       # sostituito dalla voce ER
    assert "er_fuori_uom" in v and "er_strade_d13" in v and "fascia di 20 m" in v["er_strade_d13"]["motivo"]
    assert v["er_strade_d13"]["chi"].startswith("Comune di Rimini")
    for k in ("cdu", "usi_civici", "linee_mt_bt", "gasdotti", "acquedotti", "cer", "impianti_esistenti", "via_a_parte",
              "er_siti_aperti", "er_colture", "er_mappatura", "minimo_legge", "perimetri_siti"):
        assert k in v, k
    assert "piano_paesaggistico" not in v and "pug_coni" not in v and "fasce_strade_naz" not in v
    cats = [x["categoria"] for x in a["verifiche"]["voci"]]
    assert cats == sorted(cats, key=AL.ORDINE_CATEGORIE.index)                              # in ordine di categoria
    assert a["verifiche"]["in_ogni_caso"] and all(x["categoria_nome"] for x in a["verifiche"]["voci"])
    # Allegato 3: CC BY-SA perché IFFI trova qualcosa (D16), asterisco TZ-SAM, aggregati, mai mostrati
    lz = a["licenze"]
    assert lz["licenza"] == "CC BY-SA 4.0" and lz["asterisco"] and ("IFFI" in lz["testo_licenza"] or "Inventario" in lz["testo_licenza"])
    agg = {x["strato"] for x in lz["aggregati"]}
    assert agg == {"econnextion", "progetti_via_mase"}                       # FER Puglia non ha contato nulla
    assert {x["strato"] for x in lz["non_mostrati"]} == {"beni_culturali_vincolati"}
    licenze_mostrate = {m["licenza"] for m in lz["mostrati"]}
    assert "ODbL 1.0" in licenze_mostrate and not any("NC" in x for x in licenze_mostrate)
    note = " ".join(lz["note"])
    assert "TZ-SAM" in note and "CC BY-NC 4.0" in note and "ODbL" in note and "0,45, 0,65 o 0,50 MWp" in note
    assert AL.righe_csv(a)[0][0] and len(AL.righe_csv(a)) == len(a["verifiche"]["voci"])


def test_puglia():
    a = AL.allegati(esito_puglia(), REG)
    g = a["legislazione"]
    testo = " ".join(v["testo"] for v in g["voci"])
    assert g["specifica"] and "L.R. 24/11/2026 n. 26" in testo and "PPTR" in testo and "R.R. 24/2010" in testo
    assert "Appennino meridionale" in g["autorita_bacino"]
    v = _voci(a)
    for k in ("pug_coni", "pug_81_82", "pug_agrivoltaico", "pug_soglie", "pug_nta", "pug_pregio", "pug_pai", "agrivoltaico"):
        assert k in v, k
    assert "fascia A, 3 kW" in v["pug_coni"]["motivo"] and v["pug_81_82"]["chi"].startswith("Comune di Altamura")
    assert "er_strade_d13" not in v and "piano_paesaggistico" not in v and "cer" not in v
    lz = a["licenze"]
    assert lz["licenza"] == "CC BY 4.0"
    nm = {x["strato"]: x for x in lz["non_mostrati"]}
    assert set(nm) == {"pug_rr24_non_idonee", "pug_pai_alluvioni_ap"} and "SIT Puglia" in nm["pug_rr24_non_idonee"]["motivo"]
    assert any(m["licenza"] == "IODL 2.0" for m in lz["mostrati"])


def test_regione_senza_modulo_e_ignota():
    a = AL.allegati(esito_marche(), REG)
    g = a["legislazione"]
    assert g["specifica"] and not g["modulo"] and "Appennino centrale" in g["autorita_bacino"]
    assert "da verificare" in g["affidabilita"] and "PPAR" in g["ancora_da_verificare"]
    assert any("L.R. 21/03/2024 n. 4" in v["testo"] for v in g["voci"])
    assert any(v["tema"] == "Piani adottati in salvaguardia" and "26/05/2026" in v["testo"] for v in g["voci"])
    v = _voci(a)
    assert {"piano_paesaggistico", "pai_distretto", "fasce_strade_naz", "art142_c2"} <= set(v)
    assert "Marche" in v["piano_paesaggistico"]["motivo"] and "Appennino centrale" in v["pai_distretto"]["chi"]
    assert "legge_regionale" not in v                                          # nelle Marche solo progetti di legge
    assert {x["strato"] for x in a["licenze"]["non_mostrati"]} == {"paesaggio_142_acque"}
    assert a["licenze"]["licenza"] == "CC BY 4.0"                              # alluvioni CC BY-SA lette senza trovare nulla
    # Piemonte (modulo regionale dal 18/12/2026): la voce generica sulla legge lascia il posto a quella del Piemonte
    p = AL.allegati({**esito_marche(), "regione": "Piemonte"}, REG)
    vp = _voci(p)
    assert "legge_regionale" not in vp and "piano_paesaggistico" not in vp
    assert {"pie_legge_regionale", "pie_ppr_p4", "pie_pai", "pie_elettrodotti"} <= set(vp)
    assert "L.R. 28/07/2026 n. 15" in p["legislazione"]["voci"][0]["testo"]
    # regione con un nome diverso e regione ignota: testo generico onesto
    assert AL.allegati({**esito_marche(), "regione": "Friuli Venezia Giulia"}, REG)["legislazione"]["specifica"]
    x = AL.allegati({**esito_marche(), "regione": "", "comune": None}, REG)
    assert not x["legislazione"]["specifica"] and "non ha ancora raccolto" in x["legislazione"]["voci"][0]["testo"]
    assert x["verifiche"]["voci"] and x["licenze"]["titolo"] == "Allegato 3 – Nota sulle licenze"


def test_analisi_porta_gli_allegati(tmp_path, monkeypatch):
    """`analizza` mette gli allegati nella risposta (anche senza archivi: tutto «non disponibile»)."""
    from shapely.geometry import box
    from fv_vincoli import analisi as FA
    strati = [s for s in REG if s["id"] in ("natura2000", "paesaggio_136", "frane_pai_p3")]
    monkeypatch.setattr(FA, "modulo", lambda nome: None)
    e = FA.analizza(box(12.5, 44.02, 12.506, 44.024), 500, dati=tmp_path, strati=strati, regione="Lazio")
    a = e["allegati"]
    assert a["regione"] == "Lazio" and "PTPR" not in a["legislazione"]["voci"][0]["testo"]
    assert {x["id"] for x in a["verifiche"]["voci"]} >= {"strato:natura2000", "strato:paesaggio_136", "cdu", "piano_paesaggistico"}


def test_fonti_regionali_fuori_regione(tmp_path, monkeypatch):
    """Strati nazionali con fonti solo regionali (vincolo idrogeologico, incendi regionali, siti contaminati della
    Puglia): fuori dalle regioni coperte l'allegato 2 non cita la fonte regionale (testo generico `fonte_altrove`, niente
    url) e «Fonti e attribuzioni» non la elenca (02/12/2026); nella regione coperta la fonte resta."""
    from shapely.geometry import box
    from fv_vincoli import analisi as FA
    regionali = ("vincolo_idrogeologico", "incendi_regionali", "siti_bonifica")
    for sid in regionali:
        assert PER_ID[sid]["copertura"] != "nazionale" and PER_ID[sid]["fonte_altrove"]
    assert not AL.fuori_copertura(PER_ID["natura2000"], "Marche")
    assert AL.fuori_copertura(PER_ID["siti_bonifica"], "Marche") and not AL.fuori_copertura(PER_ID["siti_bonifica"], "Puglia")
    assert not AL.fuori_copertura(PER_ID["vincolo_idrogeologico"], "Friuli Venezia Giulia")
    nd = [_e(sid, "non_disponibile", nota="archivio non ancora preparato sul server") for sid in regionali]
    v = _voci(AL.allegati(_esito("Marche", nd, comune="Tavullia"), REG))
    for sid in regionali:
        m = v[f"strato:{sid}"]["motivo"]
        assert "Puglia" not in m and "Piemonte" not in m and "Sardegna" not in m and "http" not in m, m
        assert "Marche" in m and PER_ID[sid]["fonte_altrove"] in m
    v = _voci(AL.allegati(_esito("Puglia", nd, comune="Altamura"), REG))
    assert "Regione Puglia – SIT" in v["strato:siti_bonifica"]["motivo"] and "http" in v["strato:siti_bonifica"]["motivo"]
    assert "Puglia (SIT)" in v["strato:vincolo_idrogeologico"]["motivo"]
    assert "Sardegna" not in v["strato:incendi_regionali"]["motivo"]          # la Puglia non è coperta dagli incendi
    # analisi: le fonti regionali non disponibili fuori regione non vanno in «Fonti e attribuzioni»
    strati = [s for s in REG if s["id"] in regionali + ("natura2000",)]
    monkeypatch.setattr(FA, "modulo", lambda nome: None)
    for regione, attese in (("Marche", set()), ("Puglia", {"siti_bonifica", "vincolo_idrogeologico"})):
        e = FA.analizza(box(12.74, 43.908, 12.7445, 43.911), 500, dati=tmp_path, strati=strati, regione=regione)
        fonti = {f.get("strato") for f in e["fonti"]}
        assert fonti & set(regionali) == attese, regione
        assert "natura2000" in fonti
        testo = " ".join(x["motivo"] for x in e["allegati"]["verifiche"]["voci"])
        assert ("SIT Puglia" in testo or "Regione Puglia" in testo) == (regione == "Puglia")


def test_allegato_2_per_ufficio():
    """Allegato 2 raggruppato per ufficio o ente da interpellare (decisione di Paolo, 02/12/2026, risposta B): ogni voce
    e ogni «a chi chiedere» degli strati ha un ufficio delle regole [[ufficio]]; per gruppo voci, perché deduplicato,
    cosa chiedere; pagina e CSV restano per voce."""
    d = AL.testi()
    for v in d["verifica"]:                                   # ogni voce ha cosa chiedere e un ufficio riconosciuto
        assert v.get("chiedere"), v["id"]
        assert AL.ufficio_di(AL._riempi(v["chi"], {"comune": "Comune di X", "autorita_bacino": "Autorità di bacino Y"}), d)[0], v["id"]
    for k, chi in d["chi_strato"].items():
        assert AL.ufficio_di(chi.replace("{autorita_bacino}", "Autorità di bacino Y"), d)[0], k
    assert AL.ufficio_di("Regione (ufficio Natura 2000) e MASE", d) == ("regione", ["nazionale"])
    assert AL.ufficio_di("ente proprietario della strada; gestore ferroviario; Comune di X", d)[0] == "gestori"
    assert AL.ufficio_di("Geoportale nazionale (MASE)", d)[0] == "nazionale"
    assert AL.ufficio_di("qualcuno che non conosciamo", d) == (None, [])
    assert AL.nome_breve("Pericolosità idraulica bassa (P1, scarsa probabilità di alluvioni)") == "Pericolosità idraulica bassa"
    assert AL.nome_breve("Aree aeroportuali (DBTR)") == "Aree aeroportuali (DBTR)"
    e = esito_er()
    e["esiti"] += [_e("iba", "non_disponibile"), _e("ramsar", "non_disponibile"), _e("suolo_consumato", "non_disponibile")]
    a = AL.allegati(e, REG)
    v, u = a["verifiche"]["voci"], {g["id"]: g for g in a["verifiche"]["uffici"]}
    assert sum(g["n"] for g in u.values()) == len(v) and len(u) < len(v) / 2      # ogni voce in un solo gruppo
    assert all(x["ufficio"] in u for x in v)
    assert list(u)[0] == "comune" and list(u).index("regione") < list(u).index("nazionale")   # ordine delle regole
    assert u["comune"]["nome"] == "Comune di Rimini" and "Destinazione urbanistica" in u["comune"]["voci"]
    assert any("certificato di destinazione urbanistica" in c.lower() for c in u["comune"]["chiedere"])
    assert u["regione"]["nome"] == "Regione Emilia-Romagna"
    n = u["nazionale"]                                                              # perché deduplicato col numero
    assert n["n"] == 3 and n["perche"] == ["archivio non ancora preparato sul server (3)"] and len(n["chiedere"]) == 1
    assert u["gestori"]["voci"] == ["Linee elettriche di media e bassa tensione (MT/BT)", "Gasdotti", "Acquedotti e fognature"]
    assert not u["comune"]["rif"]                       # nessuna sigla interna nella relazione
    assert any(p.startswith("non disponibili su questo server: Fascia fluviale A") for p in u["bacino"]["perche"])
    righe = AL.righe_uffici(a)
    assert len(righe) == len(u) and all(len(r) == 3 for r in righe)
    assert righe[0][0].startswith("Comune di Rimini") and "voci: " in righe[0][1] and "Perché: " in righe[0][1]
    assert len(AL.righe_csv(a)) == len(v)                                           # il CSV resta per voce
    # regione ignota: «Regione» senza nome
    x = AL.allegati({**esito_marche(), "regione": "", "comune": None}, REG)
    assert any(g["nome"] == "Regione" for g in x["verifiche"]["uffici"])
