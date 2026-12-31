"""Foglio progetto_UTA.xlsx: gli ingressi vengono dal CSV e stanno solo in «Dati», la citazione è dappertutto, nessuna cella in
errore, e i risultati ricalcolati da LibreOffice sono quelli di aria/progetto.py, aria/batterie.py e aria/psicro.py (tipi 12–15).

Tolleranza sui numeri mostrati: 0,1 % oppure 0,01 nell'unità mostrata. Con FOGLIO_PROGETTO_SCARTI=file.json scrive gli scarti trovati.
"""
from __future__ import annotations

import json
import math
import os
import random
import re
import shutil
import subprocess
import sys
import zipfile
from html import unescape
from pathlib import Path

import pytest

QUI = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(QUI), str(QUI / "foglio_progetto")]
openpyxl = pytest.importorskip("openpyxl")
import genera_foglio as GF  # noqa: E402
import ricalcola as RC  # noqa: E402
from aria import batterie as B, progetto as G, psicro as P  # noqa: E402

FILE = GF.PUBBLICO
CAMPI = GF.CAMPI
SITO = QUI.parent / "fase5-sito" / "sito"
lo = pytest.mark.skipif(not shutil.which("soffice"), reason="LibreOffice non installato")
TIPI = P.TIPI[11:15]

# ------------------------------------------------------------------ casi della macchina
PRIM, ADIA, COND, DOPPIA = {"modo": "primaria"}, {"umidificazione": "adiabatica"}, {"post_recupero": "condensazione"}, {"post_recupero": "doppia"}
SCELTI = [
    {}, {"oa_percento": 30}, {"oa_percento": 30, "sequenza": "B"}, {"oa_percento": 5, "sequenza": "B"}, {"oa_percento": 0, "sequenza": "B"}, {"oa_percento": 0},
    {"est_t": 33, "est_ur": 20}, {"est_t": 33, "est_ur": 20, "oa_percento": 40, "sequenza": "B"}, {"quota": 1800, "est_t": 14, "est_ur": 50, "inv_t": -18},
    {"quota": 0, **PRIM}, {"quota": 1800, **PRIM, "prim_immissione": "fredda", "terminale": "radiante", "prim_latente": 50}, {**PRIM, **DOPPIA}, {**PRIM, **COND, "cond_quota": 20},
    {**DOPPIA, "doppia_eps": 80, "bf": 0.25, "est_ur": 80}, {**DOPPIA, "bf": 0, "est_ura": 40, "oa_percento": 50}, {**COND, "oa_percento": 60, "sequenza": "B", **ADIA},
    {**ADIA, "quota": 1800, "glicole": "etilenico"}, {"umidificazione": "nessuna", "glicole": "propilenico", "glicole_percento": 8, "sup_frontale": 0.3},
    {**ADIA, "umid_ur": 100, "rec_eps_l": 60, "sup_frontale": 0.2, "oa_percento": 70}, {"v_imposta": 1500, "oa_modo": "calcolo", "persone": 80}, {"v_imposta": 9000, "oa_modo": "calcolo"},
    {"oa_modo": "calcolo", "persone": 100, "co2_max": 400}, {"oa_modo": "calcolo", "co2_max": 700, "oa_persona": 10},
    # non realizzabili
    {"est_ql": 60}, {"v_imposta": 300}, {"est_qs": 0, "inv_qs": 0}, {**PRIM, "oa_persona": 0, "oa_ricambi": 0, "co2_max": 0}, {"inv_qs": 400, "v_imposta": 8000}, {"est_ql": 9, "bf": 0.5},
    # altri incroci
    {"est_qs": 30, "est_dt": 14, "est_ura": 60, "est_ta": 27}, {"fredda_in": 14, "fredda_out": 19, "calda_in": 30, "calda_out": 25}, {"fredda_in": 12, "fredda_out": 9, "calda_in": 40, "calda_out": 45},
    {"inv_t": 18, "inv_ur": 90, "inv_ql": 5, "oa_percento": 30}, {"inv_t": -25, "rec_eps_s": 90, "rec_eps_l": 70, **PRIM, "prim_t_inv": 30}, {"rec_eps_s": 0, "est_ur": 75, "glicole": "etilenico", "glicole_percento": 50, "fredda_in": -8, "fredda_out": -3},
    {"est_ta": 24, "est_t": 38, "est_ur": 45, "rec_eps_l": 70, "oa_percento": 80}, {"inv_ql": 40, "oa_percento": 20},
]


