#!/usr/bin/env python3
"""verifica.py – controlli del foglio CHP_autoconsumo.xlsx.

  python3 verifica.py FOGLIO.xlsx [--v4 v4.xlsx] [--simula cartella_di_simula.py] [--esito esito.json] [--json OUT]

1. struttura: errori di formula, calcolo iterativo spento, nomi risolti, peso, citazioni, valori presenti;
2. fedeltà: ogni etichetta, formato e larghezza di disposizione_v4.json allo stesso indirizzo (con --v4 anche contro il file originale);
3. cicli: ordine di calcolo delle celle senza riferimenti circolari (analisi delle dipendenze, non solo LibreOffice);
4. parità: risultati del foglio contro simula.py (calcolo indipendente in Python), letti con lo stesso caso;
5. bilanci: elettrico, termico, fasce, mesi.
simula.py non è in questa cartella: va indicata la cartella in cui si trova.
"""
import argparse
import datetime as dt
import json
import os
import re
import sys
import warnings

import numpy as np
from openpyxl import load_workbook

warnings.simplefilter("ignore")
QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, QUI)
import calcolo as K  # noqa: E402

# chiavi di simula.py → nome nel foglio (uguali, salvo dove indicato)
CHIAVI = {k: k for k in ("TotCaricoEl TotCaricoTh TotEel TotPth TotUtile TotComb TotDissip TotAuto TotImm TotPrel TotCaldaie TotOre TotAvvii TotGasCHP OreEq EtaGlob E_CHP F_CHP RefE RefH "
                         "PES RISP Kcoef CB C_Pre C_Post Risparmio S_el S_gas S_om S_tee VAN TIR LCOE SparkSpread TepRisparmiati CO2Risparmiata PBatt PBsempl InvSuRisp RispDomestico RispAltraIVA "
                         "CO2pareggio InvTot CAR").split()}


class Foglio:
    def __init__(self, path):
        self.wb = load_workbook(path, data_only=True)

    def rng(self, nome):
        sh, ref = list(self.wb.defined_names[nome].destinations)[0]
        return self.wb[sh][ref.replace("$", "")]

    def v(self, nome): return self.rng(nome).value

    def a(self, nome):
        r = self.rng(nome)
        return [[c.value for c in x] for x in r] if isinstance(r, tuple) else [[r.value]]


class _Celle:
    """Finto foglio del v5: restituisce le celle che simula.py legge per indirizzo."""
    def __init__(self, d): self.d = d

    def cell(self, row, column):
        class C: pass
        c = C(); c.value = self.d.get((row, column)); return c

    def __getitem__(self, a):
        class C: pass
        c = C(); c.value = self.d.get(a); return c


def adattatore(F, simula, scambia3=False):
    """Oggetto con la stessa interfaccia di simula.Ingressi, letto dal foglio nuovo.
    scambia3: mette lo scenario «a scelta» al posto del terzo (simula.py ne ha tre)."""
    class I:
        def __init__(s): s.wb = None

        def v(s, n):
            if n == "CO2rete": return F.v("CO2rete")
            if scambia3 and n in ("Tasso3", "CrescEl3", "CrescGas3"): n = n[:-1] + "4"
            return F.v(n)

        def a(s, n): return F.a(n)

        def col(s, foglio, colonna, r0, r1):
            return [x[0] for x in F.a({"AA": "GasGiorno", "AB": "GradiGiorno", "AF": "ElMis"}[colonna])]
    i = I()
    dg = {}
    for m in range(12):
        for j in range(3):
            dg[(61 + m, 2 + j)] = F.a("PrezzoAcqMese")[m][j]; dg[(61 + m, 8 + j)] = F.a("PrezzoCesMese")[m][j]
    dg["H33"] = F.v("FestaExtra")
    rg = {(9 + m, 2 + j): F.a("MatricePers")[m][j] for m in range(12) for j in range(3)}

    class WB(dict):
        sheetnames = []
    i.wb = WB({"Dati_generali": _Celle(dg), "Regimi": _Celle(rg)})
    return i


def esegui_simula(simula, F, scambia3=False):
    vecchio = simula.Ingressi
    simula.Ingressi = lambda p: adattatore(F, simula, scambia3)
    try: return simula.esegui("")
    finally: simula.Ingressi = vecchio


def scarto(a, b):
    if a == "non calcolabile": a = None          # simula.py restituisce None quando il TIR non esiste
    if isinstance(a, str) or isinstance(b, str) or a is None or b is None: return 0.0 if (a or None) == (b or None) else 1.0
    a, b = float(a), float(b)
    if abs(a) < 1e-6 and abs(b) < 1e-6: return 0.0
    return abs(a - b) / max(abs(a), abs(b))


