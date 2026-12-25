#!/usr/bin/env python3
"""costruisci_piano.py – genera il foglio piano_CHP.xlsx.

Il file nasce da zero: disposizione e stili da disposizione_v4.json, ingressi da campi.json, formule da calcolo.py.
Fogli: Dati (tutti gli ingressi), Piano (il vecchio foglio, celle non spostate), orario (grafico), auto (appoggio), Guida.

Uso:
  python3 costruisci_piano.py [--out piano_CHP.xlsx] [--caso caso.json] [--vuoto] [--senza-ricalcolo]
  senza --caso si usa il caso SINTETICO (ospedale inventato, seme fisso); --vuoto lascia solo i predefiniti.
Formato del caso: {"campi": {id: valore}, "tabelle": {id: matrice}, "serie": {id: lista}, "modelli": [righe]}.
"""
import argparse
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from copy import copy
from xml.sax.saxutils import escape

import numpy as np
from openpyxl import Workbook, load_workbook
from openpyxl.chart.chartspace import ChartSpace
from openpyxl.chart.reader import read_chart
from openpyxl.chart.layout import Layout, ManualLayout
from openpyxl.comments import Comment
from openpyxl.drawing.spreadsheet_drawing import AbsoluteAnchor, AnchorMarker, TwoCellAnchor
from openpyxl.drawing.xdr import XDRPoint2D, XDRPositiveSize2D
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import column_index_from_string as NC, get_column_letter as LC
from openpyxl.workbook.defined_name import DefinedName
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.page import PrintPageSetup
from openpyxl.worksheet.pagebreak import Break
from openpyxl.xml.functions import fromstring

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, QUI)
import calcolo as K  # noqa: E402

CITA = "Fonte: EuGEnio – eugenio.statocritico.it"
MESI = "gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre".split()
GIALLO, ARANCIO, GRIGIO, TITOLO, TESTATA = "FFF2CC", "F8CBAD", "EDEDED", "1F4E78", "D9E1F2"
SOTTILE = Side(style="thin", color="BFBFBF")
BORDO = Border(left=SOTTILE, right=SOTTILE, top=SOTTILE, bottom=SOTTILE)
RIEMPI = {c: PatternFill("solid", fgColor=c) for c in (GIALLO, ARANCIO, GRIGIO, TITOLO, TESTATA)}
FORMATI = {"percentuale": "0.0###%", "intero": "0", "data": "dd/mm/yyyy", "testo": "General", "elenco": "General", "si_no": "General"}


def leggi_json(nome):
    with open(os.path.join(QUI, nome), encoding="utf-8") as f:
        return json.load(f)


def font(**k):
    k.setdefault("name", "Arial"); k.setdefault("size", 10)
    return Font(**k)


def formato(tipo, unita, id_=""):
    if tipo != "numero": return FORMATI[tipo]
    if unita in ("€/kWh", "€/Sm³", "kg CO₂/kWh", "–") or "tep/" in unita: return "0.0#####"
    if unita in ("kWh", "Sm³", "kW", "kWe", "€", "h", "Sm³/anno", "kWh frig.", "kVArh", "€/mese", "€/kWe"): return "#,##0"
    return "#,##0.0##"


# ====================================================================== caso d'esempio sintetico
def caso_sintetico():
    """Ospedale INVENTATO in zona E, anno 2025. Nessun legame con edifici veri: forme analitiche più rumore a seme fisso.
    I prezzi sono numeri tondi inventati, solo per far vedere un risultato."""
    rng = np.random.default_rng(20251225)
    anno = 2025
    g = np.arange(365)
    date = [dt.date(anno, 1, 1) + dt.timedelta(days=int(i)) for i in g]
    temp = 13.4 - 10.6 * np.cos(2 * np.pi * (g - 17) / 365) + np.convolve(rng.normal(0, 3.2, 371), np.ones(7) / 7 ** 0.5, "valid")
    acceso = np.array([d.month in (1, 2, 3, 11, 12) or (d.month == 4 and d.day <= 15) or (d.month == 10 and d.day >= 15) for d in date])
    gradi = np.where(acceso & (temp < 20), 20 - temp, 0).round(1)
    gas = 1150 + 235 * gradi + rng.normal(0, 90, 365)
    gas = np.maximum(gas, 700).round(0)
    mese = np.array([d.month for d in date])
    gas_m = [float(round(gas[mese == m].sum() * f, -1)) for m, f in zip(range(1, 13), 1 + rng.uniform(-0.02, 0.02, 12))]
    h = np.tile(np.arange(24), 365)
    gg = np.repeat(g, 24)
    dow = np.array([d.weekday() for d in date])[gg]
    giorno = np.exp(-((h - 12.5) / 5.2) ** 4)
    lavoro = np.where(dow < 5, 1.0, np.where(dow == 5, 0.55, 0.38))
    t_ora = temp[gg] + 4.5 * np.sin(2 * np.pi * (h - 9) / 24)
    el = 395 + 255 * giorno * lavoro + 24 * np.maximum(0, t_ora - 21) + rng.normal(0, 14, 8760)
    el = np.maximum(el, 250).round(1)
    # tre buchi di misura (ore a zero) per provare la ricostruzione
    for k in (1210, 1211, 4977): el[k] = 0
    q = (el * (0.31 + 0.05 * giorno) + rng.normal(0, 5, 8760)).clip(0).round(1)
    pasquetta = dt.date(2025, 4, 21)
    fest = {(1, 1), (1, 6), (4, 25), (5, 1), (6, 2), (8, 15), (11, 1), (12, 8), (12, 25), (12, 26)}
    fs = np.array([d.weekday() == 6 or (d.month, d.day) in fest or d == pasquetta for d in date])[gg]
    fascia = np.where(fs | (h < 7) | (h >= 23), 3, np.where(dow == 5, 2, np.where((h >= 8) & (h < 19), 1, 2)))
    mh = mese[gg]
    el_mf = [[float(round(el[(mh == m) & (fascia == f)].sum() * (1 + rng.uniform(-0.01, 0.01)), -1)) for f in (1, 2, 3)] for m in range(1, 13)]
    freddo = [0, 0, 0, 0, 60000, 150000, 210000, 195000, 90000, 0, 0, 0]
    return dict(
        campi=dict(NomeProgetto="Caso d'esempio inventato: ospedale in zona E", Comune="(inventato)", Anno=anno, PotCaldaie=6000, ModelloScelto="generico 633 kWe (indicativo)",
                   PGcald=0.50, PGchp=0.50, PotAss=0),
        tabelle=dict(GasFattM=[[x] for x in gas_m], ElFattMF=el_mf, FrigoMese=[[x] for x in freddo],
                     FermoOre=[[x] for x in (12, 12, 48, 12, 12, 24, 12, 12, 48, 12, 12, 24)], FermoGiorno=[[x] for x in (8, 5, 12, 2, 6, 10, 7, 11, 15, 13, 5, 9)],
                     PrezzoAcqF=[[0.20, 0.18, 0.15]], PrezzoCesF=[[0.07, 0.06, 0.05]]),
        serie=dict(GasGiorno=gas.tolist(), GradiGiorno=gradi.tolist(), ElMis=el.tolist(), ReattivaMis=q.tolist()))