def _a_caso(n, seme):
    r, out = random.Random(seme), []
    for _ in range(n):
        c = {"quota": r.choice([0, 262, 1800]), "est_t": r.uniform(12, 40), "est_ur": r.uniform(15, 90), "inv_t": r.uniform(-20, 19), "inv_ur": r.uniform(30, 100),
             "est_qs": r.uniform(0, 30), "est_ql": r.uniform(0, 8), "inv_qs": r.uniform(0, 30), "inv_ql": r.uniform(0, 4), "persone": r.randint(0, 100), "modo": r.choice(["tutt_aria", "primaria"]),
             "terminale": r.choice(["fancoil", "radiante"]), "prim_immissione": r.choice(["neutra", "fredda"]), "prim_latente": r.uniform(0, 100), "oa_modo": r.choice(["percento", "calcolo"]),
             "oa_percento": r.choice([0, 10, 30, 60, 100]), "est_dt": r.uniform(5, 15), "inv_dt": r.uniform(5, 25), "v_imposta": r.choice([None, None, r.uniform(300, 9000)]), "sequenza": r.choice("AB"),
             "rec_eps_s": r.choice([0, 50, 73, 90]), "rec_eps_l": r.choice([0, 0, 60]), "bf": r.choice([0, 0.1, 0.25, 0.4]), "umidificazione": r.choice(["vapore", "adiabatica", "nessuna"]),
             "post_recupero": r.choice(["nessuno", "doppia", "condensazione"]), "co2_max": r.choice([0, 400, 1000]), "cond_quota": r.choice([20, 100]), "sup_frontale": r.choice([None, 0.4]),
             "glicole": r.choice(["nessuno", "etilenico", "propilenico"]), "glicole_percento": r.choice([5, 25, 60]), "fredda_in": r.choice([5, 7, 10]), "calda_in": r.choice([45, 60])}
        out.append({k: round(v, 3) if isinstance(v, float) else v for k, v in c.items() if v is not None})
    return out


MACCHINA = SCELTI + _a_caso(40, 20261230)

# ------------------------------------------------------------------ casi del trattamento singolo: (tipo, T, UR, portata, p1, p2, p3, quota)
_n = None
SINGOLI = [
    *[(0, *c) for c in [(32, 35, 5000, _n, _n, _n, 120), (38, 20, 3000, 0.8, _n, 4, 0), (35, 20, 1000, 1, 25, 3, 0), (28, 60, 8000, 0.5, _n, 1, 1800), (20, 40, 500, 1.2, _n, _n, 262), (60, 1, 5000, 0.9, _n, 6, 0),
                        (32, 100, 5000, _n, _n, _n, 0), (6, 30, 2000, _n, _n, _n, 0), (4, 80, 2000, 0.7, _n, 2, 800), (-2, 60, 2000, 0.8, _n, _n, 0), (10, 5, 2000, _n, _n, _n, 1800), (25, 50, 100000, 0.85, 30, 3, 0)]],
    *[(1, *c) for c in [(27, 60, 1000, 9, _n, _n, 0), (27, 60, 1000, 10.46, 2, _n, 0), (20, 65, 500, 6.5, _n, 4, 120), (30, 70, 5000, 14, 1.5, 2, 1800), (27, 60, 1000, 9, 20, _n, 0), (27, 60, 1000, 30, _n, _n, 0),
                        (27, 60, 1000, _n, _n, _n, 0), (27, 60, 1000, 1, _n, _n, 0), (27, 60, 1000, 9, -1, _n, 0), (15, 60, 800, 3, _n, 2.5, 500), (27, 60, 1000, 9, _n, -2, 0), (35, 40, 20000, 8, 3, _n, 900)]],
    *[(2, *c) for c in [(26, 60, 5000, 8, 0.15, 3.2, 0), (32, 50, 5000, 6, _n, _n, 120), (30, 20, 2000, 10, _n, _n, 0), (6, 60, 2000, 8, _n, _n, 0), (26, 60, 5000, 8, 1.05, _n, 0), (26, 60, 5000, 8, _n, -0.5, 0),
                        (26, 60, 5000, _n, _n, _n, 0), (28, 70, 9000, -5, 0.3, 2.5, 1800), (26, 60, 5000, 8, 0, 4, 0), (40, 30, 1200, 12, 0.2, 5, 600), (26, 60, 5000, 26, _n, _n, 0)]],
    *[(3, *c) for c in [(28, 60, 5000, 8, _n, 1.5, 0), (28, 60, 5000, 8, 1, _n, 1800), (28, 60, 5000, 8, 1.3, 0.4, 0), (28, 60, 5000, 20, _n, _n, 0), (28, 60, 5000, _n, _n, _n, 0), (28, 60, 5000, 8, 0.8, _n, 0),
                        (28, 60, 5000, 8, _n, -1, 0), (28, 60, 5000, 0.5, _n, _n, 0), (32, 50, 700, 6, 1.4, 3, 300), (15, 90, 12000, 4, _n, _n, 1200), (28, 60, 5000, -3, _n, _n, 0)]],
]


