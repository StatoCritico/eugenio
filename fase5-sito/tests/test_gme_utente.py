"""Lettura dei prezzi del mercato portati dall'utente (gme_utente.js, 30/12/2026), con Node e senza rete.

I campioni sono TUTTI SINTETICI: numeri inventati scritti qui, nella struttura descritta dai documenti pubblici del gestore
(cartella annuale con Data, Ora, PUN e zone; XML del giorno; XML a quarti d'ora con Periodo e Granularity). Nessun file vero è stato
letto e nessuno può entrare nel repository.
"""
from __future__ import annotations

import base64
import datetime as dt
import io
import json
import re
import shutil
import subprocess
import zipfile
from pathlib import Path

import pytest

SITO = Path(__file__).resolve().parents[1] / "sito"
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(not NODE, reason="Node non disponibile")
q = pytest.approx
PROLOGO = r"""
const S = process.argv[1], G = require(S + "/gme_utente.js"), ff = require(S + "/lib/fflate/fflate.js");
const ing = JSON.parse(require("fs").readFileSync(0, "utf8"));
const f = (x) => (x.b64 !== undefined ? { name: x.nome, byte: new Uint8Array(Buffer.from(x.b64, "base64")) } : x.t);
(async () => { try { let r = await G.leggi(ing.x.length === 1 ? f(ing.x[0]) : ing.x.map(f), { fflate: ff, ...ing.o }); if (ing.scegli) r = G.scegli(r, ing.scegli); delete r._perZona; console.log(JSON.stringify(r)); }
  catch (e) { console.log(JSON.stringify({ errore: e.message })); } })();
"""


def leggi(*x, scegli=None, **o):
    ing = {"x": [{"t": y} if isinstance(y, str) else {"nome": "prova", "b64": base64.b64encode(y).decode()} for y in x], "o": o, "scegli": scegli}
    r = subprocess.run([NODE, "-e", PROLOGO, str(SITO)], input=json.dumps(ing), capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-2000:]
    return json.loads(r.stdout)


def domenica(anno, mese):
    d = dt.date(anno, mese, 31)
    return d - dt.timedelta((d.weekday() + 1) % 7)


def giorni(anno):
    d = dt.date(anno, 1, 1)
    while d.year == anno:
        yield d, (23 if d == domenica(anno, 3) else 25 if d == domenica(anno, 10) else 24)
        d += dt.timedelta(1)


def slot(d, h):
    return (d.timetuple().tm_yday - 1) * 24 + h


def civile(d, n, ora):
    """ora d'inizio civile dell'ora di mercato `ora` (1…n)"""
    return (ora - 1 if ora <= 2 else ora) if n == 23 else (ora - 1 if ora <= 3 else ora - 2) if n == 25 else ora - 1


def prezzo(d, h):                                    # inventato: dipende da giorno e ora civile, così si vede ogni spostamento
    return 40 + d.timetuple().tm_yday / 10 + h


def _cella(v, r, c, testi):
    rif = f"{chr(65 + c)}{r}"
    if isinstance(v, str):
        testi.append(v)
        return f'<c r="{rif}" t="s"><v>{len(testi) - 1}</v></c>'
    return f'<c r="{rif}"><v>{v}</v></c>'


def xlsx(fogli):
    testi, z, b = [], None, io.BytesIO()
    corpi = {n: "".join(f'<row r="{i}">' + "".join(_cella(v, i, c, testi) for c, v in enumerate(r)) + "</row>" for i, r in enumerate(righe, 1)) for n, righe in fogli.items()}
    esc = lambda s: s.replace("&", "&amp;").replace("<", "&lt;")   # noqa: E731
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("xl/workbook.xml", '<workbook xmlns:r="r"><sheets>' + "".join(f'<sheet name="{n}" sheetId="{i}" r:id="rId{i}"/>' for i, n in enumerate(fogli, 1)) + "</sheets></workbook>")
        z.writestr("xl/_rels/workbook.xml.rels", "<Relationships>" + "".join(f'<Relationship Id="rId{i}" Target="worksheets/sheet{i}.xml"/>' for i in range(1, len(fogli) + 1)) + "</Relationships>")
        z.writestr("xl/sharedStrings.xml", "<sst>" + "".join(f"<si><t>{esc(t)}</t></si>" for t in testi) + "</sst>")
        for i, c in enumerate(corpi.values(), 1):
            z.writestr(f"xl/worksheets/sheet{i}.xml", f"<worksheet><sheetData>{c}</sheetData></worksheet>")
    return b.getvalue()


def annuale(anno):
    testa = ["Data/Date\n(YYYYMMDD)", "Ora\n/Hour", "PUN", "CNOR", "NORD", "AUST"]
    righe = [[int(f"{d:%Y%m%d}"), o, 1.5, prezzo(d, civile(d, n, o)) + 100, prezzo(d, civile(d, n, o)), 7.0] for d, n in giorni(anno) for o in range(1, n + 1)]
    volumi = [testa] + [[r[0], r[1], 9999, 9999, 9999, 9999] for r in righe[:48]]
    return xlsx({"READ ME": [["Data di pubblicazione"]], "Acquisti-Purchases": volumi, "Prezzi-Prices": [testa] + righe})


