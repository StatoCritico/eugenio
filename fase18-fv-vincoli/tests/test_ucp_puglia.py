"""Ulteriori contesti (UCP) del PPTR Puglia divisi per effetto sul fotovoltaico a terra (decisione di Paolo del
02/12/2026): classificazione per tipo, scarico unico in tre archivi, ripartizione del vecchio archivio unico, esiti nelle
due letture. Servizi finti e archivi sintetici: nessuna rete."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from shapely.geometry import box

QUI = Path(__file__).resolve().parent
sys.path.insert(0, str(QUI.parent))

import fv_vincoli as FV  # noqa: E402
from fv_vincoli import archivio as FR  # noqa: E402
from fv_vincoli.regioni import puglia as PUG  # noqa: E402

T = box(16.5194, 40.8486, 16.5230, 40.8508)            # terreno sintetico in Murgia (Altamura)
DENTRO = box(16.519, 40.848, 16.524, 40.851)           # copre tutto il terreno
LONTANO = box(16.60, 40.90, 16.61, 40.91)              # a più di 300 m

# foglie UCP del gruppo «PPTR aggiornato alla DGR 1155/2026» (servizio letto il 02/12/2026), con i nomi esatti del SIT
UCP_SIT = ["Lame e gravine", "Doline", "Geositi (fascia tutela)", "Inghiottitoi", "Cordoni dunari", "Grotte", "Versanti",
           "Sorgenti", "Reticolo idrografico di connessione della R.E.R.", "Aree di rispetto dei boschi", "Aree umide",
           "Prati e pascoli naturali", "Formazioni arbustive in evoluzione naturale", "Siti di rilevanza naturalistica",
           "Aree di rispetto dei parchi e delle riserve regionali", "a - siti interessati da beni storico culturali",
           "b - aree appartenenti alla rete dei tratturi", "c - aree a rischio archeologico", "Rete tratturi",
           "Siti storico culturali", "Zone interesse archeologico", "Citta consolidata", "Paesaggi rurali",
           "Luoghi panoramici (poligoni)", "Strade a valenza paesaggistica (poligoni)", "Strade panoramiche (poligoni)",
           "Coni visuali"]


# ------------------------------------------------------------------------------------------------ classificazione
def test_ogni_ucp_del_servizio_ha_un_tipo_e_un_articolo():
    for n in UCP_SIT:
        k, art, eff, cert = PUG.contesto_ucp(n)
        assert k != PUG.UCP_IGNOTO[0], n
        assert art.startswith("NTA art") and eff in PUG.UCP_STRATI and cert in ("alta", "media", "bassa"), n
    chiavi = [PUG.contesto_ucp(n)[0] for n in UCP_SIT]
    assert len(set(chiavi)) == len(chiavi)                       # un tipo per strato del SIT


@pytest.mark.parametrize("nome, effetto, articolo", [
    ("Siti di rilevanza naturalistica", "esclude", "art. 73"),
    ("Aree di rispetto dei boschi", "esclude", "art. 63"),
    ("Prati e pascoli naturali", "esclude", "art. 66"),
    ("Versanti", "esclude", "art. 53"),
    ("Lame e gravine", "esclude", "art. 54"),
    ("Sorgenti", "esclude", "art. 48"),
    ("Paesaggi rurali", "esclude", "art. 83"),
    ("Coni visuali", "esclude", "88 c. 2 lett. a4"),
    ("Rete tratturi", "esclude", "art. 82"),
    ("Reticolo idrografico di connessione della R.E.R.", "esclude", "art. 47"),           # D19.2
    ("c - aree a rischio archeologico", "condiziona", "art. 81 c. 3 bis"),
    ("Doline", "esclude", "art"),                                                      # D19.1
    ("Citta consolidata", "segnala", "art"),
    ("Strade panoramiche (poligoni)", "segnala", "art"),
    ("UCP – Siti di rilevanza naturalistica", "esclude", "art. 73"),           # dal `tipo` degli archivi
    ("ucp - città consolidata", "segnala", "art"),                             # maiuscole, accenti, trattino
])
def test_effetto_per_tipo(nome, effetto, articolo):
    _k, art, eff, _c = PUG.contesto_ucp(nome)
    assert eff == effetto and articolo in art


def test_contesto_ignoto_va_in_condiziona():
    assert PUG.contesto_ucp("Nuovo contesto 2027") == PUG.UCP_IGNOTO
    assert PUG.UCP_IGNOTO[2] == "condiziona"
    assert PUG.attributi_ucp("Nuovo contesto 2027")["effetto_nta"] == "condiziona"


def test_registro_tre_strati_ucp():
    per_id = {s["id"]: s for s in FV.registro()}
    assert "pug_pptr_ucp" not in per_id
    attesi = {"pug_pptr_ucp_esclude": ("esclude", "esclude"), "pug_pptr_ucp_condiziona": ("condiziona", "esclude"),
              "pug_pptr_ucp_segnala": ("condiziona", "condiziona")}                 # DF (prima D19.3)
    for sid, (norma, prudente) in attesi.items():
        s = per_id[sid]
        assert (s["effetto"], s["effetto_prudente"]) == (norma, prudente), sid
        assert s["modulo"] == "regioni.puglia" and s["regione"] == "Puglia" and s["mostrabile"] is True
        assert s["licenza"] == "IODL 2.0" and s["gruppo"] == "paesaggio" and not s.get("sostituisce")
    assert set(PUG.UCP_STRATI.values()) == set(attesi)
    # nessun riferimento rimasto al vecchio id nelle regole delle aree idonee
    testo = (QUI.parent / "fv_vincoli" / "regole_idonee.toml").read_text(encoding="utf-8")
    assert '"pug_pptr_ucp"' not in testo


# ------------------------------------------------------------------------------------------------ scarico (servizio finto)
STRATI = [{"id": 2, "name": "PPTR aggiornato alla DGR 1155/2026", "subLayerIds": [8, 14, 22, 37, 54, 99],
           "parentLayerId": -1},
          {"id": 8, "name": "Lame e gravine", "subLayerIds": None, "parentLayerId": 2},
          {"id": 14, "name": "Versanti", "subLayerIds": None, "parentLayerId": 2},
          {"id": 22, "name": "Reticolo idrografico di connessione della R.E.R.", "subLayerIds": None, "parentLayerId": 2},
          {"id": 37, "name": "Siti di rilevanza naturalistica", "subLayerIds": None, "parentLayerId": 2},
          {"id": 54, "name": "Citta consolidata", "subLayerIds": None, "parentLayerId": 2},
          {"id": 99, "name": "Nuovo contesto 2027", "subLayerIds": None, "parentLayerId": 2}]


def _quadrato(x, y, d=0.002, **p):
    return {"type": "Feature", "properties": p,
            "geometry": {"type": "Polygon", "coordinates": [[[x, y], [x + d, y], [x + d, y + d], [x, y + d], [x, y]]]}}


@pytest.fixture()
def servizio(monkeypatch):
    chiesti = []

    def finto(url, c=None, where="1=1", bbox=None, **k):
        chiesti.append(int(url.rsplit("/", 1)[1]))
        return [_quadrato(16.52, 40.85, DENOMINAZI=f"elemento {chiesti[-1]}", CODICE="IT9120007")]
    monkeypatch.setattr(PUG, "arcgis_features", finto)
    monkeypatch.setattr(PUG, "arcgis_strati", lambda url, c=None: STRATI)
    return chiesti


def test_righe_pptr_con_tipo_negli_attributi(servizio):
    tutti, info = PUG.righe_pptr("ucp", c=object(), strati_servizio=STRATI)
    assert servizio == [8, 14, 22, 37, 54, 99]
    per_tipo = {r[2]: r[3] for r in tutti}
    assert per_tipo["UCP – Siti di rilevanza naturalistica"]["effetto_nta"] == "esclude"
    assert per_tipo["UCP – Siti di rilevanza naturalistica"]["articolo_nta"].startswith("NTA art. 73")
    assert per_tipo["UCP – Siti di rilevanza naturalistica"]["codice"] == "IT9120007"
    assert per_tipo["UCP – Reticolo idrografico di connessione della R.E.R."]["contesto"] == "reticolo_rer"
    assert per_tipo["UCP – Citta consolidata"]["effetto_nta"] == "segnala"
    assert per_tipo["UCP – Nuovo contesto 2027"]["contesto"] == "altro"
    assert info["contesti_non_classificati"] == ["Nuovo contesto 2027"]
    servizio.clear()
    escl, _ = PUG.righe_pptr("ucp_esclude", c=object(), strati_servizio=STRATI)
    assert servizio == [8, 14, 22, 37] and {r[3]["effetto_nta"] for r in escl} == {"esclude"}


def test_scarica_un_solo_scarico_per_tre_archivi_e_alias(servizio, tmp_path, monkeypatch):
    monkeypatch.setattr(PUG, "client", lambda *a, **k: object())
    esito = PUG.scarica(tmp_path, solo=["pug_pptr_ucp"])           # vecchio id: costruisce i tre archivi
    assert set(esito) == set(PUG.UCP_STRATI.values())
    assert esito["pug_pptr_ucp_esclude"] == 4 and esito["pug_pptr_ucp_condiziona"] == 1
    assert esito["pug_pptr_ucp_segnala"] == 1
    assert sorted(servizio) == [8, 14, 22, 37, 54, 99]               # ogni strato del SIT letto una volta sola
    info = FR.leggi_info(tmp_path / "pug_pptr_ucp_esclude.sqlite")
    assert info["id"] == "pug_pptr_ucp_esclude" and info["licenza"] == "IODL 2.0" and "1155/2026" in info["edizione"]
    tipi = {t for _g, _n, t, _a in FR.cerca(tmp_path / "pug_pptr_ucp_condiziona.sqlite", (16, 40, 17, 41))}
    assert tipi == {"UCP – Nuovo contesto 2027"}


# ------------------------------------------------------------------------------------------------ vecchio archivio unico
def test_ripartisci_vecchio_archivio(tmp_path):
    FR.scrivi_archivio(tmp_path / "pug_pptr_ucp.sqlite",
                       {"id": "pug_pptr_ucp", "edizione": "PPTR aggiornato alla DGR 1155/2026",
                        "strati_fonte": json.dumps(["37 Siti di rilevanza naturalistica"]),
                        "data_costruzione": "2026-12-01"},
                       [(DENTRO, "Siti di rilevanza naturalistica: Murgia Alta", "UCP – Siti di rilevanza naturalistica",
                         {"codice": "IT9120007"}),
                        (DENTRO, "Aree di rispetto dei boschi", "UCP – Aree di rispetto dei boschi", {}),
                        (LONTANO, "Reticolo RER", "UCP – Reticolo idrografico di connessione della R.E.R.", {}),
                        (LONTANO, "Città consolidata (ALTAMURA)", "UCP – Citta consolidata", {"comune": "ALTAMURA"})])
    esito = PUG.ripartisci_ucp(tmp_path)
    assert esito == {"pug_pptr_ucp_esclude": 3, "pug_pptr_ucp_condiziona": "nessun elemento", "pug_pptr_ucp_segnala": 1}
    righe = FR.cerca(tmp_path / "pug_pptr_ucp_esclude.sqlite", (16, 40, 17, 41))
    attr = {n: a for _g, n, _t, a in righe}
    assert attr["Siti di rilevanza naturalistica: Murgia Alta"]["contesto"] == "siti_rilevanza_naturalistica"
    assert attr["Siti di rilevanza naturalistica: Murgia Alta"]["codice"] == "IT9120007"
    info = FR.leggi_info(tmp_path / "pug_pptr_ucp_segnala.sqlite")
    assert info["edizione"].endswith("1155/2026") and "2026-12-01" in info["ripartito_da"]
    with pytest.raises(FileNotFoundError):
        PUG.ripartisci_ucp(tmp_path / "vuota")


# ------------------------------------------------------------------------------------------------ esiti nelle due letture
@pytest.fixture()
def dati(tmp_path):
    for sid, righe in {
        "pug_pptr_ucp_esclude": [(DENTRO, "Siti di rilevanza naturalistica: Murgia Alta",
                                  "UCP – Siti di rilevanza naturalistica", PUG.attributi_ucp("Siti di rilevanza naturalistica")),
                                 (DENTRO, "Aree di rispetto dei boschi", "UCP – Aree di rispetto dei boschi",
                                  PUG.attributi_ucp("Aree di rispetto dei boschi"))],
        "pug_pptr_ucp_condiziona": [(DENTRO, "Reticolo RER", "UCP – Reticolo idrografico di connessione della R.E.R.",
                                     PUG.attributi_ucp("Reticolo idrografico di connessione della R.E.R."))],
        "pug_pptr_ucp_segnala": [(LONTANO, "Città consolidata (ALTAMURA)", "UCP – Citta consolidata",
                                  PUG.attributi_ucp("Citta consolidata"))],
    }.items():
        FR.scrivi_archivio(tmp_path / f"{sid}.sqlite", {"id": sid, "mostrabile": "true"}, righe)
    return tmp_path


def test_valuta_ucp_per_effetto(dati):
    e = {x["strato"]: x for x in PUG.valuta(T, {"dati": dati, "regione": "Puglia"})}
    escl, cond, segn = e["pug_pptr_ucp_esclude"], e["pug_pptr_ucp_condiziona"], e["pug_pptr_ucp_segnala"]
    assert escl["esito"] == "interferenza" and escl["quota"] == 1.0
    assert escl["letture"]["norma"]["effetto"] == "esclude" and escl["letture"]["prudente"]["effetto"] == "esclude"
    assert escl["letture"]["norma"]["quota_esclusa"] == 1.0
    assert "Siti di rilevanza naturalistica (NTA art. 73 c. 4 lett. a2)" in escl["nota"]
    assert "Aree di rispetto dei boschi (NTA art. 63" in escl["nota"] and "4.4.1 parte seconda" in escl["nota"]
    assert cond["letture"]["norma"]["effetto"] == "condiziona" and cond["letture"]["norma"]["quota_esclusa"] == 0.0
    assert cond["letture"]["prudente"]["effetto"] == "esclude" and cond["letture"]["prudente"]["quota_esclusa"] == 1.0
    assert "art. 47" in cond["nota"]
    assert segn["esito"] == "nessuna" and segn["effetto"] == "condiziona"          # DF


def test_analisi_murgia_sintetica_esclude_in_tutte_e_due_le_letture(dati, monkeypatch):
    from fv_vincoli import analisi as FA
    vero = FV.modulo

    def solo_puglia(n):
        return vero(n) if n == "regioni.puglia" else None
    monkeypatch.setattr(FA, "modulo", solo_puglia)
    monkeypatch.setattr(sys.modules["fv_vincoli"], "modulo", solo_puglia)
    strati = [s for s in FV.registro() if s["id"] in PUG.UCP_STRATI.values()]
    d = FA.analizza(T, 900, dati=dati, strati=strati, regione="Puglia")
    assert d["aree"]["norma"]["terra"]["utile_m2"] == 0 and d["aree"]["prudente"]["terra"]["utile_m2"] == 0


# ------------------------------------------------------------------------------------------------ decisioni del 02/12/2026
def test_ripartisci_dai_tre_archivi_con_la_tabella_di_oggi(tmp_path):
    """D19.1–2: doline e reticolo RER passano a «esclude» ripartendo i tre archivi già costruiti, senza rete."""
    FR.scrivi_archivio(tmp_path / "pug_pptr_ucp_condiziona.sqlite", {"id": "pug_pptr_ucp_condiziona", "data_costruzione": "x"},
                       [(DENTRO, "Dolina", "UCP – Doline", {"effetto_nta": "condiziona", "contesto": "doline"}),
                        (LONTANO, "Reticolo", "UCP – Reticolo idrografico di connessione della R.E.R.", {"effetto_nta": "condiziona"})])
    FR.scrivi_archivio(tmp_path / "pug_pptr_ucp_esclude.sqlite", {"id": "pug_pptr_ucp_esclude"},
                       [(DENTRO, "Versante", "UCP – Versanti", {"effetto_nta": "esclude"})])
    esito = PUG.ripartisci_ucp(tmp_path)
    assert esito["pug_pptr_ucp_esclude"] == 3 and esito["pug_pptr_ucp_condiziona"] == 0      # riscritto vuoto
    assert FR.cerca(tmp_path / "pug_pptr_ucp_condiziona.sqlite", (16, 40, 17, 41)) == []


def _dati_esclude(tmp_path, righe):
    FR.scrivi_archivio(tmp_path / "pug_pptr_ucp_esclude.sqlite", {"id": "pug_pptr_ucp_esclude"}, righe)
    return tmp_path


def _esclude(dati, potenza):
    return next(x for x in PUG.valuta(T, {"dati": dati, "regione": "Puglia", "potenza_kwp": potenza})
                if x["strato"] == "pug_pptr_ucp_esclude")


def test_soglie_della_4_4_1_con_la_potenza_dell_utente(tmp_path):
    """D19.4: sotto la soglia del contesto «condiziona» invece di «esclude»; la nota c'è sempre."""
    d = _dati_esclude(tmp_path, [(DENTRO, "Siti di rilevanza naturalistica: Bosco Difesa Grande", "UCP – Siti di rilevanza naturalistica",
                                  PUG.attributi_ucp("Siti di rilevanza naturalistica"))])
    e = _esclude(d, 3)
    assert e["effetto"] == "condiziona" and e["letture"]["prudente"]["effetto"] == "condiziona"
    assert e["letture"]["norma"]["esclusa_m2"] == 0 and "Sotto la soglia" in e["nota"] and e["effetto_legge"] == "condiziona"
    e = _esclude(d, 900)
    assert e["letture"]["norma"]["effetto"] == "esclude" and "4.4.1" in e["nota"] and "Sotto la soglia della 4.4.1 per" not in e["nota"]
    assert e["effetto_legge"] == "esclude" and "art. 73" in e["norma_legge"] and "agrivoltaico" in e["nota"].lower()
    # «Murgia Alta»: fino a 200 kW (con il piano aziendale), il versante accanto no
    metà = box(16.5194, 40.8486, 16.5212, 40.8508)
    d = _dati_esclude(tmp_path, [(DENTRO, "Siti di rilevanza naturalistica: Murgia Alta", "UCP – Siti di rilevanza naturalistica",
                                  PUG.attributi_ucp("Siti di rilevanza naturalistica")),
                                 (metà, "Versante", "UCP – Versanti", PUG.attributi_ucp("Versanti"))])
    e = _esclude(d, 150)
    assert e["letture"]["norma"]["effetto"] == "esclude" and 0.4 < e["letture"]["norma"]["quota_esclusa"] < 0.6
    assert "Siti di rilevanza naturalistica" in e["nota"].split("Sotto la soglia della 4.4.1 per")[1]