# ------------------------------------------------------------------ scrivere, ricalcolare, leggere
@pytest.fixture(scope="module")
def modello():
    return GF.costruisci()


def prepara(casi: list[dict], cartella: Path) -> list[Path]:
    """casi: {nome di campo: valore}, con le scelte già scritte come nei menu; un file per caso."""
    wb = openpyxl.load_workbook(FILE)
    celle = {k: d.attr_text.split("!")[1].replace("$", "") for k, d in wb.defined_names.items() if k.startswith("d_")}
    partenza = {k: wb["Dati"][c].value for k, c in celle.items()}
    out = []
    cartella.mkdir(parents=True, exist_ok=True)
    for i, c in enumerate(casi):
        for k, cella in celle.items():
            wb["Dati"][cella].value = c.get(k[2:], partenza[k])
        f = cartella / f"excel_caso_{i:03d}.xlsx"
        wb.save(f)
        out.append(f)
    return out


def etichette(c: dict) -> dict:
    return {k: GF.CAMPO[k]["scelte"][v] if k in GF.CAMPO and GF.CAMPO[k]["scelte"] else v for k, v in c.items()}


def ricalcola(casi, tmp):
    return [RC.valori(f) for f in RC.converti(prepara(casi, tmp / "ing"), tmp / "ric")]


class Foglio:
    def __init__(self, M, v):
        self.M, self.v = M, v

    def __getitem__(self, nome):
        f, c = self.M.celle[nome]
        return self.v[f].get(c)


@pytest.fixture(scope="module")
def ricalcolati(modello, tmp_path_factory):
    """Un file per caso della macchina; ognuno porta anche un trattamento singolo, così si vede che sono indipendenti."""
    casi = []
    for i, c in enumerate(MACCHINA):
        k, t, ur, v, p1, p2, p3, _ = SINGOLI[i % len(SINGOLI)]
        casi.append({**etichette(c), "s_tipo": TIPI[k], "s_t": t, "s_ur": ur, "s_v": v, "s_p1": p1, "s_p2": p2, "s_p3": p3})
    return [Foglio(modello, v) for v in ricalcola(casi, tmp_path_factory.mktemp("excel_macchina"))]


SCARTI: dict[str, dict] = {}


def confronta(gruppo, dove, foglio, atteso, scala=0.01):
    """atteso None → «—» o vuoto; numero → entro 0,1 % o 0,01."""
    if atteso is None:
        assert foglio in ("—", None, ""), (dove, foglio)
        return
    assert isinstance(foglio, (int, float)) and not isinstance(foglio, bool), (dove, foglio, atteso)
    d, rel = abs(foglio - atteso), abs(foglio - atteso) / abs(atteso) if atteso else 0.0
    s = SCARTI.setdefault(gruppo, {"numeri": 0, "assoluto": 0.0, "relativo_oltre_0,01": 0.0, "dove": ""})
    s["numeri"] += 1
    if d > s["assoluto"]:
        s["assoluto"], s["dove"] = d, str(dove)
    if d > 1e-6:
        s["relativo_oltre_0,01"] = max(s["relativo_oltre_0,01"], rel)
    assert d <= max(scala, 0.001 * abs(atteso)), (dove, foglio, atteso)


@pytest.fixture(scope="module", autouse=True)
def scrivi_scarti():
    yield
    f = os.environ.get("FOGLIO_PROGETTO_SCARTI")
    if f:
        Path(f).write_text(json.dumps(SCARTI, ensure_ascii=False, indent=1), encoding="utf-8")


def potenza(ok, v):
    return "—" if not ok else ("zero" if v <= 0.005 else v)


# ------------------------------------------------------------------ struttura
def test_file_del_sito_aggiornato(modello):
    """Il file pubblicato ha le stesse formule e gli stessi testi che il generatore scrive oggi, e i risultati salvati."""
    wb, wv = openpyxl.load_workbook(FILE), openpyxl.load_workbook(FILE, data_only=True)
    assert wb.sheetnames == modello.wb.sheetnames == ["Dati", "Risultati", "Diagramma", "Trattamento", "Calcolo", "Stati", "Guida"]
    for ws in modello.wb:
        a = {c.coordinate: str(c.value) if isinstance(c.value, list) else c.value for r in ws.iter_rows() for c in r if c.value not in (None, "")}   # list: testo a colori
        b = {c.coordinate: c.value for r in wb[ws.title].iter_rows() for c in r if c.value is not None}
        assert a == b, ws.title
    assert isinstance(wv["Risultati"][modello.celle["R.V"][1]].value, (int, float))
    piene = sum(1 for ws in wb for r in ws.iter_rows() for c in r if isinstance(c.value, str) and c.value.startswith("=") and wv[ws.title][c.coordinate].value is not None)
    assert piene > 1500