def parita(F, simula):
    py = esegui_simula(simula, F); py4 = esegui_simula(simula, F, True)
    righe = [(k, F.v(n), py[k]) for k, n in CHIAVI.items()]
    for i, s in enumerate(("", "_2", "_3")):
        for k in ("VAN", "TIR", "PBatt"): righe.append((f"{k} scenario {i+1}", F.v(k + s), py[k + "_scenari"][i]))
    for k in ("VAN", "TIR", "PBatt"): righe.append((f"{k} scenario 4", F.v(k + "_4"), py4[k + "_scenari"][2]))
    for n, (k, v) in zip(("CO2conMedio", "CO2conTermo", "CO2conGas"), py["CO2perFattore"].items()): righe.append((f"CO2 {k}", F.v(n), v))
    out = [(k, a, float(b) if isinstance(b, (np.floating, np.integer)) else b, scarto(a, b)) for k, a, b in righe]
    return out, py


def ore_parita(F, simula):
    """Confronto ora per ora: scarto assoluto massimo (kWh) di ogni colonna."""
    p = simula.leggi_parametri(adattatore(F, simula)); cal = simula.calendario(p["Anno"], p["FestaExtra"]); L = simula.carichi(p, cal)
    man = p["ManutOverride"] if isinstance(p["ManutOverride"], (int, float)) else p["Mod"]["manut"]
    mac = simula.Macchina(p["Mod"], p["Scala"]); R = simula.simula_ore(p, cal, L, mac, simula.costanti(p, man))
    w = F.wb["Piano"]; col = lambda c: np.array([x[0].value or 0 for x in w[f"{c}{K.R0}:{c}{K.R1}"]], float)
    out = {}
    for c, y in (("AO", L["el"]), ("AC", L["th"]), ("AY", L["fr"]), ("AV", R["Pel"]), ("AW", R["Pt"]), ("BB", R["F"]), ("BC", R["diss"]), ("BD", R["prel"]), ("CA", R["utile"]), ("CB", R["caldaie"]),
                 ("AZ", R["freddo"]), ("BZ", R["soc"]), ("BE", R["x"])):
        out[c] = float(np.abs(col(c) - y).max())
    val = cal["valido"] == 1
    out["AK (fascia)"] = float(np.abs(col("AK") - cal["fascia"])[val].max()); out["AJ (mese)"] = float(np.abs(col("AJ") - cal["mese"])[val].max())
    return out


def bilanci(F):
    w = F.wb["Piano"]; c = lambda k: np.array([x[0].value or 0 for x in w[f"{k}{K.R0}:{k}{K.R1}"]], float)
    b = {}
    b["produzione = autoconsumo + immissione"] = np.abs(c("AV") - sum(c(k) for k in ("AP", "AQ", "AR", "AS", "AT", "AU"))).max()
    b["carico − frigo evitato = autoconsumo + prelievo"] = np.abs(c("AO") - c("BV") - c("AP") - c("AQ") - c("AR") - c("BD")).max()
    b["calore prodotto = diretto + assorbitore + carica + dissipato"] = np.abs(c("AW") - c("BT") - c("BU") - c("BX") - c("BC")).max()
    b["carico termico = diretto + scarica + recupero + caldaie"] = np.abs(c("AC") - c("BT") - c("BY") - c("BA") - c("CB")).max()
    b["valori negativi"] = -min(0, *(c(k).min() for k in ("AP", "AQ", "AR", "AS", "AT", "AU", "BC", "BD", "BT", "CA", "CB", "BX", "BY", "BZ")))
    v = lambda a: w[a].value
    b["mesi: somma E10:J21 = totale"] = abs(sum(v(f"{k}{r}") for k in "EFGHIJ" for r in range(10, 22)) - F.v("TotEel"))
    b["k€: G143 = E143 + F143"] = abs(v("G143") - v("E143") - v("F143"))
    b["k€: E40 = −risparmio"] = abs(v("E40") * 1000 + F.v("Risparmio"))
    b["k€: J211 = VAN (durata ≤ 20)"] = abs(v("J211") * 1000 - F.v("VAN")) if F.v("Durata") <= 20 else 0.0
    b["tep: G149 = G148 − G147"] = abs(v("G149") - v("G148") + v("G147")); b["CO2: G154 = G153 − G152"] = abs(v("G154") - v("G153") + v("G152"))
    return {k: float(x) for k, x in b.items()}


