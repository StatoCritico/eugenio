"""«Calcolo FV in autoconsumo» (26/12/2026), parti senza pagina, con Node: lettori delle curve nel browser (formati veri della skill
load-curve, quarti d'ora, cambio dell'ora, fusi, buchi, xlsx e ods), file meteo, compilatore dell'Excel, documenti scritti nel browser."""
from __future__ import annotations


import datetime as dt

import json
import re
import shutil
import subprocess
import zipfile
from pathlib import Path

import pytest

QUI = Path(__file__).resolve().parents[1]
SITO = QUI / "sito"
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(not NODE, reason="serve Node")

TESTA = f"""const S = {json.dumps(str(SITO) + '/')}, fs = require("fs"), ff = require(S + "lib/fflate/fflate.js"), C = require(S + "curve_locali.js");
const file = (p) => ({{ nome: p, byte: new Uint8Array(fs.readFileSync(p)) }});
const leggi = (p, o = {{}}) => C.leggi(file(p), {{ fflate: ff, ...o }}).catch((e) => ({{ errore: e.message }}));
const fuori = (x) => process.stdout.write(JSON.stringify(x));
"""


def node(js: str, *a):
    r = subprocess.run([NODE, "-e", TESTA + "(async () => {" + js + "})()", *map(str, a)], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def leggi(p, **o):
    return node(f"fuori(await leggi(process.argv[1], {json.dumps(o)}));", p)


def slot(mese, giorno, ora):
    return ((dt.date(2025, mese, giorno) - dt.date(2025, 1, 1)).days) * 24 + ora


def ore_solari(anno):
    """Consumo inventato: 1 kWh ogni ora vera, 1,5 kWh fra le 10 e le 11 italiane."""
    t, fine = dt.datetime(anno, 1, 1), dt.datetime(anno + 1, 1, 1)
    while t < fine:
        yield t
        t += dt.timedelta(hours=1)


ORA96 = ";".join(f"{i * 15 // 60:02d}:{i * 15 % 60:02d}-{(i + 1) * 15 // 60 % 24:02d}:{(i + 1) * 15 % 60:02d}" for i in range(96))


def portale(anno=2024) -> str:
    """Come ExportData del portale: virgolette, decimale con la virgola, «;» finale, due righe nel giorno del ritorno all'ora solare."""
    marzo, ottobre = (max(d for d in (dt.date(anno, m, g) for g in range(25, 32)) if d.weekday() == 6) for m in (3, 10))
    r, d = [f"Giorno;{ORA96}"], dt.date(anno, 1, 1)
    riga = lambda v: f'"{d:%d/%m/%Y}";' + "".join(f'"{x}";' for x in v)   # noqa: E731
    while d.year == anno:
        if d == ottobre:
            r += [riga(["0,25"] * 12 + ["0"] * 84), riga(["0"] * 8 + ["0,25"] * 88)]
        elif d == marzo:
            r.append(riga(["0,25"] * 8 + ["0"] * 4 + ["0,25"] * 84))
        else:
            r.append(riga(["0,25"] * 96))
        d += dt.timedelta(days=1)
    return "\n".join(r) + "\n"


def test_portale_quarti_d_ora_e_cambio_dell_ora(tmp_path):
    (tmp_path / "ExportData_2024.csv").write_text(portale(), encoding="utf-8")
    x = leggi(tmp_path / "ExportData_2024.csv")
    assert (x["anno"], x["passoMinuti"], x["formato"], x["misurate"]) == (2024, 15, "giorno", 8760) and abs(x["kwh"] - 8760) < 1e-6   # bisestile: 29 febbraio tolto
    o = x["ore"]
    assert o[slot(3, 31, 2)] == 0 and o[slot(10, 27, 2)] == 2 and o[slot(10, 27, 1)] == o[slot(10, 27, 3)] == 1
    # i quattro quarti restano, e la loro somma è l'ora
    q = x["quarti"]
    assert [q[j][slot(5, 1, 9)] for j in range(4)] == [.25] * 4 and [q[j][slot(10, 27, 2)] for j in range(4)] == [.5] * 4
    assert all(abs(sum(q[j][h] for j in range(4)) - o[h]) < 1e-9 for h in range(8760))


def test_quarti_solo_dai_file_fini(tmp_path):
    testo = node('fuori(C.esempio(2025, 1000));')
    (tmp_path / "ore.csv").write_text(testo, encoding="utf-8")
    assert leggi(tmp_path / "ore.csv")["quarti"] is None
    r = ["data_ora;kWh"] + [f"{dt.datetime(2025, 1, 1) + dt.timedelta(minutes=30 * i):%Y-%m-%d %H:%M};{1 if i % 2 else 3}" for i in range(17520)]
    (tmp_path / "mezze.csv").write_text("\n".join(r), encoding="utf-8")
    x = leggi(tmp_path / "mezze.csv")
    assert x["ore"][5000] == 4 and [x["quarti"][j][5000] for j in range(4)] == [1.5, 1.5, .5, .5]


def test_uscite_della_skill_load_curve(tmp_path):
    """CSV orario data;ORA;kWh, CSV a 96 colonne già sommato e .xlsx con i fogli Orario e Riepilogo."""
    openpyxl = pytest.importorskip("openpyxl")
    testo = node('fuori(C.esempio(2025, 120000));')
    righe = testo.splitlines()
    assert righe[0] == "data;ORA;kWh" and righe[1].startswith("01/01/2025 00:00;1;") and len(righe) == 8761
    (tmp_path / "a.csv").write_text(testo, encoding="utf-8")
    a = leggi(tmp_path / "a.csv")
    assert a["anno"] == 2025 and a["mancanti"] == 0 and abs(a["kwh"] - 120000) < 1 and a["avvisi"] == []
    attesa = float(righe[slot(7, 1, 12) + 1].split(";")[2].replace(",", "."))
    assert a["ore"][slot(7, 1, 12)] == attesa                                  # ORA 13 = dalle 12 alle 13
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Orario"
    ws.append(["data", "ORA", "kWh"])
    for r in righe[1:]:
        d, h, k = r.split(";")
        ws.append([d, int(h), float(k.replace(",", "."))])
    wb.create_sheet("Riepilogo").append(["Anno", "Mese", "Giorni", "kWh totali"])
    wb.save(tmp_path / "a.xlsx")
    b = leggi(tmp_path / "a.xlsx")
    assert b["ore"] == a["ore"] and b["foglio"] == "Orario"
    # quartorario della skill: una riga per giorno, ottobre già sommato
    q = [f"Giorno;{ORA96}"]
    for g in range(365):
        d = dt.date(2025, 1, 1) + dt.timedelta(days=g)
        q.append(f'"{d:%d/%m/%Y}";' + ";".join('"0,5"' if d == dt.date(2025, 10, 26) and 8 <= i < 12 else '"0"' if d == dt.date(2025, 3, 30) and 8 <= i < 12 else '"0,25"' for i in range(96)))
    (tmp_path / "a_15min.csv").write_text("\n".join(q), encoding="utf-8")
    c = leggi(tmp_path / "a_15min.csv")
    assert c["ore"][slot(10, 26, 2)] == 2 and c["ore"][slot(3, 30, 2)] == 0 and c["mancanti"] == 0


@pytest.mark.skipif(not shutil.which("soffice"), reason="serve LibreOffice")
def test_ods_e_date_vere_di_excel(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Fornitura di prova"])
    ws.append(["Data e ora", "Energia (kWh)"])
    for i, t in enumerate(ore_solari(2025)):
        ws.append([t, 1 + (i % 24) / 100])
    wb.save(tmp_path / "d.xlsx")
    subprocess.run(["soffice", f"-env:UserInstallation=file://{tmp_path}/lo", "--headless", "--convert-to", "ods", "--outdir", str(tmp_path), str(tmp_path / "d.xlsx")], check=True, capture_output=True, timeout=180)
    x, o = leggi(tmp_path / "d.xlsx"), leggi(tmp_path / "d.ods")
    assert x["ore"] == o["ore"] and x["mancanti"] == 0 and abs(x["ore"][slot(5, 5, 13)] - 1.13) < 1e-9
    assert any("ora solare" in a for a in x["avvisi"])                          # 24 ore anche a marzo e ottobre: lo dice


def test_fusi_orari(tmp_path):
    """Lo stesso consumo scritto in UTC, con +01:00/+02:00 e in UTC senza dirlo."""
    from zoneinfo import ZoneInfo
    roma, t = ZoneInfo("Europe/Rome"), dt.datetime(2024, 12, 31, 23, tzinfo=dt.timezone.utc)
    z, scarto, nudo = ["data_ora;kWh"], ["data_ora;kWh"], ["data_ora;kWh"]
    while t < dt.datetime(2025, 12, 31, 23, tzinfo=dt.timezone.utc):
        for m in (0, 15, 30, 45):
            u = t + dt.timedelta(minutes=m)
            loc = u.astimezone(roma)
            v = "0,5" if loc.hour == 10 else "0,1"
            z.append(f"{u:%Y-%m-%dT%H:%M:%S}Z;{v}")
            scarto.append(f"{loc.isoformat()};{v}")
            nudo.append(f"{u:%Y-%m-%d %H:%M};{v}")
        t += dt.timedelta(hours=1)
    for nome, righe, opz in (("z", z, {}), ("scarto", scarto, {}), ("nudo", nudo, {"fuso": "utc"})):
        (tmp_path / f"{nome}.csv").write_text("\n".join(righe), encoding="utf-8")
        x = leggi(tmp_path / f"{nome}.csv", **opz)
        o = x["ore"]
        assert x["anno"] == 2025 and x["mancanti"] == 0, nome
        assert all(abs(o[slot(m, 15, 10)] - 2) < 1e-9 and abs(o[slot(m, 15, 11)] - 0.4) < 1e-9 for m in (1, 7)), nome
        assert o[slot(3, 30, 2)] == 0 and abs(o[slot(10, 26, 2)] - 0.8) < 1e-9, nome
    assert abs(leggi(tmp_path / "nudo.csv")["ore"][slot(7, 15, 8)] - 2) < 1e-9        # senza dirlo le 8 restano le 8


def test_vuoto_non_e_zero(tmp_path):
    righe = node('fuori(C.esempio(2025, 50000));').splitlines()
    # celle vuote, righe assenti, un quarto d'ora che manca
    buchi = [r if i % 50 else re.sub(r";[^;]*$", ";", r) for i, r in enumerate(righe) if i == 0 or not 1000 <= i < 1048]
    buchi[0] = righe[0]
    (tmp_path / "b.csv").write_text("\n".join(buchi), encoding="utf-8")
    x = leggi(tmp_path / "b.csv")
    assert x["ore"][1005] is None and x["ore"][49] is None and x["mancanti"] == sum(v is None for v in x["ore"]) > 48 + 100
    assert x["misurate"] + x["mancanti"] == 8760 and any("vuoto non vale zero" in a for a in x["avvisi"])
    q = portale(2025).splitlines()
    v = q[100].split(";")
    v[41] = '""'
    q[100] = ";".join(v)
    (tmp_path / "q.csv").write_text("\n".join(q), encoding="utf-8")
    y = leggi(tmp_path / "q.csv")
    assert y["mancanti"] == 1 and y["ore"][99 * 24 + 10] is None


def test_anni_utenze_potenze_e_fine_intervallo(tmp_path):
    # due utenze in kW, orari di fine intervallo, punto decimale
    r, t = ["data_ora;Scuola (kW);Palestra (kW)"], dt.datetime(2025, 1, 1, 0, 15)
    while t <= dt.datetime(2026, 1, 1):
        r.append(f"{t:%Y-%m-%d %H:%M};1.000;2.500")
        t += dt.timedelta(minutes=15)
    (tmp_path / "k.csv").write_text("\n".join(r), encoding="utf-8")
    x = leggi(tmp_path / "k.csv")
    assert x["colonna"] == "Palestra (kW)" and x["anno"] == 2025 and x["mancanti"] == 0 and x["ore"][0] == 2.5
    assert leggi(tmp_path / "k.csv", colonna="Scuola (kW)")["ore"][5000] == 1
    # dodici mesi a cavallo di due anni: si uniscono e la pagina lo dice; anno scelto a mano: solo quello
    r, t = ["data;kWh"], dt.datetime(2024, 7, 1)
    while t < dt.datetime(2025, 7, 1):
        r.append(f"{t:%d/%m/%Y %H:%M};1")
        t += dt.timedelta(hours=1)
    (tmp_path / "c.csv").write_text("\n".join(r), encoding="utf-8")
    x = leggi(tmp_path / "c.csv")
    assert x["composta"] and x["mancanti"] == 0 and any("2024, 2025" in a for a in x["avvisi"]) and [a["anno"] for a in x["anni"]] == [2024, 2025]
    assert leggi(tmp_path / "c.csv", anno=2025)["mancanti"] > 4000
    # valori ripetuti e negativi
    (tmp_path / "d.csv").write_text("\n".join([*r[:200], *r[1:3], "05/07/2024 03:00;-4", *r[200:]]), encoding="utf-8")
    x = leggi(tmp_path / "d.csv")
    assert any("ripetuti" in a for a in x["avvisi"]) and any("negativi" in a for a in x["avvisi"])


@pytest.mark.parametrize("testo,parola", [("", "vuoto"), ("a;b\n1;2", "date"), ("data;kWh\n01/01/2025;3\n02/01/2025;4", "un valore al giorno"),
                                          ("data_ora;kWh\n01/01/2025 00:00;3\n01/01/2025 03:00;4\n01/01/2025 06:00;4", "più lungo di un'ora")])
def test_curve_non_valide(tmp_path, testo, parola):
    (tmp_path / "x.csv").write_text(testo, encoding="utf-8")
    assert parola in leggi(tmp_path / "x.csv")["errore"]
    (tmp_path / "x.xls").write_bytes(b"\xd0\xcf\x11\xe0" + b"0" * 600)
    assert ".xlsx" in leggi(tmp_path / "x.xls")["errore"]


def _meteo(tmp_path, testo):
    (tmp_path / "m.csv").write_text(testo, encoding="utf-8")
    return node("fuori(await C.leggiMeteo(file(process.argv[1]), { fflate: ff }).catch((e) => ({ errore: e.message })));", tmp_path / "m.csv")


def test_file_meteo(tmp_path):
    ghi = lambda h: max(0, 500 - 80 * abs(h - 12))            # noqa: E731
    giorni = [dt.date(2025, 1, 1) + dt.timedelta(days=i) for i in range(365)]
    # CSV orario di «Download anni tipo»: ora di fine, virgola, commenti
    e = "\ufeff# Fonte\nmese;giorno;ora (fine);globale orizzontale W/m2;diffusa orizzontale W/m2;diretta normale W/m2;globale piano moduli W/m2;temperatura °C\n"
    e += "\n".join(f"{d.month};{d.day};{h + 1};{ghi(h)};{ghi(h) * .3:.1f};0;0;{d.month + .5}".replace(".", ",") for d in giorni for h in range(24))
    x = _meteo(tmp_path, e)
    assert x["riferimento"] == "solare" and x["ghi"][slot(6, 1, 12)] == 500 and x["dhi"][slot(6, 1, 12)] == 150 and x["t"][slot(6, 1, 12)] == 6.5
    # serie di PVGIS: UTC, anni diversi per mese (TMY)
    p = "Latitude: 44\n\ntime(UTC),T2m,RH,G(h),Gb(n),Gd(h)\n" + "\n".join(f"{2010 + d.month}{d:%m%d}:{h:02d}00,{d.month},80,{ghi(h)}.0,0.0,{ghi(h) / 4}" for d in giorni for h in range(24)) + "\n\nT2m: 2-m air temperature\n"
    x = _meteo(tmp_path, p)
    assert x["riferimento"] == "utc" and x["ghi"][slot(8, 9, 11)] == 420 and x["dhi"][slot(8, 9, 11)] == 105 and x["t"][slot(8, 9, 11)] == 8
    assert "8.760" in _meteo(tmp_path, "GHI;DHI;T\n1;1;1\n")["errore"]
    assert "W/m²" in _meteo(tmp_path, "GHI;DHI;T\n" + "0,4;0,1;12\n" * 8760)["errore"]


# ---------------------------------------------------------------------------------------------- compilatore dell'Excel
def test_compilatore_in_una_passata():
    xml = ('<worksheet><sheetData><row r="7"><c r="D7" s="45"><v>350</v></c><c r="D8" s="46" t="inlineStr"><is><t>Rimini</t></is></c><c r="D9" s="4"/>'
           '<c r="E9" s="4"><f>D7*2</f><v>700</v></c><c r="D70" s="1"/></row></sheetData></worksheet>')
    r = node("""const X = require(S + "xlsx_compila.js"), v = new Map([["D7", 12.5], ["D8", "Forlì & <Cesena>"], ["D9", null]]), o = { ok: X.scrivi(process.argv[1], v) };
      for (const k of ["D99", "E9"]) try { X.scrivi(process.argv[1], new Map([[k, 1]])); o[k] = "ok"; } catch (e) { o[k] = e.message; } fuori(o);""", xml)
    assert '<c r="D7" s="45"><v>12.5</v></c>' in r["ok"] and 'Forlì &amp; &lt;Cesena&gt;' in r["ok"] and '<c r="D9" s="4"/>' in r["ok"]
    assert '<c r="E9" s="4"><f>D7*2</f><v>700</v></c>' in r["ok"] and "mancano 1 celle (D99" in r["D99"] and "formula" in r["E9"]


def test_ogni_ingresso_ha_le_sue_celle():
    """Celle = tutte quelle di campi.json, una volta sola; le serie e le tabelle dove devono stare."""
    r = node("""const X = require(S + "xlsx_compila.js"), K = JSON.parse(fs.readFileSync(S + "dati/fv/campi.json"));
      const m = X.celle(K, { valori: { potenza_kwp: 99, consumi_f1: [[1, 2, 3, null, 5, 6, 7, 8, 9, 10, 11, 12]] }, serie: { curva_consumi: Array.from({ length: 8760 }, (_, i) => (i % 2 ? i : null)) } },
        { anno: { produzione: 1234.5 }, economia: null }, { fonte_meteo: "prova" });
      const c = Object.fromEntries(K.campi.map((x) => [x.id, x.cella])), q = Object.fromEntries((K.controllo || []).map((x) => [x.id, x.cella]));
      const g = c.consumi_f1.split(":")[0]; fuori({ n: m.size, attese: K.campi.reduce((s, x) => s + x.righe * x.colonne, 0) + (K.controllo || []).length, kwp: m.get(c.potenza_kwp), f1: [m.get(g), m.get("G" + g.slice(1))],
        ore: [m.get("D1001"), m.get("D1002"), m.get("D9760"), m.get("E1001")], prod: m.get(q.produzione), van: m.get(q.van), fonte: m.get(q.fonte_meteo) });""")
    assert r["n"] == r["attese"] and r["kwp"] == 99 and r["f1"] == [1, None] and r["ore"] == [None, 1, 8759, None]
    assert r["prod"] == 1234.5 and r["van"] is None and r["fonte"] == "prova"


# ---------------------------------------------------------------------------------------------- documenti scritti nel browser
def test_documenti_locali(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    node("""const D = require(S + "documenti_locali.js"); const doc = { titolo: "Prova", sottotitolo: "Rimini", fonti: [{ testo: "Fonte uno", url: "https://esempio.it" }], sezioni: [
        { titolo: "Mesi", blocchi: [{ tipo: "tabella", intestazioni: ["Mese", "kWh"], righe: Array.from({ length: 80 }, (_, i) => ["mese " + i, i * 1234.5]) }] },
        { titolo: "Avvisi", blocchi: [{ tipo: "elenco", voci: ["Città & <prezzo> 10 €"] }] }] };
      for (const k of ["xlsx", "ods", "pdf"]) fs.writeFileSync(process.argv[1] + "/p." + k, D[k](ff, doc)); fuori(1);""", tmp_path)
    wb = openpyxl.load_workbook(tmp_path / "p.xlsx")
    assert wb.sheetnames == ["Mesi", "Info"] and all("Fonte: EuGEnio" in ws["A1"].value and "CC BY 4.0" in ws.oddFooter.left.text for ws in wb)
    assert wb["Mesi"]["B7"].value == 1234.5 and "Città & <prezzo> 10 €" in [c.value for c in wb["Info"]["A"]]
    z = zipfile.ZipFile(tmp_path / "p.ods")
    assert z.infolist()[0].filename == "mimetype" and z.infolist()[0].compress_type == 0 and b'office:value="1234.5"' in z.read("content.xml")
    b = (tmp_path / "p.pdf").read_bytes()
    assert b.startswith(b"%PDF-1.4") and b.rstrip().endswith(b"%%EOF") and re.search(rb"/Count [23]/", b)
    if shutil.which("pdftotext"):
        t = subprocess.run(["pdftotext", "-layout", str(tmp_path / "p.pdf"), "-"], capture_output=True, text=True).stdout
        assert re.search(r"mese 79\s+97\.52[56]", t) and "Città & <prezzo> 10 €" in t and "Fonte uno" in t


def test_pagina_e_riservatezza():
    s = (SITO / "fv-autoconsumo.html").read_text(encoding="utf-8")
    assert "<h1>Calcolo FV in autoconsumo</h1>" in s and "sperimentale non ancora verificato" in s and s.count('role="tab"') == 4 and s.count('role="tabpanel"') == 4
    for n in re.findall(r'aria-controls="(pannello-\w+)"', s):
        assert f'id="{n}"' in s
    assert s.count("<div") == s.count("</div>") and s.count("<section") == s.count("</section>")
    # chi maneggia curve e consumi non fa richieste di rete; la pagina chiede solo mappe, catalogo, modello e meteo
    for n in ("curve_locali.js", "documenti_locali.js", "fv_grafici.js", "xlsx_compila.js", "schede.js"):
        assert not re.search(r"\bfetch\(|XMLHttpRequest|sendBeacon|WebSocket", (SITO / n).read_text(encoding="utf-8")), n
    js = (SITO / "fv_autoconsumo.js").read_text(encoding="utf-8")
    assert len(re.findall(r"\bfetch(?:Json)?\(", js)) == 6 and "method:" not in js and "localStorage" not in js
    fuori = re.search(r"NON_NEL_COLLEGAMENTO = new Set\(\[(.*?)\]\)", js, re.S).group(1)
    for k in ("consumo_annuo", "consumi_f1", "consumi_f3", "prelievo_misurato", "spesa_annua", "profili_orari", "curva_consumi", "curva_membri"):
        assert f'"{k}"' in fuori, k
    # nessun prezzo di mercato già scritto
    k = {c["id"]: c for c in json.loads((SITO / "dati/fv/campi.json").read_text(encoding="utf-8"))["campi"]}
    piatto = lambda v: [y for x in v for y in piatto(x)] if isinstance(v, list) else [v]      # noqa: E731
    for i in ("prezzo_f1", "prezzo_f2", "prezzo_f3", "prezzo_zonale", "prezzi_zonali_mf", "pun", "pun_mf", "prezzo_mercato_f1", "consumo_annuo"):
        assert all(x is None for x in piatto(k[i]["predefinito"])), i


def test_punto_e_virgola_decimali_nello_stesso_file(tmp_path):
    """(31/12/2026) Mesi vecchi con il punto e mesi nuovi con la virgola: gli uni o gli altri diventavano mille volte più grandi, senza avviso."""
    def file(scrivi):
        r, d = [f"Giorno;{ORA96}"], dt.date(2025, 1, 1)
        while d.year == 2025:
            r.append(f"{d:%d/%m/%Y};" + ";".join(scrivi(d, 10 + (d.day * 97 + i * 13) % 9000 / 1000) for i in range(96)))
            d += dt.timedelta(days=1)
        return "\n".join(r)
    giusto = lambda d, x: f"{x:.3f}".rstrip("0").rstrip(".").replace(".", ",")
    misto = lambda d, x: giusto(d, x) if d.month >= 9 else giusto(d, x).replace(",", ".")
    fissi = lambda d, x: f"{x:.3f}" if d.month < 9 else f"{x:.3f}".replace(".", ",")              # sempre tre decimali: nessuna cella è certa da sola
    out = []
    for k, f in enumerate((giusto, misto, fissi)):
        (tmp_path / f"{k}.csv").write_text(file(f), encoding="utf-8")
        out.append(leggi(tmp_path / f"{k}.csv"))
    assert 300_000 < out[0]["kwh"] < 700_000 and not any("mescola" in a for a in out[0]["avvisi"])
    for x in out[1:]:
        assert abs(x["kwh"] - out[0]["kwh"]) < 1e-3 and any("mescola" in a for a in x["avvisi"])


def test_migliaia_col_punto_non_sono_un_file_mescolato():
    casi = [["1.234", "999,5"] * 30, ["1.234,5", "12,5", "1.200"], ["1.234", "0,5"], ["1.234.567", "12,5", "17.91"], ["17.91", "16.1"], ["17,91", "0,5"], ["Lodi", "", "12"]]
    assert node(f"const N = require(S + 'numeri.js'); fuori({json.dumps(casi)}.map((c) => N.mescolati(c)));") == [False] * len(casi)
    assert node("const N = require(S + 'numeri.js'); fuori([N.mescolati(['17.91', '17,4']), N.daMescolato('17.415'), N.daMescolato('\"17,415\"'), N.daMescolato('x')]);") == [True, 17.415, 17.415, None]