def test_ingressi_uguali_al_csv(modello):
    """Voci, unità, partenze, limiti, menu e spiegazioni: stesso ordine del CSV; il trattamento singolo viene dopo."""
    ws = openpyxl.load_workbook(FILE)["Dati"]
    righe, gruppi, r = [], [], 6
    while not str(ws[f"A{r}"].value).startswith("Trattamento singolo"):
        (righe if ws[f"I{r}"].value else gruppi).append(r)
        r += 1
    gruppi = [g for g in gruppi if ws[f"A{g}"].value]
    assert [ws[f"I{x}"].value for x in righe] == ["d_" + c["nome"] for c in CAMPI] and righe[0] == int(GF.PRIMA_CELLA[1:])
    assert [ws[f"A{x}"].value for x in gruppi] == [GF.T.GRUPPI[g] for g in dict.fromkeys(c["gruppo"] for c in CAMPI)]
    elenchi = {k[2:]: d.attr_text for k, d in ws.parent.defined_names.items() if k.startswith("e_")}
    dv = {str(d.sqref): d for d in ws.data_validations.dataValidation}
    for x, c in zip(righe, CAMPI):
        partenza = c["scelte"][c["partenza"]] if c["tipo"] == "scelta" else c["partenza"] or (0 if c["partenza"] == 0 else None)
        assert (ws[f"A{x}"].value, ws[f"B{x}"].value or "", ws[f"D{x}"].value) == (c["etichetta"], c["unita"], partenza), c["nome"]
        assert ws[f"E{x}"].value == GF.nota(c)
        if c["tipo"] == "numero":
            d = dv[f"D{x}"]
            assert (d.type, float(d.formula1), float(d.formula2)) == ("decimal", c["minimo"], c["massimo"])
        elif c["tipo"] == "scelta":
            assert dv[f"D{x}"].formula1 == f"e_{c['nome']}"
            f, a = elenchi[c["nome"]].split("!")
            assert [z[0].value for z in ws.parent[f][a.replace("$", "")]] == list(c["scelte"].values())
    # grigio per i campi che non servono, uno per ogni «quando»
    grigie = {str(k.sqref) for k in ws.conditional_formatting if any("NOT(" in f for reg in k.rules for f in reg.formula)}
    assert grigie == {f"A{x}:G{x}" for x, c in zip(righe, CAMPI) if c["quando"]}


def test_ingressi_solo_in_dati():
    """Fuori da «Dati» nessuna cella gialla, nessuna convalida e nessun numero scritto a mano, tranne i contatori delle curve."""
    wb = openpyxl.load_workbook(FILE)
    for ws in wb:
        if ws.title == "Dati":
            continue
        assert not ws.data_validations.dataValidation, ws.title
        for r in ws.iter_rows():
            for c in r:
                assert ws.title == "Guida" or c.fill.start_color.rgb != "00" + GF.GIALLO, (ws.title, c.coordinate)
                assert not isinstance(c.value, (int, float)) or (ws.title == "Stati" and c.column == 1), (ws.title, c.coordinate, c.value)


def test_citazione_e_testi():
    """«Fonte: EuGEnio – eugenio.statocritico.it» in cima a ogni foglio, nel piè di stampa e sotto il grafico; testi pubblici puliti."""
    wb = openpyxl.load_workbook(FILE)
    for ws in wb:
        assert ws["A2"].value.startswith(GF.FONTE) and GF.FONTE in ws.oddFooter.left.text, ws.title
    z = zipfile.ZipFile(FILE)
    disegni = [n for n in z.namelist() if n.startswith("xl/drawings/drawing")]
    assert len(disegni) == 1 and not any("vba" in n.lower() for n in z.namelist())
    d = wb["Diagramma"]
    ancora = d._charts[0].anchor
    fonte = next(r for r in range(3, 60) if str(d[f"A{r}"].value).startswith(GF.FONTE))
    from openpyxl.utils.units import cm_to_EMU
    altezza = sum((d.row_dimensions[r].height or 15) for r in range(ancora._from.row + 1, fonte)) * 12700
    assert altezza >= cm_to_EMU(14.6) and fonte - ancora._from.row < 40                   # subito sotto il grafico, non dietro
    testo = " ".join(str(c.value) for ws in wb for r in ws.iter_rows() for c in r if c.value is not None and not str(c.value).startswith("="))
    for serve in ("massima", "indicativi", "non sono i valori delle norme", "non scarica il clima", "giornata tipo", "indipendente", "senza una fonte citata"):
        assert serve in testo, serve
    assert not re.search(r"\bPaolo\b|\bClaude\b|\bfase \d|[Dd]ecisione|forum|€|\bagente\b", testo)