def xml_giorno(d, n, quarti=False, pun=True):
    s = '<?xml version="1.0" standalone="yes"?>\n<NewDataSet>\n<xs:schema id="NewDataSet" xmlns:xs="http://www.w3.org/2001/XMLSchema"><xs:element name="Data" type="xs:string" minOccurs="0" /></xs:schema>\n'
    for o in range(1, n + 1):
        for k in range(4 if quarti else 1):
            v = prezzo(d, civile(d, n, o)) + ((k - 1.5) if quarti else 0)
            s += f"  <Prezzi>\n    <Data>{d:%Y%m%d}</Data>\n    <Mercato>MGP</Mercato>\n    <Ora>{o}</Ora>\n" + (f"    <PUN>{v + 1:.6f}</PUN>\n".replace(".", ",") if pun else "")
            s += f"    <NORD>{v:.6f}</NORD>\n".replace(".", ",") + (f"    <Periodo>{(o - 1) * 4 + k + 1}</Periodo>\n    <Granularity>PT15</Granularity>\n" if quarti else "") + "  </Prezzi>\n"
    return s + "</NewDataSet>"


# ---------------------------------------------------------------------------------------------- elettricità
@pytest.mark.parametrize("anno", [2024, 2025])       # bisestile e no
def test_cartella_annuale(anno):
    f = annuale(anno)
    r = leggi(f)
    assert r["tipo"] == "elettricita" and r["anno"] == anno and r["passoMinuti"] == 60 and r["formato"] == "Excel"
    assert r["zona"] is None and r["serie"] is None and r["zone"][:3] == ["PUN", "NORD", "CNOR"] and "AUST" in r["zone"]     # si sceglie
    r = leggi(f, zona="NORD")
    s = r["serie"]
    ore = 8784 if anno == 2024 else 8760
    assert len(s) == 8784 and r["mancanti"] == 0 and r["copertura"] == 1 and all(x is None for x in s[ore:]) and None not in s[:ore]
    for d in (dt.date(anno, 1, 1), dt.date(anno, 3, 1), dt.date(anno, 7, 14), dt.date(anno, 12, 31)):
        assert s[slot(d, 0)] == q(prezzo(d, 0)) and s[slot(d, 23)] == q(prezzo(d, 23)), d
    if anno == 2024:
        assert s[slot(dt.date(2024, 2, 29), 12)] == q(prezzo(dt.date(2024, 2, 29), 12))
    m, o = domenica(anno, 3), domenica(anno, 10)
    assert s[slot(m, 1)] == q(prezzo(m, 1)) and s[slot(m, 3)] == q(prezzo(m, 3)) and s[slot(m, 23)] == q(prezzo(m, 23))
    assert s[slot(m, 2)] == q((prezzo(m, 1) + prezzo(m, 3)) / 2)                       # l'ora che non c'è
    assert s[slot(o, 2)] == q(prezzo(o, 2)) and s[slot(o, 3)] == q(prezzo(o, 3)) and s[slot(o, 23)] == q(prezzo(o, 23))
    c = leggi(f, scegli="Centro-Nord")
    assert c["zona"] == "CNOR" and c["serie"][0] == q(s[0] + 100)
    assert "zona non trovata" in leggi(f, zona="LUNA")["errore"]


def test_ora_doppia_di_ottobre_mediata():
    o = domenica(2025, 10)
    righe = "\n".join(f"{o:%d/%m/%Y};{k};{100 if k == 3 else 300 if k == 4 else k}" for k in range(1, 26))
    s = leggi("Data;Ora;Prezzo\n" + righe)["serie"]
    assert s[slot(o, 2)] == 200 and s[slot(o, 1)] == 2 and s[slot(o, 3)] == 5 and s[slot(o, 23)] == 25


def test_xml_ora_e_quarti_d_ora_e_zip():
    g = [dt.date(2025, 7, 1), domenica(2025, 3), domenica(2025, 10)]
    n = [24, 23, 25]
    for quarti in (False, True):
        r = leggi(*[xml_giorno(d, k, quarti) for d, k in zip(g, n)], zona="NORD")
        assert r["passoMinuti"] == (15 if quarti else 60) and r["formato"] == "XML" and r["mancanti"] == 8760 - 72
        for d in g:
            for h in (0, 1, 3, 12, 23):
                assert r["serie"][slot(d, h)] == q(prezzo(d, h)), (quarti, d, h)       # la media dei quattro quarti è il prezzo dell'ora
        assert any("Mancano 8.688 ore" in a for a in r["avvisi"]) and any("vale la media" in a for a in r["avvisi"]) == quarti
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for d, k in zip(g, n):
            z.writestr(f"{d:%Y%m%d}MGPPrezzi.xml", xml_giorno(d, k))
    assert leggi(b.getvalue(), zona="NORD")["serie"][slot(g[0], 12)] == q(prezzo(g[0], 12))