# ====================================================================== costruzione
class Piano:
    def __init__(self, caso, vuoto=False):
        self.def_ = leggi_json("campi.json")
        self.disp = leggi_json("disposizione_v4.json")
        self.caso = {"campi": {}, "tabelle": {}, "serie": {}} if vuoto else caso
        self.pos = {}           # id -> (riga, colonna, righe, colonne) in Dati
        self.modelli = self.caso.get("modelli")
        self.wb = Workbook()
        self.D = self.wb.active; self.D.title = "Dati"
        self.P = self.wb.create_sheet("Piano")
        self.O = self.wb.create_chartsheet("orario")
        self.A = self.wb.create_sheet("auto")
        self.G = self.wb.create_sheet("Guida")
        self.mappa = {"dati": {}, "piano": {}, "piano_colonne_orarie": {}, "auto": {}}

    def nome(self, n, rif):
        self.wb.defined_names[n] = DefinedName(n, attr_text=rif)

    # --- indirizzi: {id}, {id[i,j]}
    def ind(self, id_, i=0, j=0, foglio=True, ass=True):
        r, c, _, _ = self.pos[id_]
        a = f"${LC(c+j)}${r+i}" if ass else f"{LC(c+j)}{r+i}"
        return ("Dati!" if foglio else "") + a

    def risolvi(self, f):
        if not isinstance(f, str) or "{" not in f: return f

        def sost(m):
            id_, i, j = m.group(1), m.group(2), m.group(3)
            return self.ind(id_, int(i or 0), int(j or 0))
        return re.sub(r"\{(\w+)(?:\[(\d+),(\d+)\])?\}", sost, f)

    # ================================================================== Dati
    def dati(self):
        w = self.D
        w.sheet_properties.outlinePr.summaryBelow = False
        w.sheet_properties.tabColor = "FFC000"
        for c, l in zip("ABCDEFGHIJKL", (17, 58, 26, 13, 13, 14, 13, 13, 13, 13, 13, 13)): w.column_dimensions[c].width = l
        for i in range(13, 49): w.column_dimensions[LC(i)].width = 13
        w["A1"] = CITA; w["A1"].font = font(size=8, italic=True, color="7F7F7F")
        w["A2"] = "Dati di ingresso – calcolo di un cogeneratore in autoconsumo"; w["A2"].font = font(size=14, bold=True)
        w["D2"] = "=IF(NomeProgetto=\"\",\"\",NomeProgetto)"; w["D2"].font = font(italic=True)
        for c, t in zip("ABCDEFGL", ("Codice", "Voce", "Valore", "Unità", "Predefinito", "Stato", "Fonte", "Nota")):
            w[f"{c}3"] = t
        for i in range(1, 17):
            w.cell(3, i).font = font(bold=True, color="FFFFFF"); w.cell(3, i).fill = RIEMPI[TITOLO]
        w.freeze_panes = "C4"
        r = 4
        for t in ("Si scrive solo nelle celle gialle; arancione = valore da verificare; grigio = campo previsto, non ancora usato. Il foglio Piano si aggiorna da solo.",
                  "I pulsanti + e – a sinistra aprono e chiudono i gruppi. Un collegamento dell'indice non apre un gruppo chiuso: aprirlo con il +.",
                  "Prezzi dell'energia e valore dei certificati non hanno un valore proposto: li scrive chi fa lo studio. Le percentuali si scrivono come 95 %."):
            w.cell(r, 2, t).font = font(size=9, italic=True); r += 1
        w.cell(r, 2, "Indice dei gruppi").font = font(bold=True); w.cell(r, 3, "Situazione").font = font(bold=True); r += 1
        r_ind = r; r += len(self.def_["gruppi"]) + 1
        self.dv = {}
        for gr in self.def_["gruppi"]:
            r = self.gruppo(gr, r, r_ind + gr["n"] - 1)
        for (_, _), dv in self.dv.items(): w.add_data_validation(dv)
        ult = w.max_row
        w.conditional_formatting.add(f"F4:F{self.r_serie}", CellIsRule(operator="equal", formula=['"MANCA"'], font=Font(bold=True, color="C00000")))
        w.conditional_formatting.add(f"F4:F{self.r_serie}", CellIsRule(operator="equal", formula=['"da verificare"'], font=Font(color="C65911")))
        w.print_area = f"A1:P{self.r_stampa}"
        w.page_setup.orientation = "landscape"; w.page_setup.paperSize = 9; w.page_setup.fitToWidth = 1; w.page_setup.fitToHeight = 0
        w.sheet_properties.pageSetUpPr.fitToPage = True
        w.print_title_rows = "1:3"
        w.oddFooter.left.text = CITA; w.oddFooter.right.text = "&P/&N"
        for e, v in (("ElencoModalita", None),): pass
        return ult

    def convalida(self, cella, tipo, mn, mx, elenco):
        k = (json.dumps([tipo, mn, mx, elenco], ensure_ascii=False), 0)
        if k not in self.dv:
            if elenco:
                f = elenco[1:] if isinstance(elenco, str) else '"' + ",".join(elenco) + '"'
                if not isinstance(elenco, str) and any("," in x for x in elenco): raise ValueError(elenco)
                dv = DataValidation(type="list", formula1=f, allow_blank=True)
                dv.error = "Scegliere una voce dell'elenco"
            elif tipo == "data": dv = DataValidation(type="date", operator="greaterThan", formula1="1", allow_blank=True); dv.error = "Serve una data"
            elif mn is None and mx is None: return
            else:
                t = "whole" if tipo == "intero" else "decimal"
                if mn is not None and mx is not None: dv = DataValidation(type=t, operator="between", formula1=str(mn), formula2=str(mx), allow_blank=True); dv.error = f"Valore tra {mn} e {mx}"
                elif mn is not None: dv = DataValidation(type=t, operator="greaterThanOrEqual", formula1=str(mn), allow_blank=True); dv.error = f"Valore non inferiore a {mn}"
                else: dv = DataValidation(type=t, operator="lessThanOrEqual", formula1=str(mx), allow_blank=True); dv.error = f"Valore non superiore a {mx}"
            dv.showErrorMessage = True; dv.errorTitle = "Valore non ammesso"
            self.dv[k] = dv
        self.dv[k].add(cella)

    def stile_ingresso(self, c, stato, attivo=True, numfmt="General"):
        c.fill = RIEMPI[GRIGIO if not attivo else ARANCIO if stato == "da verificare" else GIALLO]
        c.font = self._f_in if attivo else self._f_no
        c.border = BORDO; c.number_format = numfmt; c.alignment = self._al

    def gruppo(self, gr, r, r_ind):
        w = self.D; n = gr["n"]
        self._f_in = font(color="0000FF"); self._f_no = font(color="7F7F7F"); self._al = Alignment(horizontal="right")
        r_tit = r
        w.cell(r, 1, n); w.cell(r, 2, gr["titolo"])
        for i in range(1, 17): w.cell(r, i).fill = RIEMPI[TITOLO]; w.cell(r, i).font = font(bold=True, color="FFFFFF")
        w.cell(r, 1).alignment = Alignment(horizontal="left")
        if n == 19: self.r_serie = r
        if n == 13: self.r_stampa = None
        r += 1; ini = r
        campi = [c for c in self.def_["campi"] if c["gruppo"] == n]
        for c in campi:
            self.voce(c, r); r += 1
        for t in [t for t in self.def_["tabelle"] if t["gruppo"] == n]:
            r = self.tabella(t, r + 1)
        serie = [s for s in self.def_["serie"] if s["gruppo"] == n and s["attivo"]]
        if serie: r = self.serie(serie, r, n)
        if n == 17:
            for s in [s for s in self.def_["serie"] if not s["attivo"]]:
                w.cell(r, 1, s["id"]).font = font(size=8, color="7F7F7F"); w.cell(r, 2, s["etichetta"]).font = font(color="7F7F7F"); w.cell(r, 4, s["unita"]).font = font(size=9)
                w.cell(r, 6, "previsto"); w.cell(r, 12, s["nota"] + " (serie: non ancora presente nel foglio)").font = font(size=9); r += 1
        if n < 18: r += 1       # riga libera a fine gruppo
        fine = r - 1
        for i in range(ini, fine + 1):
            w.row_dimensions[i].outlineLevel = 1
            if not gr["aperto"]: w.row_dimensions[i].hidden = True
        if n <= 17:
            cont = f'=IF(COUNTIF(F{ini}:F{fine},"MANCA")>0,COUNTIF(F{ini}:F{fine},"MANCA")&" da compilare; ","")&COUNTIF(F{ini}:F{fine},"da verificare")&" da verificare"'
            if n == 17: cont = "non attivi"
        else: cont = "=" + "&\"; \"&".join(f'COUNT({self.ind(s["id"],foglio=False)}:{self.ind(s["id"],s["righe"]-1,foglio=False)})&" valori"' for s in serie[:1])
        w.cell(r_tit, 6, cont)
        k = w.cell(r_ind, 2, f'{n}. {gr["titolo"]}'); k.hyperlink = f"#Dati!A{r_tit}"; k.font = font(color="0563C1", underline="single")
        w.cell(r_ind, 3, f"=F{r_tit}").font = font(size=9)
        self.r_stampa = r_tit if n == 14 else self.r_stampa if n > 14 else fine
        if n == 13: self.r_stampa = fine
        return r

    def voce(self, c, r):
        w = self.D; id_ = c["id"]; self.pos[id_] = (r, 3, 1, 1)
        w.cell(r, 1, id_).font = font(size=8, color="7F7F7F")
        w.cell(r, 2, c["etichetta"]).font = font(color="000000" if c["attivo"] else "7F7F7F")
        v = self.caso["campi"].get(id_, c["predefinito"])
        fmt = formato(c["tipo"], c["unita"], id_)
        k = w.cell(r, 3, v); self.stile_ingresso(k, c["stato"], c["attivo"], fmt)
        if c["tipo"] in ("testo", "elenco"): k.alignment = Alignment(horizontal="left", wrap_text=isinstance(v, str) and len(v) > 27)
        if isinstance(v, str) and len(v) > 27: w.row_dimensions[r].height = 12.75 * (1 + len(v) // 27)
        w.cell(r, 4, c["unita"]).font = font(size=9)
        e = w.cell(r, 5, c["predefinito"]); e.font = font(size=9, color="7F7F7F"); e.number_format = fmt; e.alignment = Alignment(horizontal="right", shrink_to_fit=True)
        x = f"C{r}"
        if not c["attivo"]: st = "previsto"
        else:
            pieno = '"inserito"' if c["predefinito"] is None else f'IF({x}=E{r},"{"da verificare" if c["stato"]=="da verificare" else "predefinito"}","inserito")'
            st = f'=IF(ISBLANK({x}),"{"MANCA" if c["obbligatorio"] else "facoltativo"}",{pieno})'
        w.cell(r, 6, st).font = font(size=9); w.cell(r, 4).alignment = w.cell(r, 6).alignment = Alignment(horizontal="left", indent=1)
        w.cell(r, 7, c["fonte"]).font = font(size=9); w.cell(r, 12, c["nota"]).font = font(size=9)
        self.convalida(x, c["tipo"], c["min"], c["max"], c["elenco"])
        if c["attivo"]:
            t = c["etichetta"] + (f" [{c['unita']}]" if c["unita"] else "")
            if c["min"] is not None or c["max"] is not None:
                p = lambda z: "" if z is None else (f"{z*100:g} %" if c["tipo"] == "percentuale" else f"{z:g}").replace(".", ",")
                t += "\nLimiti: " + (f"da {p(c['min'])} a {p(c['max'])}" if None not in (c["min"], c["max"]) else f"almeno {p(c['min'])}" if c["max"] is None else f"al massimo {p(c['max'])}")
            if c["cella_v4"]: t += f"\nNel foglio originale: {c['cella_v4']}"
            k.comment = Comment(t, "EuGEnio", width=300, height=90)
        self.nome(id_, self.ind(id_))
        self.mappa["dati"][id_] = dict(cella=x, tipo=c["tipo"], attivo=c["attivo"])

    def tabella(self, t, r):
        w = self.D
        righe = t["righe"] if isinstance(t["righe"], list) else [None] * t["righe"]
        nr = len(righe)
        w.cell(r, 2, t["titolo"]).font = font(bold=True)
        for i in range(1, 17): w.cell(r, i).fill = RIEMPI[TESTATA]
        w.cell(r, 7, t["fonte"]).font = font(size=9); w.cell(r, 12, t["nota"]).font = font(size=9)
        r_t = r; r += 1
        ir = t["intestazione_righe"]
        w.cell(r, 2, "" if ir.startswith("@") else ir)
        w.cell(r, 2).font = font(size=9, bold=True); w.cell(r, 2).alignment = Alignment(horizontal="right")
        w.row_dimensions[r].height = 38
        c0 = 3 if t["id"] != "modelli" else 2; c = c0; prova = []
        for co in t["colonne"]:
            nc = len(co["etichette"]); id_ = co["id"]
            self.pos[id_] = (r + 1, c, nr, nc)
            if t["id"] == "modelli":
                mat = [[x[c - c0]] for x in (self.modelli or t["righe_predefinite"])]
                mat += [[None]] * (nr - len(mat))
            else: mat = self.caso["tabelle"].get(id_, co["predefinito"]) or [[None] * nc for _ in range(nr)]
            if len(mat) != nr or any(len(x) != nc for x in mat): raise ValueError(f"tabella {id_}: attese {nr}×{nc}")
            fmt = formato(co["tipo"], co["unita"])
            for j, e in enumerate(co["etichette"]):
                h = w.cell(r, c + j, e + (f"\n({co['unita']})" if co["unita"] and co["tipo"] != "elenco" else "")); h.font = font(size=9, bold=True)
                h.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            prot = None
            for i in range(nr):
                for j in range(nc):
                    k = w.cell(r + 1 + i, c + j, mat[i][j])
                    if prot is None: self.stile_ingresso(k, t["stato"], True, fmt); prot = k._style
                    else: k._style = prot
                    if co["tipo"] in ("testo", "elenco"): k.alignment = Alignment(horizontal="left", shrink_to_fit=co["tipo"] == "elenco")
            zona = f"{LC(c)}{r+1}:{LC(c+nc-1)}{r+nr}"
            self.convalida(zona, co["tipo"], co["min"], co["max"], co["elenco"])
            self.nome(id_, f"Dati!${LC(c)}${r+1}:${LC(c+nc-1)}${r+nr}")
            self.mappa["dati"][id_] = dict(zona=zona, tipo=co["tipo"], attivo=t["attivo"])
            if co["obbligatorio"]: prova.append(f"COUNT({zona})<{nr*nc}")
            c += nc
        if t["id"] != "modelli":
            for i, e in enumerate(righe):
                x = w.cell(r + 1 + i, 2, e); x.font = font(size=9); x.alignment = Alignment(horizontal="right")
            if ir.startswith("@"): self.nome(ir[1:], f"Dati!$B${r+1}:$B${r+nr}"); self.mappa["dati"][ir[1:]] = dict(zona=f"B{r+1}:B{r+nr}", tipo="testo", attivo=False)
        da_ver = "da verificare" if t["stato"] == "da verificare" else "tabella" if t["colonne"][0].get("predefinito") else "facoltativo"
        w.cell(r_t, 6, f'=IF(OR({",".join(prova)}),"MANCA","inserito")' if prova else da_ver).font = font(size=9)
        w.cell(r_t, 1, t["id"]).font = font(size=8, color="7F7F7F")
        return r + nr + 1

    def serie(self, serie, r, n):
        w = self.D
        w.cell(r, 2, "Incollare solo i valori. Una riga per giorno dal 1° gennaio (366 righe)." if n == 18 else "Incollare solo i valori. Una riga per ora dal 1° gennaio ore 0 (8.784 righe): l'ora saltata a marzo si ripete, la doppia di ottobre si media.").font = font(size=9, italic=True)
        r += 1
        w.cell(r, 1, "N."); w.cell(r, 2, "Giorno" if n == 18 else "Data e ora (inizio)")
        w.row_dimensions[r].height = 38
        nr = serie[0]["righe"]
        for j, s in enumerate(serie):
            w.cell(r, 3 + j, f"{s['etichetta']}\n({s['unita']})"); self.pos[s["id"]] = (r + 1, 3 + j, nr, 1)
            w.cell(r, 3 + j).comment = Comment(s["nota"], "EuGEnio", width=260, height=60)
            zona = f"{LC(3+j)}{r+1}:{LC(3+j)}{r+nr}"
            self.nome(s["id"], f"Dati!${LC(3+j)}${r+1}:${LC(3+j)}${r+nr}")
            self.mappa["dati"][s["id"]] = dict(zona=zona, tipo="serie", attivo=True)
        for j in range(1, 3 + len(serie)):
            x = w.cell(r, j); x.font = font(size=9, bold=True); x.fill = RIEMPI[TESTATA]; x.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        r += 1
        a = w.cell(r, 1); a.font = font(size=8, color="7F7F7F"); sa = a._style
        b = w.cell(r, 2); b.font = font(size=9); b.number_format = "dd/mm/yyyy" if n == 18 else "dd/mm/yyyy hh:mm"; b.alignment = Alignment(horizontal="right"); sb = b._style
        c = w.cell(r, 3); self.stile_ingresso(c, "ipotesi", True, "#,##0.0##"); sc = c._style
        vals = [self.caso["serie"].get(s["id"], []) for s in serie]
        for i in range(nr):
            x = w.cell(r + i, 1, i + 1); x._style = sa
            x = w.cell(r + i, 2, f"=DATE(Anno,1,1)+A{r+i}-1" if n == 18 else f"=DATE(Anno,1,1)+(A{r+i}-1)/24"); x._style = sb
            for j, v in enumerate(vals):
                x = w.cell(r + i, 3 + j, v[i] if i < len(v) else None); x._style = sc
        return r + nr

    # ================================================================== stili del v4
    def prepara_stili(self):
        self.st = []
        lato = lambda b: Side(style=b[0], color=b[1]) if b else Side()
        for d in self.disp["stili"]:
            f = d["f"]
            self.st.append((Font(name=f[0], size=f[1], bold=bool(f[2]), italic=bool(f[3]), underline=f[4] or None, color=f[5], vertAlign=f[6] if len(f) > 6 else None),
                            PatternFill("solid", fgColor=d["r"]) if d["r"] else PatternFill(), Border(*[lato(b) for b in d["b"]]),
                            Alignment(horizontal=d["a"][0], vertical=d["a"][1], wrap_text=bool(d["a"][2]), shrink_to_fit=bool(d["a"][3]), text_rotation=d["a"][4], indent=d["a"][5]), d["n"]))
        self.proto = {}

    def applica(self, c, i):
        if i in self.proto: c._style = copy(self.proto[i]); return
        c.font, c.fill, c.border, c.alignment, c.number_format = self.st[i]
        self.proto[i] = copy(c._style)

    def base(self, w, d, sostituzioni, zona):
        """Scrive celle, larghezze, unioni e altezze di un foglio originale."""
        self.scarti = getattr(self, "scarti", [])
        for a, x in d["celle"].items():
            c = w[a]; self.applica(c, x["s"])
            if a in sostituzioni: v = sostituzioni[a]
            elif "f" in x: v = x["f"].replace("$8763", "$8787")
            elif "ingresso" in x: v = None; self.scarti.append(f"{zona}!{a}")
            else: v = x.get("t", x.get("v"))
            c.value = self.risolvi(v)
            if "t" in x and a not in sostituzioni and str(v).startswith("="): c.data_type = "s"     # testo che comincia con «=»
        for a, v in sostituzioni.items():
            if a not in d["celle"]: w[a] = self.risolvi(v)
        for m, M, l, nasc in d["colonne"]:
            for i in range(m, min(M, 60) + 1):
                w.column_dimensions[LC(i)].width = l; w.column_dimensions[LC(i)].hidden = bool(nasc)
        for r in range(1, 214 if zona == "Piano" else 476): w.row_dimensions[r].height = d["altezza_predefinita"]
        for r, h in d["righe"]: w.row_dimensions[r].height = h
        for u in d["unioni"]:
            w.merge_cells(u)
        w.sheet_format.defaultRowHeight = d["altezza_predefinita"]

    # ================================================================== Piano
    def piano(self):
        w = self.P; d = self.disp["fogli"]["Piano"]
        nuove = K.piano()
        self.nuove = nuove
        self.base(w, d, {a: v for a, (v, _) in nuove.items()}, "Piano")
        for a, (v, perche) in nuove.items():
            ids = re.findall(r"\{(\w+)(?:\[(\d+),(\d+)\])?\}", v) if isinstance(v, str) else []
            self.mappa["piano"][a] = dict(motivo=perche, **({"dati": [i[0] for i in ids]} if ids else {}))
        # commenti originali, con il rimando a Dati
        for a, x in d["celle"].items():
            t = x.get("c")
            v = nuove.get(a, (None, ""))
            ids = re.findall(r"\{(\w+)", v[0]) if isinstance(v[0], str) else []
            if a in COMMENTI: t = COMMENTI[a]
            if ids: t = (t + "\n" if t else "") + "Si cambia nel foglio Dati, codice " + ", ".join(dict.fromkeys(ids))
            if t: w[a].comment = Comment(t, "EuGEnio", width=230, height=70)
        # serie di struttura: anni 0–20 e ore ci sono già nella disposizione
        co = {c: v["stile"] for c, v in d["colonne_orarie"].items()}
        ultimo_dato = {}
        # intestazioni delle colonne nuove
        w["BG1"] = "Appoggio alla simulazione oraria (colonne nuove)"; w["BG1"].font = font(bold=True)
        for c, (t1, t2, _) in K.NUOVE.items():
            w[f"{c}2"] = t1; w[f"{c}3"] = t2; w.column_dimensions[c].width = 10
            for r in (2, 3): w[f"{c}{r}"].alignment = Alignment(horizontal="center"); w[f"{c}{r}"].font = font(bold=(r == 2))
        w.column_dimensions["BF"].width = 3; w.column_dimensions["CE"].width = 3
        # colonne orarie
        formule = [(c, f) for c, f in K.ORARIE]
        rif = {i: self.pos[i] for i in ("ElMis", "ReattivaMis", "GasOrarioMis", "FrigoMis", "GasGiorno", "GradiGiorno")}

        def prepara(f):   # sostituisce {ElMis} con la cella della riga giusta
            for i, (r, c, _, _) in rif.items(): f = f.replace("{%s}" % i, f"Dati!${LC(c)}{{x_{i}}}")
            return f
        import string
        prot = {}
        w["CG3"].font = font(); f_nuovo = font()
        for c, f in formule:
            fp = prepara(f); campi = {n for _, n, _, _ in string.Formatter().parse(fp) if n}
            for r in range(K.R0, K.R1 + 1):
                x = w[f"{c}{r}"]
                if c not in prot:
                    if c in co: self.applica(x, co[c])
                    else: x.font = f_nuovo; x.number_format = K.NUOVE[c][2]
                    prot[c] = copy(x._style)
                else: x._style = copy(prot[c])
                if r == K.R0 and c in K.PRIMA_RIGA: x.value = K.PRIMA_RIGA[c]; continue
                x.value = fp.format(r=r, p=r - 1, **{n: rif[n[2:]][0] + r - K.R0 for n in campi if n.startswith("x_")})
            self.mappa["piano_colonne_orarie"][c] = "nuova" if c in K.NUOVE else "originale"
        for c, g in (("AG", lambda i: i % 24), ("AH", lambda i: (i + 1) % 24), ("AI", lambda i: i + 1)):
            for i in range(K.N_ORE):
                x = w[f"{c}{K.R0+i}"]; self.applica(x, co[c]); x.value = g(i)
        for c, f in K.GIORNI:
            fp = prepara(f)
            campi = {n for _, n, _, _ in string.Formatter().parse(fp) if n and n.startswith("x_")}
            for r in range(K.R0, K.RG + 1):
                x = w[f"{c}{r}"]
                if c in co: self.applica(x, co[c])
                else: x.font = f_nuovo; x.number_format = K.NUOVE[c][2]
                x.value = fp.format(r=r, **{n: rif[n[2:]][0] + r - K.R0 for n in campi})
        for i in range(K.N_GIORNI):
            x = w[f"Z{K.R0+i}"]; self.applica(x, co["Z"]); x.value = i + 1
        for c in ("Y", "AF"):
            pass
        # etichette di stile: scheda 21bis in grigio
        for riga in w["A50:Q78"]:
            for x in riga:
                f = copy(x.font); x.font = Font(name=f.name, size=f.size, bold=f.bold, italic=f.italic, color="969696", vertAlign=f.vertAlign)
        for r in range(10, 22): self.applica(w[f"A{r}"], d["celle"]["A15"]["s"])
        w["N42"].number_format = "0.0%"; w["N42"].font = font(); w["M42"].font = font(); w["M42"].alignment = Alignment(horizontal="right")
        w["N42"].alignment = Alignment(horizontal="right")
        # citazione in celle libere
        w.merge_cells("N1:Q2"); w["N1"] = "Fonte: EuGEnio – eugenio. statocritico.it"
        w["N1"].font = font(size=6, italic=True, color="7F7F7F"); w["N1"].alignment = Alignment(wrap_text=True, vertical="center")
        w["B214"] = "Righe riservate alle parti nuove (dimensionamento, sensibilità, controlli, consuntivo): posto da decidere"
        w["B214"].font = font(size=8, italic=True, color="969696")
        w.freeze_panes = "A4"
        w.auto_filter.ref = f"AF2:AF{K.R1}"
        m = d["margini"]; pm = w.page_margins
        pm.left, pm.right, pm.top, pm.bottom, pm.header, pm.footer = m[0], m[1], m[2], max(m[3], 0.6), m[4], 0.3
        w.page_setup.orientation = "landscape"; w.page_setup.paperSize = 9; w.page_setup.scale = d["pagina"]["scala"]
        w.print_options.gridLines = True; w.print_options.horizontalCentered = True; w.print_options.verticalCentered = True
        for b in d["interruzioni"]: w.row_breaks.append(Break(id=b))
        w.print_area = "A1:Q213"
        w.oddHeader.left.text = "&D - &F"; w.oddHeader.center.text = "Valutazione tecnico-economica impianto di cogenerazione"; w.oddHeader.right.text = "&P/&N"
        w.oddFooter.center.text = CITA

    # ================================================================== grafici
    def grafici(self):
        w = self.P; EMU = 12700
        occupate = lambda r, c: w.cell(r, c).value is not None
        prossimi = sorted((g["da"][2], g["da"][3]) for g in self.disp["grafici"] if g["foglio"] == "Piano" and g["da"][0] in (6, 7))
        self.citazioni = []
        for g in self.disp["grafici"]:
            ch = read_chart(ChartSpace.from_tree(fromstring(g["xml"])))
            ch.roundedCorners = False
            if ch.title is not None: ch.title.overlay = False
            if ch.legend is not None: ch.legend.overlay = False
            for a in ("x_axis", "y_axis"):
                if hasattr(ch, a) and getattr(ch, a) is not None: getattr(ch, a).delete = False
            # le serie sulle colonne nascoste D (numero del mese) e K (non è uno scenario) non si vedevano nemmeno nell'originale: fuori
            if g["tipo"] == ["scatterChart"]:
                ch.ser = [x for x in ch.ser if not re.search(r"\$[DK]\$", x.yVal.numRef.f)]
            if g["foglio"] == "orario":
                for s, (a, b) in zip(ch.ser, (("AC", None), ("AO", None), ("BD", None))): s.val.numRef.f = K.col(a)
                self.orario(ch); continue
            da, a = list(g["da"]), list(g["a"])
            riga = a[2] + 2                      # prima riga (1-based) tutta sotto il grafico
            cc = da[0] + (2 if da[0] == 0 else 1)
            for r_s, off in prossimi:            # il grafico seguente parte subito sotto: si accorcia questo di una riga
                if da[0] in (6, 7) and r_s == riga - 1 and off < 70000: riga -= 1; a[2], a[3] = riga - 2, 158000
            if g["tipo"] == ["pie3DChart"]: riga, cc = 168, {0: 2, 1: 3, 4: 5}[da[0]]        # le tre torte sono affiancate
            while occupate(riga, cc) and cc < 16: cc += 1
            corta = cc == 3 or da[0] == 6
            ch.anchor = TwoCellAnchor("oneCell", _from=AnchorMarker(*da), to=AnchorMarker(*a))
            w.add_chart(ch)
            x = w.cell(riga, cc, CITA[7:] if corta else CITA); x.font = font(size=5 if cc == 3 else 6, italic=True, color="7F7F7F")
            x.alignment = Alignment(horizontal="left", vertical="top", shrink_to_fit=(cc == 3)); x.number_format = "General"
            self.citazioni.append((g["titolo"] or "grafico", x.coordinate))

    def orario(self, ch):
        from openpyxl.chart.title import Title
        from openpyxl.chart.text import RichText, Text
        from openpyxl.drawing.text import CharacterProperties, Paragraph, ParagraphProperties, RegularTextRun
        par = lambda t, sz, b: Paragraph(pPr=ParagraphProperties(defRPr=CharacterProperties(sz=sz, b=b)), r=[RegularTextRun(rPr=CharacterProperties(sz=sz, b=b), t=t)])
        ch.title = Title(tx=Text(rich=RichText(p=[par("Carichi orari dell'anno (kW)", 1200, True), par(CITA, 700, False)])), overlay=False)
        ch.x_axis.majorGridlines = None; ch.x_axis.tickLblSkip = 730; ch.x_axis.tickMarkSkip = 730
        self.O.add_chart(ch)
        ch.anchor = AbsoluteAnchor(pos=XDRPoint2D(0, 0), ext=XDRPositiveSize2D(9290050, 6010275))     # come lo scrive Excel; con 0×0 LibreOffice non lo disegna
        self.O.HeaderFooter.oddFooter.center.text = CITA
        self.O.pageSetup = PrintPageSetup(orientation="landscape", paperSize=9)

    # ================================================================== auto
    def auto(self):
        w = self.A; d = self.disp["fogli"]["auto"]
        self.base(w, d, K.auto(), "auto")
        w["A1"] = CITA; w["A1"].font = font(size=8, italic=True, color="7F7F7F")
        w["A2"] = "Tabelle di supporto, nelle posizioni del foglio originale e collegate a Dati. Non scrivere qui."; w["A2"].font = font(size=9, italic=True)
        w["G189"] = None
        # --- catena di calcolo da AH
        w["AH1"] = "Catena di calcolo (formule con nomi definiti, usate dal foglio Piano)"; w["AH1"].font = font(bold=True)
        for c, l in (("AF", 3), ("AG", 3), ("AH", 16), ("AI", 62), ("AJ", 16), ("AK", 3)): w.column_dimensions[c].width = l
        r = 3
        for n, et, f in K.SCALARI:
            if n == "#":
                r += 1
                for c in ("AH", "AI", "AJ"): w[f"{c}{r}"].fill = RIEMPI[TESTATA]
                w[f"AH{r}"] = et; w[f"AH{r}"].font = font(bold=True); r += 1; continue
            w[f"AH{r}"] = n; w[f"AI{r}"] = et; w[f"AJ{r}"] = f
            w[f"AH{r}"].font = font(size=8, color="7F7F7F"); w[f"AI{r}"].font = font(size=9); w[f"AJ{r}"].font = font()
            fmt = "#,##0.00##"
            if n in ("DataInizio", "Pasqua"): fmt = "dd/mm/yyyy"
            elif n.startswith(("Eta", "TIR", "PES", "Ref", "CHP", "xmin", "Quota")): fmt = "0.00%"
            elif n.startswith(("Tot", "C_", "S_", "R_", "VAN", "Inv", "Gas", "Risp", "Risparmio")) and n not in ("C_usato", "InvSuRisp"): fmt = "#,##0"
            w[f"AJ{r}"].number_format = fmt
            self.nome(n, f"auto!$AJ${r}"); self.mappa["auto"][n] = f"AJ{r}"; r += 1
        # --- tabelle di appoggio da AL
        def testa(c, r, t, titolo=False):
            x = w.cell(r, c, t); x.font = font(size=9, bold=True); x.alignment = Alignment(horizontal="left" if titolo else "center", wrap_text=not titolo)
            if titolo: x.fill = RIEMPI[TESTATA]
        c0 = NC("AL"); r = 3
        testa(c0, r, "Mesi: gas misurato, gradi giorno, pesi e ore per fascia, accisa elettrica", True); r += 1
        h = ["Mese", "Gas misurato", "Gradi giorno", "Peso F1", "Peso F2", "Peso F3", "Ore F1", "Ore F2", "Ore F3", "Peso frigo", "Consumo prima", "Accisa prima", "Consumo dopo", "Accisa dopo"]
        for i, t in enumerate(h): testa(c0 + i, r, t); w.column_dimensions[LC(c0 + i)].width = 12
        r += 1
        P0, P1 = K.R0, K.R1
        L = lambda i: LC(c0 + i)
        acc = lambda x: f"=IF({x}<=1200000,AccEl1*MIN({x},200000)+AccEl2*MAX(0,{x}-200000),AccEl1*200000+AccElFisso)*kEl"
        sm = lambda col, cr, k: f"SUMIF(Piano!${k}${P0}:${k}${P1},{cr},Piano!${col}${P0}:${col}${P1})"
        for i in range(12):
            q = r + i; m = f"${L(0)}{q}"
            v = [i + 1, f"=SUMIF(Piano!$AD$4:$AD$369,{m},Piano!$AA$4:$AA$369)", f"=SUMIF(Piano!$AD$4:$AD$369,{m},GradiGiorno)"]
            v += [f"={sm('BI', f'{m}*10+{f}', 'AL')}" for f in (1, 2, 3)] + [f"=COUNTIF(Piano!$AL${P0}:$AL${P1},{m}*10+{f})" for f in (1, 2, 3)]
            v += [f"={sm('BJ', m, 'AJ')}", f"={sm('AO', m, 'AJ')}", acc(f"${L(10)}{q}"), f"=${L(10)}{q}-{sm('BV', m, 'AJ')}+{sm('BC', m, 'AJ')}/RappDissip", acc(f"${L(12)}{q}")]
            for j, x in enumerate(v): w.cell(q, c0 + j, x).font = font(size=9); w.cell(q, c0 + j).number_format = "#,##0"
        z = lambda a, b: f"auto!${L(a)}${r}:${L(b)}${r+11}"
        for n, a, b in (("GasMisM", 1, 1), ("GGsumM", 2, 2), ("PesoElMF", 3, 5), ("OreMF", 6, 8), ("PesoFrM", 9, 9), ("AccMesePre", 11, 11), ("AccMesePost", 13, 13)): self.nome(n, z(a, b))
        r += 13
        testa(c0, r, "Prezzi in uso per mese e fascia (€/kWh)", True); r += 1
        for i, t in enumerate(["Mese", "Acq. F1", "Acq. F2", "Acq. F3", "Imm. F1", "Imm. F2", "Imm. F3"]): testa(c0 + i, r, t)
        r += 1
        for i in range(12):
            w.cell(r + i, c0, i + 1).font = font(size=9)
            for k, (me, f3) in enumerate((("PrezzoAcqMese", "PrezzoAcqF"), ("PrezzoCesMese", "PrezzoCesF"))):
                for j in range(3):
                    a = self.ind(me, i, j); x = w.cell(r + i, c0 + 1 + k * 3 + j, f"=IF(ISNUMBER({a}),{a},N({self.ind(f3, 0, j)}))"); x.font = font(size=9); x.number_format = "0.0000"
        self.nome("PrezzoAcqMF", f"auto!${L(1)}${r}:${L(3)}${r+11}"); self.nome("PrezzoCesMF", f"auto!${L(4)}${r}:${L(6)}${r+11}")
        r += 13
        testa(c0, r, "Profili in uso: feriale, sabato, festivo (calore: quota del giorno)", True); r += 1
        for i, t in enumerate(["Ora"] + [f"{a} {b}" for a in ("Calore", "Freddo", "Elettr.") for b in ("fer", "sab", "fes")]): testa(c0 + i, r, t)
        r += 1
        for i in range(24):
            w.cell(r + i, c0, i).font = font(size=9)
            for k, (p, cat) in enumerate((("Prof_termico", "CatTermico"), ("Prof_frigo", "CatFrigo"), ("Prof_elettrico", "CatElettrico"))):
                for j in range(3):
                    cc = f"(MATCH({cat},ElencoCategorie,0)-1)*3+{j+1}"
                    f = f"INDEX({p},{i+1},{cc})"
                    if k == 0: f = f"IF(SUM(INDEX({p},0,{cc}))>0,{f}/SUM(INDEX({p},0,{cc})),1/24)"
                    x = w.cell(r + i, c0 + 1 + k * 3 + j, "=" + f); x.font = font(size=9); x.number_format = "0.0000"
        for k, n in enumerate(("ProfThUso", "ProfFrUso", "ProfElUso")): self.nome(n, f"auto!${L(1+k*3)}${r}:${L(3+k*3)}${r+23}")
        r += 25
        testa(c0, r, "Festività in fascia F3", True); r += 1
        fe = [("Capodanno", "=DATE(Anno,1,1)"), ("Epifania", "=DATE(Anno,1,6)"), ("Lunedì di Pasqua", "=Pasqua+1"), ("Liberazione", "=DATE(Anno,4,25)"), ("Lavoro", "=DATE(Anno,5,1)"),
              ("Repubblica", "=DATE(Anno,6,2)"), ("Ferragosto", "=DATE(Anno,8,15)"), ("Ognissanti", "=DATE(Anno,11,1)"), ("Immacolata", "=DATE(Anno,12,8)"), ("Natale", "=DATE(Anno,12,25)"),
              ("Santo Stefano", "=DATE(Anno,12,26)"), ("Altra", '=IF(ISNUMBER(FestaExtra),FestaExtra,DATE(Anno,1,1))')]
        for i, (t, f) in enumerate(fe):
            w.cell(r + i, c0, t).font = font(size=9); x = w.cell(r + i, c0 + 1, f); x.font = font(size=9); x.number_format = "dd/mm/yyyy"
        self.nome("Festivita", f"auto!${L(1)}${r}:${L(1)}${r+11}")
        r += 13
        testa(c0, r, "Flussi di cassa (€): anno 0 = investimento; revisioni nell'anno in cui cadono", True); r += 1
        h = ["Anno", "Attivo", "Quota di vita", "Revisioni"]
        for t in ("Base", "Prudente", "Favorevole", "A scelta"): h += [f"{t}: flusso", f"{t}: attualizzato", f"{t}: cumulato", f"{t}: rientro"]
        h += ["Base: cumulato semplice", "Rientro semplice", "Energia attualizzata (MWh)"]
        w.row_dimensions[r].height = 38
        for i, t in enumerate(h): testa(c0 + i, r, t); w.column_dimensions[LC(c0 + i)].width = 12
        r += 1; a = r
        for i in range(31):
            q = r + i; y = f"${L(0)}{q}"; y1 = f"({y}-1)"
            if i == 0: v = [0, 1, 0, 0]
            else:
                v = [i, f"=IF({y}<=Durata,1,0)", f"={L(1)}{q}*MAX(0,MIN(1,AnniVita-{y1}))",
                     f"=IF(OR({L(1)}{q}=0,OreRev<=0),0,MAX(0,INT((MIN({y},AnniVita)*TotOre-0.001)/OreRev))-MAX(0,INT((MIN({y1},AnniVita)*TotOre-0.001)/OreRev)))"]
            for k, s in enumerate(("", "2", "3", "4")):
                c = 4 + 4 * k; F, AT, CU = L(c), L(c + 1), L(c + 2)
                if i == 0: v += ["=-InvTot", f"={F}{q}", f"={AT}{q}", '=""']
                else:
                    v += [f"=${L(2)}{q}*(S_el*(1+CrescEl{s})^{y1}+S_gas*(1+CrescGas{s})^{y1}+S_om*(1+CrescOM)^{y1}+IF({y}<=AnniTEE,S_tee,0))-${L(3)}{q}*CostoRev*(1+CrescOM)^{y1}",
                          f"={F}{q}/(1+Tasso{s})^{y}", f"={CU}{q-1}+{AT}{q}", f'=IF(AND({CU}{q-1}<0,{CU}{q}>=0),{L(0)}{q-1}-{CU}{q-1}/({CU}{q}-{CU}{q-1}),"")']
            CS = L(20)
            if i == 0: v += [f"={L(4)}{q}", '=""', 0]
            else: v += [f"={CS}{q-1}+{L(4)}{q}", f'=IF(AND({CS}{q-1}<0,{CS}{q}>=0),{L(0)}{q-1}-{CS}{q-1}/({CS}{q}-{CS}{q-1}),"")', f"=${L(2)}{q}*TotEel/1000/(1+Tasso)^{y}"]
            for j, x in enumerate(v): k = w.cell(q, c0 + j, x); k.font = font(size=9); k.number_format = "0" if j == 0 else "0.00" if j in (2, 7, 11, 15, 19, 21) else "#,##0"
        zz = lambda i: f"auto!${L(i)}${a}:${L(i)}${a+30}"
        for n, i in [("FlAnno", 0), ("FlQuota", 2), ("FlRev", 3), ("CumSempl", 20), ("RientroS", 21), ("EnAtt", 22)]: self.nome(n, zz(i))
        for k in range(4):
            for j, n in enumerate(("Flusso", "FlAtt", "FlCum", "Rientro")): self.nome(f"{n}{k+1}", zz(4 + 4 * k + j))
        self.mappa["auto"]["flussi"] = f"{L(0)}{a}:{L(22)}{a+30}"
        r += 33
        testa(c0, r, "Modelli che passano il filtro", True); r += 1
        for i, t in enumerate(["Filtro", "Progressivo", "Nome"]): testa(c0 + i, r, t)
        r += 1; n = 320; rm = self.pos["ElencoModelli"][0]
        cm = {k: LC(self.pos[k][1]) for k in ("ElencoModelli", "DB_marca", "DB_tec", "DB_kWe")}
        for i in range(n):
            q = r + i; x = rm + i; D = lambda k: f"Dati!${cm[k]}${x}"
            w.cell(q, c0, f'=IF(AND({D("ElencoModelli")}<>"",OR(FiltroMarca="(tutte)",FiltroMarca="",{D("DB_marca")}=FiltroMarca),OR(FiltroTec="(tutte)",FiltroTec="",{D("DB_tec")}=FiltroTec),'
                          f'OR(NOT(ISNUMBER(FiltroKWmin)),{D("DB_kWe")}>=FiltroKWmin),OR(NOT(ISNUMBER(FiltroKWmax)),{D("DB_kWe")}<=FiltroKWmax),OR(FiltroCerca="",ISNUMBER(SEARCH(FiltroCerca,{D("ElencoModelli")})))),1,0)')
            w.cell(q, c0 + 1, f"={L(0)}{q}" if i == 0 else f"={L(1)}{q-1}+{L(0)}{q}")
            w.cell(q, c0 + 2, f'=IF({i+1}>NFiltrati,"",INDEX(ElencoModelli,MATCH({i+1},${L(1)}${r}:${L(1)}${r+n-1},0)))')
            for j in range(3): w.cell(q, c0 + j).font = font(size=9)
        self.nome("NFiltrati", f"auto!${L(1)}${r+n-1}")
        self.nome("ListaFiltrata", f"auto!${L(2)}${r}:${L(2)}${r+n-1}")
        self.nome("ElencoFiltrato", f"auto!${L(2)}${r}:INDEX(auto!${L(2)}${r}:${L(2)}${r+n-1},MAX(1,auto!${L(1)}${r+n-1}))")
        w.print_area = "A1:AE475"; w.page_setup.orientation = "landscape"; w.page_setup.paperSize = 9; w.page_setup.fitToWidth = 1; w.page_setup.fitToHeight = 0
        w.sheet_properties.pageSetUpPr.fitToPage = True
        w.oddFooter.left.text = CITA; w.oddFooter.right.text = "&P/&N"

    # ================================================================== Guida
    def guida(self):
        w = self.G
        w.column_dimensions["A"].width = 4; w.column_dimensions["B"].width = 120; w.sheet_view.showGridLines = False
        w["A1"] = CITA; w["A1"].font = font(size=8, italic=True, color="7F7F7F")
        w["A2"] = "Guida"; w["A2"].font = font(size=14, bold=True)
        mod = [f"{k}: {v}" for k, v in GUIDA_MODIFICHE]
        blocchi = [
            ("Come si usa", ["1. Nel foglio Dati compilare le celle gialle. La colonna Stato dice che cosa manca e che cosa è da verificare.",
                             "2. Se il file è aperto in Visualizzazione protetta, premere «Abilita modifica»: le formule si calcolano.",
                             "3. Nel foglio Piano leggere risultati e grafici. Le celle sono nelle stesse posizioni del foglio originale; i vecchi ingressi sono collegamenti a Dati.",
                             "4. Il foglio orario mostra i carichi delle 8.760 ore. Il foglio auto contiene le tabelle di supporto e la catena di calcolo.",
                             "Il caso d'esempio è inventato: consumi, prezzi e risultati non descrivono nessun edificio vero."]),
            ("Colori", ["Giallo = valore da scrivere; arancione = valore da verificare; grigio = campo previsto o scheda superata."]),
            ("Che cosa calcola", ["Simulazione ora per ora: carichi, regime, carico del cogeneratore, calore utile e dissipato, assorbitore, accumulo, caldaie, scambi con la rete.",
                                  "Rendimenti interpolati tra 50, 75 e 100 % del carico; sotto il minimo tecnico la macchina è spenta, o resta al minimo in inseguimento elettrico se così scelto.",
                                  "Il fermo di manutenzione è un blocco di ore consecutive in cui la macchina è spenta.",
                                  "Quota CHP e PES secondo il DM 4/8/2011 e il Reg. (UE) 2015/2402; certificati bianchi secondo il DM 5/9/2011.",
                                  "Bilancio in migliaia di euro; se l'IVA non è detraibile è compresa in tutte le voci.",
                                  "Nella riga del risparmio il segno meno vuol dire che si spende meno, come nel foglio originale."]),
            ("Differenze rispetto al foglio originale", mod),
            ("Parti in attesa di decisione", ["Dimensionamento su più taglie, sensibilità, controlli, consuntivo: un foglio in più oppure la zona sotto la riga 213 di Piano.",
                                             "Scheda 21bis (Piano A50:M78): superata, lasciata in grigio nella stessa posizione.",
                                             "Database dei modelli: qui ci sono solo taglie generiche; se ne possono aggiungere nel gruppo 16 di Dati."]),
            ("Limiti", ["Valutazione preliminare, sperimentale: non sostituisce il progetto né la verifica degli atti.",
                        "Le voci in arancione vanno controllate sulla fonte prima di usare i risultati.",
                        "Vale per il gas naturale. L'energia frigorifera e il recupero a bassa temperatura sono stime."]),
            ("Fonti", ["Rendimenti e fattori di rete: Reg. delegato (UE) 2015/2402, modificato dal Reg. 2023/2104; DM 4/8/2011; DM 5/9/2011.",
                       "Accise: D.Lgs. 504/1995. IVA: DPR 633/1972. Verifica dei testi: 13/11/2026.",
                       "Emissioni: ISPRA, Rapporto 430/2026.", "Modelli generici: EPA, Catalog of CHP Technologies; Danish Energy Agency. Valori indicativi."]),
        ]
        r = 4
        for t, righe in blocchi:
            w.cell(r, 1, t).font = font(bold=True); r += 1
            for x in righe:
                c = w.cell(r, 2, x); c.font = font(); c.alignment = Alignment(wrap_text=True, vertical="top")
                w.row_dimensions[r].height = 12.75 * (1 + len(x) // 118); r += 1
            r += 1
        w.print_area = f"A1:B{r}"; w.page_setup.paperSize = 9; w.page_setup.fitToWidth = 1; w.page_setup.fitToHeight = 0; w.sheet_properties.pageSetUpPr.fitToPage = True
        w.oddFooter.left.text = CITA; w.oddFooter.right.text = "&P/&N"

    def costruisci(self):
        # le celle di Dati servono a tutti: prima Dati, poi gli altri
        self.prepara_stili(); self.dati(); self.piano(); self.grafici(); self.auto(); self.guida()
        w = self.D
        c = NC("AJ")
        # elenco delle modalità: accanto al regime personalizzato, in colonne libere
        r = self.pos["MatricePers"][0]
        w.cell(r - 1, 8, "Modalità possibili").font = font(size=9, bold=True)
        for i, t in enumerate(self.def_["elenchi"]["ElencoModalita"]): w.cell(r + i, 8, t).font = font(size=9)
        self.nome("ElencoModalita", f"Dati!$H${r}:$H${r+5}")
        p = self.wb.properties
        p.creator = p.lastModifiedBy = "EuGEnio – eugenio.statocritico.it"; p.title = "Piano CHP – calcolo di un cogeneratore in autoconsumo"; p.description = CITA
        self.wb.active = 0
        self.wb.calculation.fullCalcOnLoad = True; self.wb.calculation.iterate = False
        for w in self.wb.worksheets:
            for z in (w.oddHeader, w.oddFooter):
                for k in (z.left, z.center, z.right): k.font = "Arial,Regular"; k.size = 9
        return self.wb


COMMENTI = {
    "E23": "prezzo del gas per le caldaie, senza accise e IVA (il calcolo le aggiunge)", "E24": "costo energia elettrica prodotta, al netto di certificati e vendita",
    "F23": "prezzo dell'energia prelevata, fascia F1, senza accise e IVA", "G23": "prezzo dell'energia prelevata, fascia F2, senza accise e IVA", "H23": "prezzo dell'energia prelevata, fascia F3, senza accise e IVA",
    "A7": "regime di funzionamento (1-20; 0 = tabella personalizzata), vedi foglio auto per i dettagli", "A8": "x = mese con richiesta di freddo (foglio Dati)",
    "C9": "ore di fermo per manutenzione, mese per mese: blocco di ore consecutive", "I5": "ore/giorno medie equivalenti di funzionamento dell'assorbitore (risultato)",
    "S26": "gamma dei modelli che passano il filtro di Dati (primi 18), vedi foglio auto", "A3": "lettera del modello nella gamma potenze; «–» se non è tra i primi 18",
    "G30": "accisa sul gas per uso termico, addizionale compresa", "I30": "accisa elettrica, primi 200.000 kWh al mese", "G35": "costo della manutenzione per kWh prodotto",
    "G40": "riduzione di energia primaria secondo il DM 5/9/2011 (RISP)", "I40": "variazione di energia primaria dell'impianto reale", "E42": "costo di realizzazione, IVA compresa se non detraibile",
    "E172": "costo di catalogo del solo cogeneratore scelto", "C176": "costo di una revisione, in quota dell'investimento", "C177": "ore tra due revisioni del modello / vita utile",
    "AA2": "gas giornaliero, collegato a Dati", "AB2": "gas orario, collegato a Dati", "AM2": "curva oraria del distributore, collegata a Dati", "AX2": "elettricità dei gruppi frigo misurata, collegata a Dati",
    "V6": "bollette, collegate a Dati", "V8": "12 bollette mensili consecutive, collegate a Dati", "V25": "12 bollette mensili consecutive, collegate a Dati", "V42": "12 bollette mensili consecutive, collegate a Dati",
    "V59": "12 bollette mensili consecutive, collegate a Dati", "I185": "gli scenari si cambiano nel foglio Dati", "T4": "se non sono noti i valori orari, scegliere una distribuzione per tipo di attività",
}
GUIDA_MODIFICHE = [
    ("1", "il calore dissipato non è più sottratto due volte (L23, G44, I44)"), ("2", "l'assorbitore è simulato ora per ora sul solo calore in eccesso (M10:M21)"),
    ("3", "tempo di ritorno «non rientra» se il progetto perde (G42)"), ("4", "regime 16: inseguimento termico in F1 e F2 (auto H408:I419)"),
    ("5", "tolto il riferimento circolare: il carico % (BE) decide le potenze (AV, AW, BB)"), ("6", "gas calcolato diviso per il rendimento delle caldaie (W10:W22)"),
    ("7", "IVA e accisa ridotte solo sul gas che produce elettricità (E37)"), ("8", "manutenzione sull'energia davvero prodotta (I35)"), ("9", "revisione straordinaria attualizzata (J191:N211)"),
    ("10", "la colonna nascosta K è il flusso base non attualizzato, fuori dal grafico"), ("11", "tolto lo scambio sul posto (H25, G34, G37)"), ("12", "rendimenti interpolati e minimo tecnico (AV, AW, BB, BE)"),
    ("13", "carico elettrico ricostruito tarato sulle bollette di ogni mese e fascia (AO)"), ("14", "anno a scelta, festività e anni bisestili (Y, AF:AL)"), ("15", "testi dei grafici indipendenti dalla lingua"), ("16", "etichette in k€"),
    ("17", "residuo e carico % (BD, BE) erano sfasati di un'ora dalla riga 368 in poi"), ("18", "il costo dopo l'intervento (E143) dimenticava manutenzione, olio e ventilatori"),
    ("19", "nel grafico «orario» il calore partiva dalla quinta ora: ora le tre curve sono allineate"),
]


# ====================================================================== salvataggio e ricalcolo
def ricalcola(path, timeout=900):
    """Ricalcola una COPIA con LibreOffice e riporta nel file solo i valori delle formule. Restituisce (n. formule, errori)."""
    with tempfile.TemporaryDirectory() as t:
        src = os.path.join(t, "in.xlsx"); shutil.copy(path, src); out = os.path.join(t, "out"); os.makedirs(out)
        subprocess.run(["soffice", f"-env:UserInstallation=file://{t}/prof", "--headless", "--calc", "--convert-to", "xlsx:Calc MS Excel 2007 XML", "--outdir", out, src],
                       check=True, capture_output=True, timeout=timeout)
        val = load_workbook(os.path.join(out, "in.xlsx"), data_only=True, read_only=True)
        valori = {}
        for ws in val.worksheets:
            if ws.title in ("Dati", "Piano", "auto", "Guida"): valori[ws.title] = [list(x) for x in ws.iter_rows(values_only=True)]
    return travasa(path, valori)


def travasa(path, valori):
    z = zipfile.ZipFile(path); tmp = path + ".tmp"
    libro = z.read("xl/workbook.xml").decode(); rel = z.read("xl/_rels/workbook.xml.rels").decode()
    rid = {m.group(2): m.group(1) for m in re.finditer(r'<sheet [^>]*?name="([^"]+)"[^>]*?r:id="([^"]+)"', libro)}
    dest = {}
    for m in re.finditer(r"<Relationship [^>]*>", rel):
        i = re.search(r'Id="([^"]+)"', m.group(0)).group(1); t = re.search(r'Target="([^"]+)"', m.group(0)).group(1)
        if i in rid: dest[t.lstrip("/") if t.startswith("/") else "xl/" + t] = rid[i]
    n = 0; errori = []
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as o:
        for it in z.infolist():
            b = z.read(it.filename); foglio = dest.get(it.filename)
            if foglio in valori:
                V = valori[foglio]

                def sost(m):
                    nonlocal n
                    n += 1
                    a, attr, f = m.group(1), m.group(2), m.group(3)
                    q = re.match(r"([A-Z]+)(\d+)", a); r, c = int(q.group(2)) - 1, NC(q.group(1)) - 1
                    v = V[r][c] if r < len(V) and c < len(V[r]) else None
                    attr = re.sub(r' t="[^"]*"', "", attr)
                    if v is None: v = ""
                    if isinstance(v, bool): return f'<c r="{a}"{attr} t="b"><f>{f}</f><v>{int(v)}</v></c>'
                    if isinstance(v, (dt.datetime, dt.date)):
                        v = (v - dt.datetime(1899, 12, 30)).total_seconds() / 86400
                    if isinstance(v, (int, float)): return f'<c r="{a}"{attr}><f>{f}</f><v>{v:.12g}</v></c>'
                    if isinstance(v, str) and v.startswith("#"): errori.append((foglio, a, v)); return f'<c r="{a}"{attr} t="e"><f>{f}</f><v>{escape(v)}</v></c>'
                    return f'<c r="{a}"{attr} t="str"><f>{f}</f><v>{escape(v)}</v></c>'
                b = re.sub(r'<c r="([A-Z]+\d+)"([^>]*)><f>(.*?)</f><v ?/?>(?:</v>)?</c>', sost, b.decode(), flags=re.S).encode()
            o.writestr(it.filename, b)
    os.replace(tmp, path)
    return n, errori


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default="piano_CHP.xlsx"); ap.add_argument("--caso"); ap.add_argument("--vuoto", action="store_true")
    ap.add_argument("--senza-ricalcolo", action="store_true"); ap.add_argument("--mappa", action="store_true", help="riscrive mappa_celle.json")
    a = ap.parse_args()
    caso = json.load(open(a.caso, encoding="utf-8")) if a.caso else caso_sintetico()
    p = Piano(caso, a.vuoto); wb = p.costruisci(); wb.save(a.out)
    print("ingressi del v4 rimasti vuoti:", [x for x in p.scarti if p.wb[x.split("!")[0]][x.split("!")[1]].value is None])
    print("citazioni sotto i grafici:", p.citazioni)
    if a.mappa:
        s = json.dumps(dict(nota="Generato da costruisci_piano.py --mappa. dati: indirizzo di ogni ingresso nel foglio Dati; piano: celle del foglio originale cambiate, con il motivo e gli ingressi collegati; auto: risultati con nome.", **p.mappa), ensure_ascii=False, indent=0)
        open(os.path.join(QUI, "mappa_celle.json"), "w", encoding="utf-8").write(re.sub(r"\n(?=[^\"}]|\"(?:cella|zona|tipo|attivo|motivo|dati)\":)", "", s) + "\n")
    if not a.senza_ricalcolo:
        n, err = ricalcola(a.out); print("formule:", n, "errori:", len(err), err[:20])
    print("peso MB:", round(os.path.getsize(a.out) / 1e6, 2))


if __name__ == "__main__":
    main()