def test_solo_funzioni_di_excel_2016():
    z = zipfile.ZipFile(FILE)
    usate, lunga = set(), 0
    for n in z.namelist():
        if n.startswith("xl/worksheets/sheet"):
            for f in re.findall(r"<f>(.*?)</f>", z.read(n).decode(), re.S):
                f = unescape(f)
                lunga = max(lunga, len(f))
                assert all(len(s) <= 257 for s in re.findall(r'"(?:[^"]|"")*"', f)), f[:80]          # costanti di testo: 255 caratteri al massimo
                usate |= set(re.findall(r"([A-Z_a-z][\w.]*)\(", re.sub(r'"(?:[^"]|"")*"', "", f)))
    assert usate <= {"IF", "AND", "OR", "NOT", "MIN", "MAX", "ABS", "INT", "EXP", "LN", "ROUND", "ROUNDUP", "SUM", "COUNTIF", "COUNTIFS", "INDEX", "MATCH", "IFERROR", "SQRT", "ISNUMBER", "FIND", "TRIM",
                     "SUBSTITUTE", "FIXED", "LOWER", "_xlfn.NUMBERVALUE"}, usate
    assert lunga < 8192
    assert "<calcPr" in z.read("xl/workbook.xml").decode() and "iterate=" not in z.read("xl/workbook.xml").decode()


# ------------------------------------------------------------------ parità della macchina
@lo
def test_nessuna_cella_in_errore(ricalcolati):
    for i, F in enumerate(ricalcolati):
        assert not RC.errori(F.v), (i, MACCHINA[i], RC.errori(F.v)[:5])


def _attesi_batterie(r):
    """Le batterie del gemello nelle cinque righe del foglio, con il lato acqua di aria/batterie.py."""
    I, p, out = r["ingressi"], r["p"], {}
    fl = {"glicole": I["glicole"], "percento": 0 if I["glicole"] == "nessuno" else I["glicole_percento"]}
    for s in (r["estate"], r["inverno"]):
        for b in s["batterie"] if s["possibile"] else []:
            riga = {"fredda_C": "q1", "fredda_C2": "q2", "post": "q3" if s["stagione"] == "estate" else "q5", "pre": "q4"}[b["id"]]
            o = {"ingresso": b["ingresso"], "uscita": b["uscita"], "tOut": b["uscita"]["t"], "m": b["m"], "p": p, "fluido": fl, "superficieFrontale": I["sup_frontale"]}
            fr = b["tipo"] == "fredda"
            a = B.fredda({**o, "wIn": I["fredda_in"], "wOut": I["fredda_out"]}) if fr else B.calda({**o, "wIn": I["calda_in"], "wOut": I["calda_out"]})
            quota = (s["postNetto"] / s["post"]) if riga == "q3" else 1
            incrocio = any("si incrociano" in t for t in a["avvisi"])
            out[riga] = {"Q": b["Qt"], "t1": b["ingresso"]["t"], "t2": b["uscita"]["t"], "acqua": None if a["portataAcqua"] is None else a["portataAcqua"] * quota,
                         "L": None if incrocio else a["lmtd"], "UA": a["UA"], "adp": a.get("tAdp"), "bagnata": a.get("bagnata"), "vel": a["velocita"], "avvisi": a["avvisi"], "fredda": fr}
    return out


IMPOSSIBILI = {"portata_insufficiente", "x_impossibile", "b_senza_esterna", "b_impossibile"}
SOLO_FOGLIO = {"b_no"}
NOMI_PAGINA = {"ur_estate": "ur_oltre_100", "ur_inverno": "ur_oltre_100"}