def test_csv_generici():
    r = leggi("data;ora;prezzo\n" + "\n".join(f"2025-01-01;{h};{1000 + h},5" for h in range(1, 25)))
    assert r["zona"] == "prezzo" and r["serie"][:2] == [1001.5, 1002.5] and r["serie"][23] == 1024.5
    # migliaia con il punto e decimali con la virgola; prezzi negativi; ore da 0
    r = leggi("Data;Ora;Prezzo €/MWh\n01/02/2025;0;1.234,56\n01/02/2025;1;-12,5\n01/02/2025;2;0,00")
    k = slot(dt.date(2025, 2, 1), 0)
    assert r["serie"][k:k + 3] == [1234.56, -12.5, 0]
    # hh:mm a quarti, separatore virgola e punto decimale
    r = leggi("date,time,price\n" + "\n".join(f"2025-01-01,{h:02d}:{m:02d},{h + m / 60}" for h in range(3) for m in (0, 15, 30, 45)))
    assert r["passoMinuti"] == 15 and r["serie"][:4] == [q(0.375), q(1.375), q(2.375), None]
    # data e ora insieme, senza titoli
    r = leggi("Data;Zona;Prezzo\n2025-01-01 00:00;NORD;10\n2025-01-01 00:00;SUD;20\n2025-01-01 01:00;NORD;11\n2025-01-01 01:00;SUD;21")
    assert r["zone"] == ["NORD", "SUD"] and r["serie"] is None
    r = leggi("20250101;1;55,5\n20250101;2;56")
    assert r["serie"][:2] == [55.5, 56]
    # €/kWh nel titolo
    assert leggi("Data;Ora;Prezzo €/kWh\n20250101;1;0,1")["serie"][0] == q(100)


def test_piu_anni_e_buchi():
    t = "Data;Ora;Prezzo\n" + "\n".join(f"{d:%Y%m%d};{o};50" for d in (dt.date(2024, 12, 31), dt.date(2025, 1, 1), dt.date(2025, 1, 2)) for o in range(1, 25))
    r = leggi(t)
    assert r["anno"] == 2025 and [a["anno"] for a in r["anni"]] == [2024, 2025] and any("più anni" in a for a in r["avvisi"])
    assert leggi(t, anno=2024)["serie"][8783] == 50 and "non ha prezzi del 2020" in leggi(t, anno=2020)["errore"]


# ---------------------------------------------------------------------------------------------- gas
def test_gas():
    righe = "\n".join(f"{d:%d/%m/%Y};{30 + d.month},25;{20};{99};12.000" for d, _ in giorni(2024) if d.day != 5)
    r = leggi("Giorno gas;Prezzo medio (€/MWh);Prezzo minimo;Prezzo massimo;Volumi (MWh)\n" + righe)
    assert r["tipo"] == "gas" and r["passoMinuti"] == 1440 and len(r["serie"]) == 366 and r["mancanti"] == 12
    assert r["serie"][0] == 31.25 and r["serie"][4] is None and r["serie"][59] == 32.25 and r["serie"][365] == 42.25   # 29 febbraio
    r = leggi(xlsx({"Foglio1": [["Data", "IG Index"], [45658, 47.1], [45659, 47.9]]}))                     # 1 e 2 gennaio 2025 in numeri di serie
    assert r["anno"] == 2025 and r["serie"][:2] == [47.1, 47.9]
    r = leggi("Data;Prezzo\n20250101;40\n20250101;42")
    assert r["serie"][0] == 41 and any("vale la media" in a for a in r["avvisi"])


def test_errori_chiari():
    assert "un prezzo al giorno" in leggi("Data;Prezzo\n20250101;40", tipo="elettricita")["errore"]
    assert "ora per ora" in leggi("Data;Ora;Prezzo\n20250101;1;40", tipo="gas")["errore"]
    assert "quantità, non prezzi" in leggi("<NewDataSet><Quantita><Data>20250101</Data><Ora>1</Ora><NORD>5</NORD></Quantita></NewDataSet>")["errore"]
    assert ".xls" in leggi(b"\xd0\xcf\x11\xe0aaaa")["errore"] and "vuoto" in leggi(b"")["errore"]
    assert "tabella" in leggi("ciao\nmondo")["errore"]
    assert any("€/kWh" in a for a in leggi("Data;Ora;Prezzo\n20250101;1;0,12\n20250101;2;0,13")["avvisi"])


def test_niente_rete_e_niente_prezzi_nel_modulo():
    js = (SITO / "gme_utente.js").read_text(encoding="utf-8")
    codice = re.sub(r"//[^\n]*", "", js)
    assert not re.search(r"fetch\(|XMLHttpRequest|sendBeacon|WebSocket|localStorage|sessionStorage|importScripts", codice)