def fedelta(path, v4=None):
    """Etichette, formati, stili di base, larghezze e unioni agli indirizzi originali."""
    d = json.load(open(os.path.join(QUI, "disposizione_v4.json"), encoding="utf-8")); wb = load_workbook(path)
    cambi = {k: v for k, (v, _) in K.piano().items()}; ris = {}
    for nome in ("Piano", "auto"):
        w = wb[nome]; f = d["fogli"][nome]; mod = cambi if nome == "Piano" else K.auto()
        et = ok = fo = fm = fbad = 0; div = []
        for a, x in f["celle"].items():
            c = w[a]
            if "t" in x:
                if nome == "Piano" and a in K.riquadro_car(): continue          # riquadro A50:M78: ha testi suoi
                et += 1
                if c.value == x["t"]: ok += 1
                else: div.append((a, x["t"], c.value))
            if "f" in x:
                fo += 1
                col_oraria = nome == "Piano" and re.match(r"(Y|Z|A[A-Z]|B[A-E])4$", a)     # dichiarate in ORARIE e GIORNI
                if a not in mod and not col_oraria and c.value != x["f"].replace("$8763", "$8787"): fbad += 1
            if nome == "Piano" and a not in ("N1", "O1", "P1", "Q1", "N2", "O2", "P2", "Q2", "M42", "N42", "A14", *K.riquadro_car()) and not re.match(r"A(1\d|2[01])$", a) and c.number_format != d["stili"][x["s"]]["n"]: fm += 1
        larg = [i for m, M, l, h in f["colonne"] for i in range(m, min(M, 57) + 1) if abs(w.column_dimensions[_L(i)].width - l) > 0.01 or bool(w.column_dimensions[_L(i)].hidden) != bool(h)]
        un = set(f["unioni"]) - {str(m) for m in w.merged_cells.ranges}
        ris[nome] = dict(etichette=et, uguali=ok, cambiate=[(a, p, str(n)[:60]) for a, p, n in div], formule_originali=fo, formule_non_dichiarate_diverse=fbad, formati_diversi=fm, larghezze_diverse=larg, unioni_mancanti=sorted(un))
    g = wb["Piano"]._charts; ris["grafici"] = dict(piano=len(g), orario=len(wb["orario"]._charts), attesi=len(d["grafici"]))
    if v4:
        o = load_workbook(v4).worksheets[0]; w = wb["Piano"]; tot = diversi = 0; el = []
        for r in range(1, 214):
            for c in range(1, 58):
                x = o.cell(r, c)
                if x.data_type == "s" and not (r > 3 and c > 24):
                    tot += 1
                    if w.cell(r, c).value != x.value: diversi += 1; el.append(x.coordinate)
        ris["contro_v4"] = dict(testi=tot, diversi=diversi, celle=el)
    return ris


def _L(i):
    from openpyxl.utils import get_column_letter
    return get_column_letter(i)


def cicli(path):
    """Ordina le celle per dipendenza (Kahn). Gli intervalli lunghi si trattano per colonna oraria, riga per riga quando la formula cita la stessa riga o la precedente."""
    from openpyxl.utils import column_index_from_string as NC
    wb = load_workbook(path); nomi = {k: v.attr_text for k, v in wb.defined_names.items()}
    pat = re.compile(r"(?:(Piano|Dati|auto|Analisi)!)?\$?([A-Z]{1,3})\$?(\d+)(?::\$?([A-Z]{1,3})\$?(\d+))?(?![A-Za-z_(])|([A-Za-z_][A-Za-z0-9_]*)")
    form = {}
    for w in wb.worksheets:
        for row in w.iter_rows():
            for c in row:
                if c.data_type == "f": form[(w.title, c.row, c.column)] = c.value
    # nodo: cella; per ridurre: le celle in righe orarie sopra la 10 e sotto la 8780 bastano (formule uguali lungo la colonna)
    def tieni(k): return not (k[0] == "Piano" and k[2] >= 25 and 12 < k[1] < 8785) and not (k[0] == "Analisi" and 1012 < k[1] < 9785)
    form = {k: f for k, f in form.items() if tieni(k)}
    per_foglio = {}
    for (s, r, c) in form: per_foglio.setdefault((s, c), []).append(r)

    def rif(f, s0):
        f = re.sub(r'"[^"]*"', '""', f)
        for m in pat.finditer(f):
            if m.group(6):
                if m.group(6) in nomi: yield from rif(nomi[m.group(6)], "Dati")
                continue
            s = m.group(1) or s0; c1, r1 = NC(m.group(2)), int(m.group(3)); c2, r2 = (NC(m.group(4)), int(m.group(5))) if m.group(4) else (c1, r1)
            for c in range(c1, c2 + 1):
                for r in per_foglio.get((s, c), ()):
                    if r1 <= r <= r2: yield (s, r, c)
    dip = {k: set(rif(f, k[0])) for k, f in form.items()}
    # l'intervallo AE usa INDEX(...):INDEX(...) dentro una colonna: coperto dalle stesse citazioni
    grado = {k: len(v) for k, v in dip.items()}; inv = {}
    for k, v in dip.items():
        for x in v: inv.setdefault(x, []).append(k)
    coda = [k for k, g in grado.items() if g == 0]; fatte = 0
    while coda:
        k = coda.pop(); fatte += 1
        for y in inv.get(k, ()):
            grado[y] -= 1
            if grado[y] == 0: coda.append(y)
    resto = [k for k, g in grado.items() if g > 0]
    return dict(celle=len(form), in_ciclo=len(resto), esempi=[f"{s}!{_L(c)}{r}" for s, r, c in resto[:12]])