def test_doline_escludono_per_decisione_con_minimo_di_legge(tmp_path):
    """D19.1 e D17: la dolina esclude, ma per legge solo «condiziona»; il versante esclude per legge."""
    from fv_vincoli import analisi as FA
    metà = box(16.5194, 40.8486, 16.5212, 40.8508)
    d = _dati_esclude(tmp_path, [(DENTRO, "Dolina", "UCP – Doline", PUG.attributi_ucp("Doline")),
                                 (metà, "Versante", "UCP – Versanti", PUG.attributi_ucp("Versanti"))])
    e = _esclude(d, 900)
    assert e["letture"]["norma"]["quota_esclusa"] == 1.0 and "Doline: escludono per scelta di EuGEnio" in e["nota"]
    assert e["effetto_legge"] == "esclude" and 0.4 < e["quota_legge"] < 0.6 and "_geom_legge" in e
    s = next(x for x in FV.registro() if x["id"] == "pug_pptr_ucp_esclude")
    es, righe = FA.applica_scelte([e], {s["id"]: s}, {s["id"]: "condiziona"})
    assert es[0]["letture"]["norma"]["quota_esclusa"] == e["quota_legge"] and "fino all'effetto di legge" in righe[0]["avviso"]
    solo = _esclude(_dati_esclude(tmp_path, [(DENTRO, "Dolina", "UCP – Doline", PUG.attributi_ucp("Doline"))]), 900)
    assert solo["effetto_legge"] == "condiziona" and "89" in solo["norma_legge"]
