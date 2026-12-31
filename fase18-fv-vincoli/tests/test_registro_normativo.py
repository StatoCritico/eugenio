"""Registro normativo FER (decisione di Paolo del 18/12/2026, opzione A): `fv_vincoli/norme.toml` e `norme.py`.

Controlla la forma dei dati (campi, stati ammessi, date leggibili, «da confermare» dove non c'è la verifica ufficiale),
che tutte le regioni dell'Allegato 1 abbiano un atto o una voce «senza atto», che i collegamenti alle regole e
all'Allegato 1 esistano, che l'Allegato 1 legga gli estremi dal registro senza cambiare i testi verificati e che le
scadenze escano ordinate. Nessuna rete.
"""
from __future__ import annotations

import tomllib
from pathlib import Path

from fv_vincoli import allegati as AL, norme as N

QUI = Path(__file__).resolve().parents[1] / "fv_vincoli"
CAMPI = ("id", "ambito", "ente", "tipo", "numero", "data", "pubblicazione", "entrata_in_vigore", "oggetto", "url",
         "verificato", "stato", "scadenza", "regole", "allegato")
NAZIONALI = ("dlgs_190_2024", "dm_21_06_2024", "dl_175_2025", "l_4_2026", "dlgs_178_2025", "dm_mase_291_2026")


def _toml(nome):
    return tomllib.loads((QUI / nome).read_text(encoding="utf-8"))


def test_forma_degli_atti():
    atti = N.atti()
    ids = [a["id"] for a in atti]
    assert len(ids) == len(set(ids)), "id ripetuti"
    for a in atti:
        for c in CAMPI:
            assert c in a, f"{a['id']}: manca {c}"
        assert a["stato"] in N.STATI, a["id"]
        assert a["verificato"] == "da confermare" or N.data_iso(a["verificato"]), a["id"]
        for k in ("data", "entrata_in_vigore"):
            assert a[k] == "" or N.data_iso(a[k]), f"{a['id']}: {k} illeggibile"
        sc = a["scadenza"]
        assert sc.get("data", "") == "" or sc["data_iso"], a["id"]
        if sc.get("data"):
            assert sc.get("fonte"), f"{a['id']}: scadenza senza fonte"
        if a["url"]:
            assert a["url"].startswith("https://"), a["id"]
        if a.get("url_copia"):                                   # copia non ufficiale → mai «verificato» con una data
            assert not a["url"] or a["verificato"] == "da confermare" or "cortecostituzionale" in a["url"], a["id"]


def test_atti_nazionali_richiesti():
    ids = {a["id"] for a in N.atti()}
    assert set(NAZIONALI) <= ids
    d190 = N.atto("dlgs_190_2024")
    assert "11-bis" in d190["articoli"] and "12" in d190["articoli"]
    assert d190["pubblicazione"].startswith("G.U. Serie generale n. 291 del 12/12/2024")
    assert N.atto("l_4_2026")["modifica"] == "dl_175_2025"
    assert N.atto("dm_mase_291_2026")["data"] == "08/09/2026"


def test_casi_della_decisione():
    p = N.atto("pug_lr26_2026")
    assert p["estremi"] == "L.R. Puglia 24/11/2026 n. 26 (BURP n. 94 del 26/11/2026)"
    assert p["scadenza"]["data"] == "25/01/2027"                 # 60 giorni dal 26/11/2026 (art. 127 Cost.)
    m = N.atto("mar_pdl73_2026")
    assert m["stato"] == "in attesa del BUR" and m["abroga"] == "mar_lr4_2024"
    u = N.atto("umb_lr7_2025")
    assert u["stato"] == "impugnata" and "17/11/2026" in u["scadenza"]["cosa"]
    assert N.atto("tos_lr11_2011")["stato"] == "abrogata"


def test_tutte_le_regioni_coperte():
    allegati = _toml("allegati.toml")
    regioni = {r["nome"] for r in allegati["regione"]}
    assert len(regioni) == 20
    for r in regioni:
        x = N.per_regione(r)
        assert x["atti"] or x["senza_atto"], f"{r}: nessun atto né voce «senza atto»"
        assert len(x["nazionali"]) >= len(NAZIONALI)
    for a in N.atti():                                          # la voce dell'Allegato 1 esiste
        assert a["allegato"] == "nazionale" or a["allegato"] in regioni, a["id"]
        assert a["ambito"] == "nazionale" or a["ambito"] in regioni, a["id"]