@lo
@pytest.mark.parametrize("i", range(len(MACCHINA)))
def test_parita_macchina(ricalcolati, modello, i):
    F, caso = ricalcolati[i], MACCHINA[i]
    r = G.calcola(caso)
    Po, vuoto = r["portata"], r["errore"] is not None
    k = lambda g, n, v, **o: confronta(g, (i, n), F[n], v, **o)
    msg = [(F.v["Calcolo"].get(f"A{x}"), F.v["Calcolo"][f"E{x}"], F.v["Calcolo"].get(f"H{x}", "")) for x in range(modello.calcolo.messaggi[0], modello.calcolo.messaggi[1] + 1) if F.v["Calcolo"][f"D{x}"] is True]
    mostrati = [F.v["Risultati"].get(f"C{x}") for x in range(modello.avvisi[0], modello.avvisi[1] + 1)]
    assert [t for t in mostrati if t] == [t for *_, t in msg][:GF.N_AVVISI] and len(msg) <= GF.N_AVVISI
    codici = lambda dove: {c for d, c, _ in msg if d == dove}
    k("portata", "R.V", Po["V"]), k("portata", "R.VOA", None if vuoto else Po["VOA"])
    if vuoto:
        assert r["errore"] in codici("Portata") and F["R.frigo"] == F["R.caldo"] == F["R.e.t"] == F["R.A.frigo"] == "—" and F["D.pe1.n"] == F["D.pi1.n"] == "—"
        return
    assert F["comanda"] == Po["comanda"] and codici("Portata") == set(Po["avvisi"])
    k("portata", "R.ricambi", Po["ricambi"])
    assert r["portata"]["m"] == pytest.approx(F["m"], rel=1e-9) and r["p"] == pytest.approx(F["p"], rel=1e-9)
    e, v = r["estate"], r["inverno"]
    for nome, x in (("R.frigo", potenza(e["possibile"], e["frigo"])), ("R.netto", potenza(e["possibile"], e["postNetto"])), ("R.caldo", potenza(v["possibile"], v["caldo"])), ("R.acqua", potenza(v["possibile"], v["acqua"]))):
        if isinstance(x, str):
            assert F[nome] == "—" if x == "—" else F[nome] in ("non serve", "nessuno", "nessuna"), (i, nome, F[nome])
        else:
            k("potenze", nome, x)
    N = lambda s, x: x if s["possibile"] else None
    for o, s in (("e", e), ("i", v)):
        sg = -1 if o == "e" else 1
        k("immissione", f"R.{o}.t", N(s, s["immissione"]["t"])), k("immissione", f"R.{o}.dt", N(s, sg * s["dt"])), k("immissione", f"R.{o}.x", N(s, s["immissione"]["xg"])), k("immissione", f"R.{o}.ur", N(s, s["urAmbiente"]))
        for j, c in enumerate(("ambiente", "esterna", "recupero", "ventilatore")):
            k("origine", f"R.{o}o{j}t", N(s, s["origine"][c]))
        k("origine", f"R.{o}ot", N(s, sum(s["origine"].values()) + (s["post"] if o == "e" else 0)))
        E, A, R, V, m, moa = s["esterno"], s["ambiente"], s["R"], s["immissione"], Po["m"], Po["mOA"]
        k("origine", f"R.{o}o0l", N(s, -sg * m * (V["x"] - A["x"]) * 2501 * -1 if o == "e" else m * (V["x"] - A["x"]) * 2501))
        k("origine", f"R.{o}o1l", N(s, -sg * moa * (E["x"] - A["x"]) * 2501)), k("origine", f"R.{o}o2l", N(s, sg * moa * (E["x"] - R["x"]) * 2501))
    assert not v["possibile"] or F["i.g"] == pytest.approx(v["recParte"], abs=1e-6)
    for q in "AB":
        s = r["confronto"][q]
        for a, b in (("frigo", "frigo"), ("lat", "frigoLatente"), ("tot", "postTotale"), ("cond", "condensa")):
            k("confronto", f"R.{q}.{a}", N(s, s[b]))
    pr = r["ingressi"]["post_recupero"]
    if pr == "doppia":
        k("recuperi", "R.doppia", N(e, e["postDoppia"]))
    if pr == "condensazione":
        k("recuperi", "R.pcond", N(e, e["postCondensazione"]))
    if e["terminali"]:
        te, ti = e["terminali"], v["terminali"]
        for n, x in (("tes", te["copertoSensibile"]), ("tesr", te["sensibile"]), ("tel", te["copertoLatente"]), ("telr", te["latente"])):
            k("terminali", "R." + n, N(e, x))
        k("terminali", "R.tis", N(v, ti["copertoSensibile"])), k("terminali", "R.tisr", N(v, ti["sensibile"]))
    # punti: stesso numero, stesso ordine
    for g, s in (("pe", e), ("pi", v)):
        if not s["possibile"]:
            assert F[f"D.{g}1.n"] == "—" and not F[f"D.{g}2.n"]
            continue
        q = [(a, b, c) for a, b, c in s["punti"]] + [("A", s["ambiente"], Po["m"]), ("X", s["espulsa"], Po["mOA"])]
        n = [x for x in range(1, 11) if f"D.{g}{x}.n" in modello.celle and F[f"D.{g}{x}.n"]]
        assert len(n) == len(q), (i, g)
        for x, (sg, st, m) in zip(n, q):
            assert F[f"D.{g}{x}.n"] == x
            for c in ("t", "ur", "xg", "h", "tdew"):
                k("punti", f"D.{g}{x}.{c}", st[c])
            k("punti", f"D.{g}{x}.V", m * st["v"] * 3600)
    # lato acqua
    att, avv = _attesi_batterie(r), []
    for q in ("q1", "q2", "q3", "q4", "q5"):
        s = e if q in ("q1", "q2", "q3") else v
        if not s["possibile"]:
            assert F[f"R.{q}.Q"] == "—"
        elif q not in att:
            assert F[f"R.{q}.Q"] == "non serve" and not F[f"R.{q}.acqua"]
        else:
            a = att[q]
            for c in ("Q", "t1", "t2", "acqua", "L", "UA"):
                k("acqua", f"R.{q}.{c}", a[c])
            if a["fredda"]:
                if a["bagnata"]:
                    k("acqua", f"R.{q}.adp", a["adp"])
                else:
                    assert F[f"R.{q}.adp"] == "asciutta"
            k("acqua", f"R.{q}.vel", a["vel"])
            avv += a["avvisi"]
    assert sorted(t for d, _, t in msg if d not in ("Portata", "Estate", "Inverno")) == sorted(avv), i
    # motivi: gli stessi; se una stagione non è realizzabile il foglio scrive solo la causa
    for dove, s in (("Estate", e), ("Inverno", v)):
        c = {NOMI_PAGINA.get(x, x) for x in codici(dove)} - SOLO_FOGLIO
        if s["possibile"]:
            assert c == set(s["motivi"]), (i, dove)
        else:
            assert c & IMPOSSIBILI and c <= set(s["motivi"]), (i, dove, c, s["motivi"])