def struttura(path):
    wb = load_workbook(path, data_only=True); wf = load_workbook(path)
    err = []; n = vuote = 0
    for w in wf.worksheets:
        wv = wb[w.title]
        for r, rv in zip(w.iter_rows(), wv.iter_rows()):
            for c, v in zip(r, rv):
                if c.data_type == "f":
                    n += 1
                    if isinstance(v.value, str) and v.value.startswith("#"): err.append(f"{w.title}!{c.coordinate} {v.value}")
                    if v.value is None: vuote += 1
    from openpyxl.utils import column_index_from_string as NC
    cella = lambda x: bool(re.fullmatch(r"[A-Za-z]{1,3}\d+", x)) and NC(re.sub(r"\d", "", x).upper()) <= 16384
    vietati = [x for x in wf.defined_names if cella(x) or re.fullmatch(r"[Rr]\d*([Cc]\d*)?|[Cc]\d*", x) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.]*", x)]
    cit = {w.title: any("eugenio.statocritico.it" in str(c.value) or "EuGEnio" in str(c.value) for r in w.iter_rows(max_row=2) for c in r) and "EuGEnio" in "".join(str(getattr(w.oddFooter, z).text) for z in ("left", "center", "right")) for w in wf.worksheets}
    return dict(formule=n, errori=len(err), elenco=err[:20], formule_con_testo_vuoto=vuote, nomi=len(wf.defined_names), nomi_non_ammessi_da_Excel=vietati, iterativo=bool(wf.calculation.iterate), peso_MB=round(os.path.getsize(path) / 1e6, 2), fogli=wf.sheetnames, citazione=cit)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("foglio"); ap.add_argument("--v4"); ap.add_argument("--simula"); ap.add_argument("--esito"); ap.add_argument("--json"); ap.add_argument("--senza-cicli", action="store_true")
    a = ap.parse_args(); out = {}
    out["struttura"] = struttura(a.foglio); print("STRUTTURA", json.dumps(out["struttura"], ensure_ascii=False))
    out["fedelta"] = fedelta(a.foglio, a.v4); print("FEDELTÀ", json.dumps(out["fedelta"], ensure_ascii=False))
    if not a.senza_cicli: out["cicli"] = cicli(a.foglio); print("CICLI", out["cicli"])
    F = Foglio(a.foglio)
    if F.wb["Piano"]["BT10"].value is None: print("BILANCI: il file pubblicato non ha i valori delle colonne orarie di appoggio; provarli con tests/test_foglio.py"); return
    out["bilanci"] = bilanci(F); print("BILANCI", {k: f"{v:.1e}" for k, v in out["bilanci"].items()})
    if a.simula:
        sys.path.insert(0, a.simula); import simula
        out["parita"], _ = parita(F, simula); m = max(out["parita"], key=lambda x: x[3])
        print("PARITÀ", len(out["parita"]), "grandezze, scarto massimo", f"{m[3]:.2e}", m[0]); out["ore"] = ore_parita(F, simula); print("ORA PER ORA (scarto assoluto max)", {k: f"{v:.1e}" for k, v in out["ore"].items()})
        for x in out["parita"]:
            if x[3] > 1e-9: print("   ", x)
    if a.esito:
        e = json.load(open(a.esito)); att = {r[0]: r[2] for r in e["righe"]}; att.update(e.get("python", {}))
        q = [(k, F.v(n), att[k], scarto(F.v(n), att[k])) for k, n in CHIAVI.items() if k in att]; m = max(q, key=lambda x: x[3])
        out["esito"] = q; print("CONTRO", os.path.basename(a.esito), len(q), "grandezze, scarto massimo", f"{m[3]:.2e}", m[0])
        for x in q:
            if x[3] > 1e-4: print("   ", x)
    if a.json: json.dump(out, open(a.json, "w"), ensure_ascii=False, indent=1, default=str)


if __name__ == "__main__":
    main()