def test_collegamenti_alle_regole_esistono():
    regole = [r["id"] for r in _toml("regole_idonee.toml")["regola"]]
    ids = {a["id"] for a in N.atti()}
    for a in N.atti():
        for m in a["regole"]:
            if not m.endswith("*"):                             # i prefissi possono valere anche per regole future
                assert m in regole, f"{a['id']}: regola {m} inesistente"
        for k in ("modifica", "abroga"):
            if a.get(k):
                assert a[k] in ids, f"{a['id']}: {k} → {a[k]}"
    assert {x["id"] for x in N.per_regola("tos_3g_strade")} == {"tos_lr35_2026"}
    assert "pug_lr26_2026" in {x["id"] for x in N.per_regola("pug_lr26_agricolo")}
    # ogni regola regionale vigente ha almeno un atto del registro
    for r in _toml("regole_idonee.toml")["regola"]:
        if r.get("ambito") != "nazionale" and r.get("stato") == "vigente" and not r["id"].startswith("nessuna_legge_"):
            assert N.per_regola(r["id"]), f"regola {r['id']} senza atto nel registro"


def test_regioni_con_nomi_varianti():
    assert N.per_regione("Friuli Venezia Giulia")["atti"][0]["id"] == "fvg_lr2_2025"
    assert N.per_regione("Lazio")["senza_atto"]["verificato"]
    assert N.per_regione("")["atti"] == [] and N.per_regione("")["nazionali"]


def test_ordine_degli_atti_della_regione():
    ids = [a["id"] for a in N.per_regione("Marche")["atti"]]
    assert ids == ["mar_lr4_2024", "mar_pdl73_2026"]             # in vigore prima, poi in attesa del BUR
    ids = [a["id"] for a in N.per_regione("Toscana")["atti"]]
    assert ids[-1] == "tos_lr11_2011"                             # abrogata in fondo


def test_scadenze_ordinate():
    s = N.scadenze()
    date = [x["data_iso"] for x in s if x["data_iso"]]
    assert date == sorted(date)
    assert all(x["data_iso"] for x in s[:len(date)])            # prima quelle con la data
    assert {"25/01/2027", "07/02/2027", "08/02/2027", "10/03/2027", "09/04/2027"} <= {x["data"] for x in s}
    assert all(x["data_iso"] >= "2026-12-18" for x in N.scadenze(dal="2026-12-18") if x["data_iso"])


def test_allegato1_legge_gli_estremi_senza_cambiare_i_testi():
    for reg in ("Puglia", "Toscana", "Marche", "Lazio", "Umbria", "Emilia-Romagna", "regione inesistente", ""):
        esito = {"regione": reg, "esiti": []}
        con = AL.legislazione(esito)
        senza = AL.legislazione(esito, con_norme=False)
        n = con.pop("norme")
        assert con == senza, reg                                 # testi verificati identici: solo una chiave in più
        assert n["nazionali"] and all(x["estremi"] and x["stato"] for x in n["nazionali"])
    n = AL.legislazione({"regione": "Puglia", "esiti": []})["norme"]
    assert n["atti"][0]["estremi"].startswith("L.R. Puglia 24/11/2026 n. 26")
    assert n["atti"][0]["url"].startswith("https://burp.regione.puglia.it/")
    tutti = AL.allegati({"regione": "Puglia", "esiti": []}, [])
    assert "norme" in tutti["legislazione"]


def test_solo_estremi_nessun_dato_riservato():
    testo = (QUI / "norme.toml").read_text(encoding="utf-8")
    for parola in ("PUN", "PSV", "TTF", "IGI", "EEX", "GME"):
        assert f" {parola} " not in testo and f"«{parola}" not in testo


def test_veneto_dgr_1540_solo_informativa():
    """La D.G.R. Veneto 1540/2026 informa (SUER, oneri, garanzie) e non cambia né idoneità né soglie dei regimi."""
    import tomllib
    from pathlib import Path
    base = Path(__file__).resolve().parents[1] / "fv_vincoli"
    regole = tomllib.loads((base / "regole_idonee.toml").read_text(encoding="utf-8"))["regola"]
    r = next(x for x in regole if x["id"] == "ven_dgr1540")
    assert r["tipo"] == "informa" and r["ambito"] == "Veneto" and r["condizione"] == {}
    atti = tomllib.loads((base / "norme.toml").read_text(encoding="utf-8"))["atto"]
    a = next(x for x in atti if x["id"] == "ven_dgr1540_2026")
    assert a["regole"] == ["ven_dgr1540"] and a["url"] == r["fonte"] and a["stato"] == "in vigore"