@lo
@pytest.mark.skipif(not shutil.which("node"), reason="node non installato")
def test_frasi_uguali_alla_pagina(ricalcolati, modello):
    """Gli avvisi hanno le stesse parole e gli stessi numeri della pagina (a parte il punto delle migliaia e il segno meno)."""
    prova = """const U=require(process.argv[1]+"/progetto_uta.js"),C=JSON.parse(require("fs").readFileSync(0,"utf8"));
console.log(JSON.stringify(C.map((c)=>{const r=U.calcola(c,{batterie:null});if(r.errore)return [U.ERRORI[r.errore]];
return r.portata.avvisi.map((m)=>U.testo(m,r)[1]).concat(...["estate","inverno"].map((k)=>r[k].possibile?r[k].motivi.map((m)=>U.testo(m,r,r[k])[1]):[]))})))"""
    js = json.loads(subprocess.run(["node", "-e", prova, str(SITO)], input=json.dumps(MACCHINA), capture_output=True, text=True, encoding="utf-8", check=True).stdout)
    pulito = lambda t: re.sub(r"(?<=\d)\.(?=\d{3}\b)", "", t.replace("−", "-"))
    a0, a1 = modello.calcolo.messaggi
    contate = 0
    for i, (F, frasi) in enumerate(zip(ricalcolati, js)):
        foglio = {F.v["Calcolo"].get(f"H{x}") for x in range(a0, a1 + 1) if F.v["Calcolo"][f"D{x}"] is True}
        for t in frasi:
            assert pulito(t) in foglio, (i, t)
            contate += 1
    assert contate > 60


@lo
def test_campi_vuoti_testo_e_fuori_limite(modello, tmp_path):
    """Vuoto = partenza; numeri incollati come testo (virgola o punto) valgono; fuori limite = cella segnata e nessun risultato."""
    vuoto = {c["nome"]: None for c in CAMPI}
    virgola = {c["nome"]: str(c["partenza"]).replace(".", ",") for c in CAMPI if c["tipo"] == "numero" and c["partenza"] is not None}
    punto = {k: v.replace(",", ".") for k, v in virgola.items()}
    casi = [{}, vuoto, virgola, punto, {"est_t": 99}, {"bf": "abc"}, {"modo": "Altro"}, {"s_ur": 200}]
    F = [Foglio(modello, v) for v in ricalcola(casi, tmp_path)]
    assert all(not RC.errori(f.v) for f in F)
    for f in F[1:4] + F[7:]:
        assert f["R.V"] == pytest.approx(F[0]["R.V"], rel=1e-12) and f["R.frigo"] == pytest.approx(F[0]["R.frigo"], rel=1e-12) and f["R.q1.UA"] == pytest.approx(F[0]["R.q1.UA"], rel=1e-9)
    for f in F[4:7]:
        assert f["n_errori"] == 1 and f["R.V"] == f["R.frigo"] == f["R.caldo"] == "—" and "non valid" in f.v["Dati"]["A4"]
        assert isinstance(f["T.out.t"], (int, float))                                       # il trattamento singolo non ne risente
    assert F[7]["T.out.t"] == "—" and "non validi" in F[7]["T.esito"]


# ------------------------------------------------------------------ trattamento singolo
@pytest.fixture(scope="module")
def singoli(modello, tmp_path_factory):
    casi = [{"quota": q, "s_tipo": TIPI[k], "s_t": t, "s_ur": ur, "s_v": v, "s_p1": p1, "s_p2": p2, "s_p3": p3} for k, t, ur, v, p1, p2, p3, q in SINGOLI]
    return [Foglio(modello, v) for v in ricalcola(casi, tmp_path_factory.mktemp("excel_singoli"))]


@lo
@pytest.mark.parametrize("i", range(len(SINGOLI)))
def test_parita_trattamento_singolo(singoli, i):
    F, (tipo, t, ur, V, p1, p2, p3, quota) = singoli[i], SINGOLI[i]
    assert not RC.errori(F.v)
    p = P.pressione(quota)
    m, ing = V / (3600 * P.RA * 293.15 / (p / 1000)), P.stato(t, {"ur": ur}, p)
    o = P.trasforma(TIPI[tipo], ing, [p1, p2, p3], {"p": p, "ambiente": ing, "mdot": m, "mtot": m})
    d, u = o["dettagli"], o["uscita"]
    k = lambda n, v: confronta(f"singolo {tipo + 12}", (i, n), F["T." + n], v)
    k("in.t", t), k("in.xg", ing["xg"]), k("in.h", ing["h"]), k("tw", ing["twb"])
    manca = tipo > 0 and p1 is None
    riesce = not manca and {0: lambda: not d["gelo"], 1: lambda: d["ok"], 2: lambda: d["ok"] and not d["calda"], 3: lambda: d["ok"]}[tipo]()
    if not riesce:
        assert (o["t"], o["x"], o["Qt"], o["Pel"], o["Qrig"]) == (t, ing["x"], 0, 0, 0)       # anche il gemello non fa nulla
        assert all(F["T." + n] == "—" for n in ("out.t", "out.ur", "out.xg", "Qt", "Qs", "Ql", "tolta", "Pel", "Qrig", "consumo")) and F["T.esito"].startswith(("Manca" if manca else "Non realizzabile"))
        return
    for n, v in (("t", u["t"]), ("ur", u["ur"]), ("xg", u["xg"]), ("h", u["h"]), ("tdew", u["tdew"])):
        k("out." + n, v)
    if d.get("nessuna"):
        assert F["T.esito"].startswith("Non serve") and all(F["T." + n] == "non serve" for n in ("Qt", "Qs", "Ql", "Pel", "tolta")) and o["Qt"] == 0
        return
    assert F["T.esito"] == "Realizzabile."
    k("Qt", o["Qt"]), k("Qs", o["Qs"]), k("Ql", o["Ql"])
    if tipo == 0:
        k("evaporata", o["acqua"]), k("consumo", o["consumoAcqua"])
        assert F["T.tolta"] == F["T.Qrig"] == "non previsto" and F["T.Pel"] == "non calcolata"
    else:
        k("tolta", -o["acqua"])
        assert F["T.evaporata"] == F["T.consumo"] == "non previsto"
    if tipo in (1, 2):
        k("Pel", o["Pel"]), k("tADP", d["tADP"])
    if tipo == 1:
        k("Qev", d["Qevaporatore"]), k("Qcond", d["Qcondensatore"]), k("resa", d["resa"]), k("cop", d["cop"])
    if tipo == 3:
        k("Qrig", o["Qrig"])
    avv = " ".join(F[f"T.avviso{j}"] or "" for j in range(8))
    for pezzo, cerca in (("Fermato alla T", "Fermato"), ("cicli di concentrazione ≤ 1", "Cicli"), ("rischio di brina", "brina"), ("COP sopra 8", "COP sopra 8"), ("Batteria secca", "asciutta"), ("non fisico. ", "adsorbimento"), ("sotto 1 g/kg", "sotto 1 g/kg")):
        assert (pezzo in o["nota"]) == (cerca in avv) or pezzo == "non fisico. ", (i, pezzo, avv, o["nota"])


@lo
def test_trattamento_singolo_indipendente(singoli, ricalcolati, modello):
    """Cambiare trattamento non sposta di una virgola la macchina, e viceversa."""
    uguali = [f for f, s in zip(singoli, SINGOLI) if s[-1] == 0]
    assert len(uguali) > 10 and len({(f["R.V"], f["R.frigo"], f["R.caldo"], f["R.q1.UA"]) for f in uguali}) == 1
    senza = lambda f: {c: v for c, v in f.v["Risultati"].items()}
    assert all(senza(f) == senza(uguali[0]) for f in uguali)


def test_diagramma_senza_legenda_di_excel_e_valori_usati():
    """(31/12/2026) Excel mostrava anche le voci tolte dalla legenda e gli interi come «120,»."""
    import zipfile
    f = Path(__file__).resolve().parents[2] / "fase5-sito" / "sito" / "strumenti" / "progetto_UTA.xlsx"
    with zipfile.ZipFile(f) as z:
        assert b"<legend>" not in z.read("xl/charts/chart1.xml")
    import openpyxl
    wb = openpyxl.load_workbook(f)
    assert wb["Dati"]["C7"].number_format == "General" and "Estate: percorso dell'aria" in str(wb["Diagramma"]["A4"].value)
