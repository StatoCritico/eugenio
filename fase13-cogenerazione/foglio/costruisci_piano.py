#!/usr/bin/env python3
"""costruisci_piano.py – genera il foglio CHP_autoconsumo.xlsx.

Il file nasce da zero: disposizione e stili da disposizione_v4.json, ingressi da campi.json, formule da calcolo.py e analisi.py.
Fogli: Dati (tutti gli ingressi), Piano (il vecchio foglio, celle non spostate), orario (grafico), Analisi, auto (appoggio), Guida.

Uso:
  python3 costruisci_piano.py [--out FILE.xlsx] [--caso caso.json] [--vuoto] [--senza-ricalcolo] [--mappa] [--pubblica]
  senza --caso si usa il caso SINTETICO (ospedale inventato, seme fisso); --vuoto lascia solo i predefiniti;
  --pubblica scrive il modello del sito, mappa_celle.json e il blocco «excel» di campi.json (copiato in sito/dati/chp).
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
import analisi as N  # noqa: E402
import calcolo as K  # noqa: E402

SITO = os.path.normpath(os.path.join(QUI, "..", "..", "fase5-sito", "sito"))

CITA = "Fonte: EuGEnio – eugenio.statocritico.it"
MESI = "gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre".split()
GIALLO, ARANCIO, GRIGIO, TITOLO, TESTATA = "FFF2CC", "F8CBAD", "EDEDED", "1F4E78", "D9E1F2"
SOTTILE = Side(style="thin", color="BFBFBF")
BORDO = Border(left=SOTTILE, right=SOTTILE, top=SOTTILE, bottom=SOTTILE)
RIEMPI = {c: PatternFill("solid", fgColor=c) for c in (GIALLO, ARANCIO, GRIGIO, TITOLO, TESTATA)}
FORMATI = {"percentuale": "0.0###%", "intero": "0", "data": "dd/mm/yyyy", "testo": "General", "elenco": "General", "si_no": "General"}


def modelli_pubblici():
    """Modelli con i dati delle schede dei costruttori (senza costi), da sito/dati/chp/modelli.json; vuoto se il file non c'è."""
    try:
        with open(os.path.join(SITO, "dati", "chp", "modelli.json"), encoding="utf-8") as f: d = json.load(f)
    except FileNotFoundError: return []
    fonti = {x["id"]: x for x in d["fonti"]}; et = dict(el50="el. 50 %", el75="el. 75 %", el100="el. 100 %", th50="term. 50 %", th75="term. 75 %", th100="term. 100 %", min="minimo", orerev="revisioni")
    out = []
    for m in d["modelli"]:
        x = fonti[m["fonte"]]; st = [et.get(k, k) for k in m.get("stimato", []) + ([] if m["orerev"] else ["orerev"])]
        out.append([m["nome"], m["kWe"], m["el50"], m["el75"], m["el100"], m["th50"], m["th75"], m["th100"], m["min"], None, None, m["orerev"] or 40000, m["marca"], m["tecnologia"],
                    f'{x["titolo"]}, {x["indirizzo"]}' + (f"; stimati: {', '.join(st)}" if st else "")])
    return out


def leggi_json(nome):
    with open(os.path.join(QUI, nome), encoding="utf-8") as f:
        return json.load(f)


def font(**k):
    k.setdefault("name", "Arial"); k.setdefault("size", 10)
    return Font(**k)


def formato(tipo, unita, id_=""):
    if tipo != "numero": return FORMATI[tipo]
    if unita in ("€/kWh", "€/Sm³", "kg CO₂/kWh", "–", "MWh/Sm³") or "tep/" in unita: return "0.0#####"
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
    q = (el * (0.31 + 0.05 * giorno) + rng.normal(0, 5, 8760)).clip(0).round(1)
    pasquetta = dt.date(2025, 4, 21)
    fest = {(1, 1), (1, 6), (4, 25), (5, 1), (6, 2), (8, 15), (11, 1), (12, 8), (12, 25), (12, 26)}
    fs = np.array([d.weekday() == 6 or (d.month, d.day) in fest or d == pasquetta for d in date])[gg]
    fascia = np.where(fs | (h < 7) | (h >= 23), 3, np.where(dow == 5, 2, np.where((h >= 8) & (h < 19), 1, 2)))
    mh = mese[gg]
    el_mf = [[float(round(el[(mh == m) & (fascia == f)].sum() * (1 + rng.uniform(-0.01, 0.01)), -1)) for f in (1, 2, 3)] for m in range(1, 13)]
    freddo = [0, 0, 0, 0, 60000, 150000, 210000, 195000, 90000, 0, 0, 0]
    elv = el.tolist()
    for k in (1210, 1211, 4977): elv[k] = None           # tre ore senza misura, per provare la ricostruzione
    return dict(
        campi=dict(NomeProgetto="Caso d'esempio inventato: ospedale in zona E", Comune="(inventato)", Anno=anno, PotCaldaie=6000, ModelloScelto="generico 633 kWe (indicativo)",
                   PGcald=0.55, PGchp=0.55, PotAss=0, MetodoInvest="importo a mano", InvestOverride=950000, ManutOverride=16, CostoOfficina=5000),
        tabelle=dict(GasFattM=[[x] for x in gas_m], ElFattMF=el_mf, FrigoMese=[[x] for x in freddo],
                     FermoOre=[[x] for x in (12, 12, 48, 12, 12, 24, 12, 12, 48, 12, 12, 24)], FermoGiorno=[[x] for x in (8, 5, 12, 2, 6, 10, 7, 11, 15, 13, 5, 9)],
                     PrezzoAcqF=[[0.17, 0.16, 0.14]], PrezzoCesF=[[0.07, 0.06, 0.05]]),
        serie=dict(GasGiorno=gas.tolist(), GradiGiorno=gradi.tolist(), ElMis=elv, ReattivaMis=q.tolist()))


# ====================================================================== costruzione
class Piano:
    def __init__(self, caso, vuoto=False):
        self.def_ = leggi_json("campi.json")
        self.disp = leggi_json("disposizione_v4.json")
        self.caso = {"campi": {}, "tabelle": {}, "serie": {}} if vuoto else caso
        self.pos = {}           # id -> (riga, colonna, righe, colonne) in Dati
        self.f = sys.modules[__name__]
        t = next(t for t in self.def_["tabelle"] if t["id"] == "modelli")
        base = [x for x in self.caso.get("modelli") or t["righe_predefinite"] + modelli_pubblici() if x and x[0]]
        if len(base) > t["righe"] - 1: raise ValueError(f"troppi modelli: {len(base)}")
        self.modelli = [[None] * 15] + base          # la prima riga è per il modello scritto a mano
        self.wb = Workbook()
        self.D = self.wb.active; self.D.title = "Dati"
        self.P = self.wb.create_sheet("Piano")
        self.O = self.wb.create_chartsheet("orario")
        self.N = self.wb.create_sheet("Analisi")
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

    # --- formule usate in più punti
    @staticmethod
    def accisa(x): return f"=IF({x}<=1200000,AccEl1*MIN({x},200000)+AccEl2*MAX(0,{x}-200000),AccEl1*200000+AccElFisso)*kEl"

    @staticmethod
    def flusso(y, quota, rev, s):
        """Flusso di cassa dell'anno y, scenario s, già al netto della rata del finanziamento."""
        y1 = f"({y}-1)"
        return (f"={quota}*(S_el*(1+CrescEl{s})^{y1}+S_gas*(1+CrescGas{s})^{y1}+S_om*(1+CrescOM)^{y1}+IF({y}<=AnniTEE,S_tee,0)-IF(AnnoEsercizio+{y1}>=AnnoCO2,CO2anno,0))"
                f"-{rev}*CostoRev*(1+CrescOM)^{y1}+IF(AND({y}<=10,{y}<=Durata),DetrAnno,0)-IF({y}<=N(FinAnni),Rata,0)")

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
        for t in ("Si scrive solo nelle celle gialle; arancione = valore da verificare; grigio = calcolato solo dalla pagina di EuGEnio. Piano e Analisi si aggiornano da soli.",
                  "I pulsanti + e – a sinistra aprono e chiudono i gruppi. Un collegamento dell'indice non apre un gruppo chiuso: aprirlo con il +.",
                  "I prezzi dell'energia non hanno un valore proposto: li scrive chi fa lo studio, oppure si ricavano dai dati GME incollati nei gruppi 20 e 21. Le percentuali si scrivono come 95 %."):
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
        w.print_area = f"A1:P{self.r_stampa},A{self.r_17[0]}:P{self.r_17[1]}"
        w.page_setup.orientation = "landscape"; w.page_setup.paperSize = 9; w.page_setup.fitToWidth = 1; w.page_setup.fitToHeight = 0
        w.sheet_properties.pageSetUpPr.fitToPage = True
        w.print_title_rows = "1:3"
        w.oddFooter.left.text = CITA; w.oddFooter.right.text = "&P/&N"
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
        if gr.get("serie") == "ore": self.r_serie = r
        if n == 17: self.r_17 = [r, r]
        r += 1; ini = r
        campi = [c for c in self.def_["campi"] if c["gruppo"] == n and c["attivo"]]
        for c in campi:
            self.voce(c, r); r += 1
        for t in [t for t in self.def_["tabelle"] if t["gruppo"] == n]:
            r = self.tabella(t, r + 1)
        serie = [s for s in self.def_["serie"] if s["gruppo"] == n and s["attivo"]]
        if n == 7: r = self.medie_gme(r + 1)
        if n == 19: r = self.controllo(r + 1)
        if serie: r = self.serie(serie, r, gr["serie"] == "giorni")
        if not serie: r += 1       # riga libera a fine gruppo
        fine = r - 1
        for i in range(ini, fine + 1):
            w.row_dimensions[i].outlineLevel = 1
            if not gr["aperto"]: w.row_dimensions[i].hidden = True
        if not serie:
            cont = f'=IF(COUNTIF(F{ini}:F{fine},"MANCA")>0,COUNTIF(F{ini}:F{fine},"MANCA")&" da compilare; ","")&COUNTIF(F{ini}:F{fine},"da verificare")&" da verificare"'
            if n == 17: cont = '=Correzioni&" accese su 3"'
            if n == 19: cont = "solo nella pagina"
        else:
            corti = dict(GasGiorno="gas", GradiGiorno="gradi giorno", PrezzoGasGiorno="prezzi gas", ElMis="elettricità", PrezzoZonaleOra="prezzi zonali")
            cont = "=" + '&"; "&'.join(f'COUNT({self.ind(s["id"],foglio=False)}:{self.ind(s["id"],s["righe"]-1,foglio=False)})&" {corti[s["id"]]}"' for s in serie if s["id"] in corti)
        w.cell(r_tit, 6, cont)
        k = w.cell(r_ind, 2, f'{n}. {gr["titolo"]}'); k.hyperlink = f"#Dati!A{r_tit}"; k.font = font(color="0563C1", underline="single")
        w.cell(r_ind, 3, f"=F{r_tit}").font = font(size=9)
        if n <= 13: self.r_stampa = fine
        if n in (17, 18): self.r_17[1] = fine
        return r

    def nota(self, r, t):
        """Nota in L:P, a capo se è lunga (in colonna una cella sola non basta, anche in stampa)."""
        w = self.D; n = -(-len(t) // 92)
        if n < 2: return
        w.merge_cells(f"L{r}:P{r}"); w.cell(r, 12).alignment = Alignment(wrap_text=True, vertical="center")
        for i in range(1, 8): x = w.cell(r, i); al = copy(x.alignment); al.vertical = "center"; x.alignment = al
        w.row_dimensions[r].height = max(w.row_dimensions[r].height or 0, 12 * n + 1)

    def medie_gme(self, r):
        """Medie dei prezzi GME incollati dall'utente e prezzi in uso: righe calcolate, non si scrivono."""
        w = self.D

        def riga(r, et, celle, u, nota="", stato=None, fmt="0.00", nome=None):
            w.cell(r, 2, et).font = font()
            for j, v in enumerate(celle): x = w.cell(r, 3 + j, v); x.font = font(); x.number_format = fmt; x.border = BORDO; x.alignment = Alignment(horizontal="right")
            self.nome(nome, f"Dati!$C${r}:${LC(2+len(celle))}${r}" if len(celle) > 1 else f"Dati!$C${r}")
            if stato: w.cell(r, 6, stato).font = font(size=9, bold=True)
            w.cell(r, 7, u).font = font(size=9); w.cell(r, 12, nota).font = font(size=9)
            return r + 1

        def testa(r, t):
            for i in range(1, 17): w.cell(r, i).fill = RIEMPI[TESTATA]
            w.cell(r, 2, t).font = font(bold=True); w.cell(r, 7, "Unità").font = font(size=9, bold=True)
            return r + 1
        AK, BG, PZ = K.col("AK"), K.col("BG"), "PrezzoZonaleOra"; F = (1, 2, 3)
        r = testa(r, "Energia immessa: medie dei dati GME e prezzo in uso (calcolati)")
        for j in F: x = w.cell(r, 2 + j, f"F{j}"); x.font = font(size=9, bold=True); x.alignment = Alignment(horizontal="center")
        r = riga(r + 1, "Ore con il prezzo", [f"=SUMPRODUCT(({AK}={j})*({BG}=1)*ISNUMBER({PZ}))" for j in F], "h", fmt="#,##0", nome="OreGME")
        r = riga(r, "Ore mancanti", [f"=COUNTIFS({AK},{j},{BG},1)-INDEX(OreGME,1,{j})" for j in F], "h", "La media usa solo le ore presenti", fmt="#,##0", nome="OreGMEmanc",
                 stato='=IF(OriginePrezzoImm="a mano","non usate",IF(SUM(OreGME)=0,"MANCANO I DATI GME",IF(SUM(OreGMEmanc)>0,"mancano "&SUM(OreGMEmanc)&" ore","complete")))')
        r = riga(r, "Media aritmetica del prezzo zonale", [f'=IF(INDEX(OreGME,1,{j})=0,"nessun dato",AVERAGEIFS({PZ},{AK},{j},{BG},1))' for j in F], "€/MWh", nome="MediaZonale")
        a = lambda j: self.ind("PrezzoCesF", 0, j - 1, foglio=False)
        r = riga(r, "Prezzo dell'immessa in uso", [f'=IF(AND(OriginePrezzoImm="medie dei dati GME",ISNUMBER(INDEX(MediaZonale,1,{j}))),(N(INDEX(MediaZonale,1,{j}))-N(CostoVendita))/1000,IF(ISNUMBER({a(j)}),{a(j)},"manca"))' for j in F],
                 "€/kWh", "Alimenta F24:H24 di Piano. Senza dati GME vale il prezzo scritto a mano", fmt="0.0000", nome="PrezzoCesUso")
        r = testa(r + 1, "Gas: media dei dati GME e prezzo in uso (calcolati)"); vg = "INDEX(PrezzoGasGiorno,1):INDEX(PrezzoGasGiorno,OreAnno/24)"
        r = riga(r, "Giorni con il prezzo", [f"=COUNT({vg})"], "giorni", fmt="0", nome="GiorniGME",
                 stato='=IF(OriginePrezzoGas="a mano","non usati",IF(GiorniGME=0,"MANCANO I DATI GME",IF(GiorniGME<OreAnno/24,"mancano "&(OreAnno/24-GiorniGME)&" giorni","completi")))')
        r = riga(r, "Media aritmetica dell'anno", [f'=IF(GiorniGME=0,"nessun dato",AVERAGE({vg}))'], "€/MWh", "sul potere calorifico superiore", nome="MediaGas")
        for et, i in (("caldaie", "PGcald"), ("cogeneratore", "PGchp")):
            r = riga(r, f"Prezzo del gas in uso, {et}", [f'=IF(AND(OriginePrezzoGas="medie dei dati GME",ISNUMBER(MediaGas)),N(MediaGas)*PCSgas+N(GasSpread),N({i}))'], "€/Sm³", "senza accise e IVA", fmt="0.0000", nome=i + "Uso")
        return r

    def controllo(self, r):
        """Risultati scritti dalla pagina di EuGEnio, accanto a quelli del foglio."""
        w = self.D
        for i in range(1, 17): w.cell(r, i).fill = RIEMPI[TESTATA]
        w.cell(r, 2, "Controllo: risultati della pagina e del foglio").font = font(bold=True)
        w.cell(r, 12, "Vuoto se il file non è stato compilato dalla pagina. Se cambia un ingresso, la colonna della pagina resta ferma").font = font(size=9); r += 1
        for c, t in ((3, "Pagina"), (4, "Unità"), (5, "Foglio"), (6, "Confronto")): x = w.cell(r, c, t); x.font = font(size=9, bold=True); x.alignment = Alignment(horizontal="center")
        r += 1; self.excel_controllo = []
        for id_, et, u, nome, perc, fmt in CONTROLLO:
            x = w.cell(r, 3); self.stile_ingresso(x, "ipotesi", False, fmt); w.cell(r, 2, et).font = font(); w.cell(r, 4, u).font = font(size=9); w.cell(r, 1, id_).font = font(size=8, color="7F7F7F")
            if nome:
                y = w.cell(r, 5, f"={nome}"); y.number_format = fmt; y.font = font(size=9); y.alignment = Alignment(horizontal="right", shrink_to_fit=True)
                w.cell(r, 6, f'=IF(ISBLANK(C{r}),"",IF(AND(ISNUMBER(C{r}),ISNUMBER(E{r})),IF(ABS(C{r}-E{r})<=0.0001*MAX(ABS(C{r}),ABS(E{r}),0.01),"uguale","DIVERSO"),IF(C{r}=E{r},"uguale","DIVERSO")))').font = font(size=9)
            self.nome(id_, f"Dati!$C${r}"); self.excel_controllo.append(dict(id=id_, nome=et, unita=u, percorso=perc, tipo="numero" if perc else "testo", cella=f"C{r}")); r += 1
        return r

    def voce(self, c, r):
        w = self.D; id_ = c["id"]; self.pos[id_] = (r, 3, 1, 1)
        w.cell(r, 1, id_).font = font(size=8, color="7F7F7F")
        w.cell(r, 2, c["etichetta"]).font = font(color="000000" if c["attivo"] else "7F7F7F")
        v = self.caso["campi"].get(id_, c["predefinito"])
        fmt = formato(c["tipo"], c["unita"], id_)
        k = w.cell(r, 3, v); self.stile_ingresso(k, c["stato"], not c.get("solo_pagina"), fmt)
        if c["tipo"] in ("testo", "elenco"): k.alignment = Alignment(horizontal="left", wrap_text=isinstance(v, str) and len(v) > 27)
        if isinstance(v, str) and len(v) > 27: w.row_dimensions[r].height = 12.75 * (1 + len(v) // 27)
        w.cell(r, 4, c["unita"]).font = font(size=9)
        e = w.cell(r, 5, c["predefinito"]); e.font = font(size=9, color="7F7F7F"); e.number_format = fmt; e.alignment = Alignment(horizontal="right", shrink_to_fit=True)
        x = f"C{r}"
        if c.get("solo_pagina"): st = "solo pagina"
        elif id_ in ("InvestOverride", "ManutOverride"): st = f'=IF(ISBLANK({x}),IF({"Investimento" if id_[0] == "I" else "Manut"}<=0,"MANCA","facoltativo"),"inserito")'
        else:
            pieno = '"inserito"' if c["predefinito"] is None else f'IF({x}=E{r},"{"da verificare" if c["stato"]=="da verificare" else "predefinito"}","inserito")'
            st = f'=IF(ISBLANK({x}),"{"MANCA" if c["obbligatorio"] else "facoltativo"}",{pieno})'
        w.cell(r, 6, st).font = font(size=9); w.cell(r, 4).alignment = w.cell(r, 6).alignment = Alignment(horizontal="left", indent=1)
        w.cell(r, 7, c["fonte"]).font = font(size=9); w.cell(r, 12, c["nota"]).font = font(size=9)
        self.nota(r, c["nota"])
        self.convalida(x, c["tipo"], c["min"], c["max"], c["elenco"])
        if c["attivo"]:
            t = c["etichetta"] + (f" [{c['unita']}]" if c["unita"] else "")
            if c["min"] is not None or c["max"] is not None:
                p = lambda z: "" if z is None else (f"{z*100:g} %" if c["tipo"] == "percentuale" else f"{z:g}").replace(".", ",")
                t += "\nLimiti: " + (f"da {p(c['min'])} a {p(c['max'])}" if None not in (c["min"], c["max"]) else f"almeno {p(c['min'])}" if c["max"] is None else f"al massimo {p(c['max'])}")
            if c.get("cella_piano"): t += f"\nNel foglio Piano: {c['cella_piano']}"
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
        self.nota(r, t["nota"]); r_t = r; r += 1
        ir = t["intestazione_righe"]
        w.cell(r, 2, "" if ir.startswith("@") else ir)
        w.cell(r, 2).font = font(size=9, bold=True); w.cell(r, 2).alignment = Alignment(horizontal="right")
        w.row_dimensions[r].height = 38
        c0 = 3 if t["id"] != "modelli" else 2; c = c0; prova = []
        for co in t["colonne"]:
            nc = len(co["etichette"]); id_ = co["id"]
            self.pos[id_] = (r + 1, c, nr, nc)
            if t["id"] == "modelli":
                mat = [[x[c - c0]] for x in self.modelli]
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
        if t["id"] == "modelli": w.cell(r_t + 2, 1, "a mano:").font = font(size=8, color="7F7F7F"); w.cell(r_t, 12).value += ". La prima riga è libera, per un modello scritto a mano"
        return r + nr + 1

    def serie(self, serie, r, giorni):
        w = self.D
        for t in (("Incollare solo i valori. Una riga per giorno dal 1° gennaio (366 righe).",
                   "Prezzo del gas GME: dal sito mercatoelettrico.org scaricare il file annuale del mercato del gas, copiare la colonna del prezzo del giorno (€/MWh) e incollarla in PrezzoGasGiorno dal 1° gennaio.",
                   "Poi, nel gruppo 7, scegliere «medie dei dati GME» per il gas. I dati restano in questo file: chi lo passa ad altri deve rispettare le condizioni d'uso del GME.") if giorni else
                  ("Incollare solo i valori. Una riga per ora dal 1° gennaio ore 0 (8.784 righe). Il file ha sempre 24 ore al giorno: l'ora saltata a marzo si ripete, delle due ore doppie di ottobre si scrive la media.",
                   "Prezzo zonale GME: dal sito mercatoelettrico.org scaricare il file annuale dei prezzi del mercato del giorno prima, copiare la colonna della zona dell'impianto (€/MWh) e incollarla in PrezzoZonaleOra.",
                   "Poi, nel gruppo 7, scegliere «medie dei dati GME»: lì si leggono le medie F1, F2, F3 e le ore mancanti. Una cella vuota è un'ora mancante, non un prezzo zero.")):
            w.cell(r, 2, t).font = font(size=9, italic=True); r += 1
        r -= 1
        r += 1
        w.cell(r, 1, "N."); w.cell(r, 2, "Giorno" if giorni else "Data e ora (inizio)")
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
        b = w.cell(r, 2); b.font = font(size=9); b.number_format = "dd/mm/yyyy" if giorni else "dd/mm/yyyy hh:mm"; b.alignment = Alignment(horizontal="right"); sb = b._style
        c = w.cell(r, 3); self.stile_ingresso(c, "ipotesi", True, "#,##0.0##"); sc = c._style
        vals = [self.caso["serie"].get(s["id"], []) for s in serie]
        for i in range(nr):
            x = w.cell(r + i, 1, i + 1); x._style = sa
            x = w.cell(r + i, 2, f"=DATE(Anno,1,1)+A{r+i}-1" if giorni else f"=DATE(Anno,1,1)+(A{r+i}-1)/24"); x._style = sb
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
            if isinstance(v, str) and v.startswith("= "): c.data_type = "s"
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
            if a in nuove and v[0] is None or a in K.riquadro_car(): t = None
            if a in COMMENTI: t = COMMENTI[a]
            if ids: t = (t + "\n" if t else "") + "Si cambia nel foglio Dati, codice " + ", ".join(dict.fromkeys(ids))
            if t: w[a].comment = Comment(t, "EuGEnio", width=230, height=70)
        # serie di struttura: anni 0–20 e ore ci sono già nella disposizione
        co = {c: v["stile"] for c, v in d["colonne_orarie"].items()}
        ultimo_dato = {}
        # intestazioni delle colonne nuove
        w["BG1"] = "Appoggio alla simulazione oraria"; w["BG1"].font = font(bold=True)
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
        for a, (_, fmt) in K.riquadro_car().items():
            if fmt: w[a].number_format = fmt
        for a in ("I56", "I57"): w[a].font = copy(w["I54"].font)          # il vecchio stile usa un carattere di simboli
        w["C55"].alignment = Alignment(horizontal="center", shrink_to_fit=True); w["J73"].alignment = Alignment(horizontal="right")
        for r in range(10, 22): self.applica(w[f"A{r}"], d["celle"]["A15"]["s"])
        w["N42"].number_format = "0.0%"; w["N42"].font = font(); w["M42"].font = font(); w["M42"].alignment = Alignment(horizontal="right")
        w["N42"].alignment = Alignment(horizontal="right")
        # citazione in celle libere
        w.merge_cells("N1:Q2"); w["N1"] = "Fonte: EuGEnio – eugenio. statocritico.it"
        w["N1"].font = font(size=6, italic=True, color="7F7F7F"); w["N1"].alignment = Alignment(wrap_text=True, vertical="center")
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
        w["A2"] = "Tabelle di supporto, collegate a Dati. Non scrivere qui."; w["A2"].font = font(size=9, italic=True)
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
        acc = self.accisa
        sm = lambda col, cr, k: f"SUMIF(Piano!${k}${P0}:${k}${P1},{cr},Piano!${col}${P0}:${col}${P1})"
        for i in range(12):
            q = r + i; m = f"${L(0)}{q}"
            v = [i + 1, f"=SUMIF(Piano!$AD$4:$AD$369,{m},Piano!$AA$4:$AA$369)", f"=SUMIF(Piano!$AD$4:$AD$369,{m},GradiGiorno)"]
            v += [f"={sm('BI', f'{m}*10+{f}', 'AL')}" for f in (1, 2, 3)] + [f"=COUNTIF(Piano!$AL${P0}:$AL${P1},{m}*10+{f})" for f in (1, 2, 3)]
            v += [f"={sm('BJ', m, 'AJ')}", f"={sm('AO', m, 'AJ')}", acc(f"${L(10)}{q}"), f"=${L(10)}{q}-{sm('BV', m, 'AJ')}+{sm('BC', m, 'AJ')}/RappDissip", acc(f"${L(12)}{q}")]
            for j, x in enumerate(v): w.cell(q, c0 + j, x).font = font(size=9); w.cell(q, c0 + j).number_format = "#,##0"
        z = lambda a, b: f"auto!${L(a)}${r}:${L(b)}${r+11}"
        for n, a, b in (("GasMisM", 1, 1), ("GGsumM", 2, 2), ("PesoElMF", 3, 5), ("OreMF", 6, 8), ("PesoFrM", 9, 9), ("AccMesePre", 11, 11), ("AccMesePost", 13, 13), ("ConsMesePrima", 10, 10), ("ConsMeseDopo", 12, 12)): self.nome(n, z(a, b))
        r += 13
        testa(c0, r, "Prezzi in uso per mese e fascia (€/kWh)", True); r += 1
        for i, t in enumerate(["Mese", "Acq. F1", "Acq. F2", "Acq. F3", "Imm. F1", "Imm. F2", "Imm. F3"]): testa(c0 + i, r, t)
        r += 1
        for i in range(12):
            w.cell(r + i, c0, i + 1).font = font(size=9)
            for k, (me, f3) in enumerate((("PrezzoAcqMese", "PrezzoAcqF"), ("PrezzoCesMese", "PrezzoCesF"))):
                for j in range(3):
                    a = self.ind(me, i, j); base = self.ind(f3, 0, j) if k == 0 else f"INDEX(PrezzoCesUso,1,{j+1})"; x = w.cell(r + i, c0 + 1 + k * 3 + j, f"=IF(ISNUMBER({a}),{a},N({base}))"); x.font = font(size=9); x.number_format = "0.0000"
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
              ("Santo Stefano", "=DATE(Anno,12,26)"), ("Altra", '=IF(ISNUMBER(FestaExtra),FestaExtra,IFERROR(DATEVALUE(FestaExtra),DATE(Anno,1,1)))')]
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
                if i == 0: v += ["=-InvTot+Prestito", f"={F}{q}", f"={AT}{q}", '=""']
                else:
                    v += [self.flusso(y, f"${L(2)}{q}", f"${L(3)}{q}", s),
                          f"={F}{q}/(1+Tasso{s})^{y}", f"={CU}{q-1}+{AT}{q}", f'=IF(AND({CU}{q-1}<0,{CU}{q}>=0),{L(0)}{q-1}-{CU}{q-1}/({CU}{q}-{CU}{q-1}),"")']
            CS = L(20)
            if i == 0: v += [f"={L(4)}{q}", '=""', 0]
            else: v += [f"={CS}{q-1}+{L(4)}{q}", f'=IF(AND({CS}{q-1}<0,{CS}{q}>=0),{L(0)}{q-1}-{CS}{q-1}/({CS}{q}-{CS}{q-1}),"")', f"=${L(2)}{q}*TotEel/1000/(1+Tasso)^{y}"]
            for j, x in enumerate(v): k = w.cell(q, c0 + j, x); k.font = font(size=9); k.number_format = "0" if j == 0 else "0.00" if j in (2, 7, 11, 15, 19, 21) else "#,##0"
        zz = lambda i: f"auto!${L(i)}${a}:${L(i)}${a+30}"
        for n, i in [("FlAnno", 0), ("FlQuota", 2), ("FlRev", 3), ("CumSempl", 20), ("RientroS", 21), ("EnAtt", 22)]: self.nome(n, zz(i))
        for k in range(4):
            for j, n in enumerate(("Flusso", "FlAtt", "FlCum", "Rientro")): self.nome(f"{n}{k+1}", zz(4 + 4 * k + j))
        self.nome("ModalitaUso", "Piano!$O$10:$Q$21"); self.mappa["auto"]["flussi"] = f"{L(0)}{a}:{L(22)}{a+30}"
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
        r = 4
        for t, righe in GUIDA:
            w.cell(r, 1, t).font = font(bold=True); r += 1
            for x in righe:
                c = w.cell(r, 2, x); c.font = font(); c.alignment = Alignment(wrap_text=True, vertical="top")
                w.row_dimensions[r].height = 12.75 * (1 + len(x) // 118); r += 1
            r += 1
        w.print_area = f"A1:B{r}"; w.page_setup.paperSize = 9; w.page_setup.fitToWidth = 1; w.page_setup.fitToHeight = 0; w.sheet_properties.pageSetUpPr.fitToPage = True
        w.oddFooter.left.text = CITA; w.oddFooter.right.text = "&P/&N"

    def excel(self):
        """Blocco «excel» di campi.json: celle da riempire, nel formato di sito/xlsx_compila.js."""
        campi = []

        def uno(id_, nome, tipo, pred):
            r, c, nr, nc = self.pos[id_]; a = f"{LC(c)}{r}"
            campi.append(dict(id=id_, nome=nome, tipo=tipo, righe=nr, colonne=nc, predefinito=pred, cella=a if nr * nc == 1 else f"{a}:{LC(c+nc-1)}{r+nr-1}"))
        for c in self.def_["campi"]:
            if c["attivo"]: uno(c["id"], c["etichetta"], c["tipo"], c["predefinito"])
        for t in self.def_["tabelle"]:
            for co in t["colonne"]:
                if t["id"] == "modelli":
                    r, c, _, _ = self.pos[co["id"]]
                    campi.append(dict(id="mano_" + co["id"], nome="Modello scritto a mano: " + co["etichette"][0], tipo=co["tipo"], righe=1, colonne=1, predefinito=None, cella=f"{LC(c)}{r}"))
                else: uno(co["id"], t["titolo"], co["tipo"], co["predefinito"])
        for x in self.def_["serie"]:
            if x["attivo"]: uno(x["id"], x["etichetta"], "oraria", None)
        return dict(foglio="Dati", modello="strumenti/CHP_autoconsumo.xlsx", nota="Le tabelle sono matrici riga × colonna, come i predefiniti. mano_ElencoModelli, mano_DB_kWe… = prima riga del database: per usarla si scrive lo stesso nome in ModelloScelto",
                    campi=campi, controllo=self.excel_controllo)

    def pubblica_campi(self):
        d = dict(self.def_); d.pop("excel", None)
        x = json.dumps(self.excel(), ensure_ascii=False, separators=(",", ":")).replace('{"id":', '\n {"id":')
        t = json.dumps(d, ensure_ascii=False, indent=1).rstrip()[:-1].rstrip() + ',\n "excel": ' + x + "\n}\n"
        json.loads(t)
        for f in (os.path.join(QUI, "campi.json"), os.path.join(SITO, "dati", "chp", "campi.json")):
            with open(f, "w", encoding="utf-8") as o: o.write(t)

    def costruisci(self):
        # le celle di Dati servono a tutti: prima Dati, poi gli altri
        self.prepara_stili(); self.dati(); self.piano(); self.grafici(); self.auto(); N.Analisi(self).costruisci(); self.guida()
        w = self.D
        c = NC("AJ")
        # elenco delle modalità: accanto al regime personalizzato, in colonne libere
        r = self.pos["MatricePers"][0]
        w.cell(r - 1, 8, "Modalità possibili").font = font(size=9, bold=True)
        for i, t in enumerate(self.def_["elenchi"]["ElencoModalita"]): w.cell(r + i, 8, t).font = font(size=9)
        self.nome("ElencoModalita", f"Dati!$H${r}:$H${r+5}")
        p = self.wb.properties
        p.creator = p.lastModifiedBy = "EuGEnio – eugenio.statocritico.it"; p.title = "Calcolo CHP in autoconsumo"; p.description = CITA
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
GUIDA = [
    ("Come si usa", ["1. Se Excel mostra «Visualizzazione protetta», premere «Abilita modifica»: solo allora le formule si calcolano. Il primo calcolo richiede alcuni secondi.",
                     "2. Nel foglio Dati compilare le celle gialle. La colonna Stato dice che cosa manca e che cosa è da verificare. I pulsanti + e – a sinistra aprono e chiudono i gruppi.",
                     "3. Nel foglio Piano leggere i risultati principali e i grafici. Non ci si scrive: ogni ingresso è un collegamento a Dati.",
                     "4. Nel foglio Analisi leggere prima gli avvisi, poi il confronto «di targa / prudente», gli indicatori, la sensibilità ai prezzi e la tabella mensile.",
                     "5. Il foglio orario mostra i carichi di tutte le ore dell'anno. Il foglio auto contiene le tabelle di supporto e la catena di calcolo."]),
    ("Prezzi dai dati GME", ["Chi ha i dati del GME, scaricati da sé, li incolla in fondo a Dati: prezzo zonale di ogni ora nel gruppo 21, prezzo del gas di ogni giorno nel gruppo 20.",
                             "Nel gruppo 7 si sceglie «medie dei dati GME»: il foglio calcola la media aritmetica di F1, F2 e F3, toglie la trattenuta di chi ritira l'energia e la usa come prezzo dell'immessa.",
                             "Chi non ha i dati scrive a mano gli stessi tre valori. Le ore mancanti si contano e si segnalano: non valgono zero.",
                             "In questo file non ci sono dati GME. Chi li incolla e poi passa il file ad altri deve rispettare le condizioni d'uso del GME."]),
    ("Modelli", ["I modelli dei costruttori hanno potenze e rendimenti, non i costi: investimento e manutenzione si scrivono nel gruppo 10 di Dati. Le taglie generiche hanno costi indicativi.",
                 "Nella colonna della fonte è scritto quali rendimenti sono stimati. La prima riga del gruppo 16 è libera per un modello scritto a mano."]),
    ("Colori", ["Giallo = valore da scrivere; arancione = valore da verificare; grigio = calcolato solo dalla pagina di EuGEnio; bianco = calcolato, non scrivere."]),
    ("Che cosa calcola", ["Simulazione ora per ora: carichi, regime, carico del cogeneratore, calore utile e dissipato, assorbitore, accumulo, caldaie, scambi con la rete.",
                          "Consumi: con la curva oraria si usa la curva; dove manca, le bollette si dividono nelle ore con il profilo del tipo di edificio. Uno zero nella curva è un consumo zero.",
                          "Rendimenti interpolati tra 50, 75 e 100 % del carico; sotto il minimo tecnico la macchina è spenta, o resta al minimo in inseguimento elettrico se così scelto.",
                          "Il fermo di manutenzione è un blocco di ore consecutive in cui la macchina è spenta. Con un limite alla potenza immessa la macchina riduce il carico.",
                          "Bilancio in migliaia di euro nel foglio Piano, in euro nel foglio Analisi; se l'IVA non è detraibile è compresa in tutte le voci.",
                          "IVA del gas: 22 % per le caldaie; per il cogeneratore 10 % sulla parte che produce elettricità e 22 % sul resto.",
                          "Prezzi, tassi e crescite sono al netto dell'inflazione. Tasso di sconto di partenza: 6 % nello scenario base, 8 % prudente, 4 % favorevole.",
                          "Nella riga del risparmio di Piano il segno meno vuol dire che si spende meno."]),
    ("Correzioni prudenti", ["Tre correzioni, spente in partenza e accendibili una per una in Dati, gruppo 17: rendimenti veri al 95 % di quelli di targa; intercooler a singolo stadio (si perde l'8 % del calore con mandata da 70 °C in su); caldaie meno efficienti con il cogeneratore acceso (92 % invece di 95 %).",
                             "I valori sono una scelta di EuGEnio, modificabile. Il foglio Analisi mostra sempre i due risultati affiancati."]),
    ("Alto rendimento e certificati", ["Rendimento globale, quota cogenerativa e PES secondo il DM 4/8/2011 e il Reg. (UE) 2015/2402; certificati bianchi secondo il DM 5/9/2011. Riquadro in Piano, righe 50-78.",
                                       "Il PES deve essere sopra zero sotto 1 MWe e almeno 10 % da 1 MWe. Lo 0,22 Sm³/kWh del gas agevolato è un valore di legge: non si applicano altre riduzioni."]),
    ("Limiti", ["Valutazione preliminare e sperimentale: non sostituisce il progetto, il parere fiscale né la verifica degli atti.",
                "Passo di un'ora: avviamenti e picchi più brevi non si vedono e l'autoconsumo risulta un po' più alto del vero.",
                "Vale per il gas naturale. L'energia frigorifera è una stima.",
                "Il foglio calcola un solo modello e una sola taglia. Il confronto fra taglie e modelli, la causa che limita la macchina ora per ora, le unità in cascata e i volumi di accumulo sono nella pagina di EuGEnio.",
                "Il cogeneratore non permette di togliere le caldaie: devono coprire tutta la richiesta durante i fermi. L'energia reattiva e il rifasamento non sono calcolati.",
                "Le voci in arancione vanno controllate sulla fonte prima di usare i risultati."]),
    ("Parole usate", ["CAR = cogenerazione ad alto rendimento. PES = risparmio di energia primaria rispetto a produrre separatamente elettricità e calore.",
                      "RISP = risparmio su cui si contano i certificati bianchi (TEE). F1, F2, F3 = fasce orarie dell'elettricità.",
                      "VAN = guadagno totale riportato a oggi. TIR = rendimento annuo dell'investimento. PCI = potere calorifico inferiore.",
                      "Intercooler = scambiatore che raffredda l'aria del motore; a due stadi cede calore anche ad acqua calda."]),
    ("Fonti", ["Rendimenti e fattori di rete: Reg. delegato (UE) 2015/2402, modificato dal Reg. 2023/2104; DM 4/8/2011; DM 5/9/2011.",
               "Accise: D.Lgs. 504/1995. IVA: DPR 633/1972.", "Emissioni: ISPRA, Rapporto 430/2026. Elettricità evitata: fattore della produzione termoelettrica.",
               "Taglie generiche: EPA, Catalog of CHP Technologies; Danish Energy Agency (valori indicativi). Altri modelli: schede dei costruttori, con la fonte accanto a ogni riga.",
               "Profili orari: profili indicativi di EuGEnio. Software e formule: EuGEnio, github.com/statocritico/eugenio."]),
]
# id, etichetta, unità, nome nel foglio, percorso nei risultati del motore, formato
CONTROLLO = [
    ("Pag_TotEel", "Elettricità prodotta", "kWh", "TotEel", "TotEel", "#,##0"), ("Pag_TotAuto", "Autoconsumo", "kWh", "TotAuto", "TotAuto", "#,##0"), ("Pag_TotImm", "Immissione", "kWh", "TotImm", "TotImm", "#,##0"),
    ("Pag_TotUtile", "Calore utile", "kWh", "TotUtile", "TotUtile", "#,##0"), ("Pag_TotDissip", "Calore dissipato", "kWh", "TotDissip", "TotDissip", "#,##0"), ("Pag_TotGasCHP", "Gas del cogeneratore", "Sm³", "TotGasCHP", "TotGasCHP", "#,##0"),
    ("Pag_OreEq", "Ore equivalenti", "h", "OreEq", "OreEq", "#,##0"), ("Pag_PES", "PES", "%", "PES", "PES", "0.00%"), ("Pag_CB", "Certificati bianchi", "TEE", "CB", "CB", "#,##0"),
    ("Pag_Risparmio", "Risparmio del primo anno", "€", "Risparmio", "Risparmio", "#,##0"), ("Pag_InvTot", "Investimento", "€", "InvTot", "InvTot", "#,##0"), ("Pag_VAN", "VAN, scenario base", "€", "VAN", "VAN", "#,##0"),
    ("Pag_TIR", "TIR, scenario base", "%", "TIR", "TIR", "0.00%"), ("Pag_PBsempl", "Tempo di ritorno semplice", "anni", "PBsempl", "PBsempl", "0.00"), ("Pag_CO2", "Variazione di CO₂", "t", "CO2Risparmiata", "CO2Risparmiata", "#,##0.0"),
    ("PagForbiceRisp", "Forbice con funzionamento rifatto, risparmio: non si ricalcola", "€", None, "forbice.regolazioneRifatta.risparmio", "#,##0"),
    ("PagForbiceVAN", "Forbice con funzionamento rifatto, VAN: non si ricalcola", "€", None, "forbice.regolazioneRifatta.VAN", "#,##0"),
    ("fonti", "Fonti dei valori riempiti", "", None, None, "General"), ("compilato", "Compilato il", "", None, None, "General"),
]


# ====================================================================== salvataggio e ricalcolo
def valori_ricalcolati(path, timeout=900):
    """Valori di tutti i fogli dopo il ricalcolo di una COPIA con LibreOffice: {foglio: righe}. Le ore di Analisi non si leggono."""
    with tempfile.TemporaryDirectory() as t:
        src = os.path.join(t, "in.xlsx"); shutil.copy(path, src); out = os.path.join(t, "out"); os.makedirs(out)
        subprocess.run(["soffice", f"-env:UserInstallation=file://{t}/prof", "--headless", "--calc", "--convert-to", "xlsx:Calc MS Excel 2007 XML", "--outdir", out, src],
                       check=True, capture_output=True, timeout=timeout)
        val = load_workbook(os.path.join(out, "in.xlsx"), data_only=True, read_only=True)
        return {ws.title: [list(x) for x in ws.iter_rows(values_only=True, max_row=N.R0 - 1 if ws.title == "Analisi" else None)] for ws in val.worksheets if ws.title != "orario"}


def ricalcola(path, timeout=900, leggero=False):
    """Ricalcola e riporta nel file solo i valori delle formule. Restituisce (n. formule, errori).
    leggero: le colonne orarie di appoggio (da BG in poi) restano senza valore salvato, come le ore di Analisi: si calcolano all'apertura."""
    return travasa(path, valori_ricalcolati(path, timeout), leggero)


def travasa(path, valori, leggero=False):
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
            if it.filename == "xl/workbook.xml":          # openpyxl non conta il foglio grafico: aree di stampa e titoli finirebbero sul foglio prima
                terzo = [m.group(1) for m in re.finditer(r'<sheet [^>]*?name="([^"]+)"', libro)].index("orario")
                b = re.sub(r'localSheetId="(\d+)"', lambda m: f'localSheetId="{int(m.group(1)) + (int(m.group(1)) >= terzo)}"', b.decode()).encode()
            if foglio in valori:
                V = valori[foglio]

                def sost(m):
                    nonlocal n
                    n += 1
                    a, attr, f = m.group(1), m.group(2), m.group(3)
                    q = re.match(r"([A-Z]+)(\d+)", a); r, c = int(q.group(2)) - 1, NC(q.group(1)) - 1
                    if foglio == "Analisi" and r + 1 >= N.R0 or leggero and foglio == "Piano" and c > 57 and r > 2 and not str(V[r][c]).startswith("#"): return f'<c r="{a}"{attr}><f>{f}</f></c>'          # le ore di Analisi si calcolano all'apertura
                    v = V[r][c] if r < len(V) and c < len(V[r]) else None
                    attr = re.sub(r' t="[^"]*"', "", attr)
                    if v is None: v = ""
                    if isinstance(v, bool): return f'<c r="{a}"{attr} t="b"><f>{f}</f><v>{int(v)}</v></c>'
                    if isinstance(v, (dt.datetime, dt.date)):
                        v = (v - dt.datetime(1899, 12, 30)).total_seconds() / 86400
                    if isinstance(v, (int, float)): return f'<c r="{a}"{attr}><f>{f}</f><v>{v:.7g}</v></c>' if leggero and foglio == "Piano" and c > 23 and r > 212 else f'<c r="{a}"{attr}><f>{f}</f><v>{v:.12g}</v></c>'
                    if isinstance(v, str) and v.startswith("#"): errori.append((foglio, a, v)); return f'<c r="{a}"{attr} t="e"><f>{f}</f><v>{escape(v)}</v></c>'
                    return f'<c r="{a}"{attr} t="str"><f>{f}</f><v>{escape(v)}</v></c>'
                b = re.sub(r'<c r="([A-Z]+\d+)"([^>]*)><f>(.*?)</f><v ?/?>(?:</v>)?</c>', sost, b.decode(), flags=re.S).encode()
            o.writestr(it.filename, b)
    os.replace(tmp, path)
    return n, errori


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default="CHP_autoconsumo.xlsx"); ap.add_argument("--pubblica", action="store_true"); ap.add_argument("--caso"); ap.add_argument("--vuoto", action="store_true")
    ap.add_argument("--senza-ricalcolo", action="store_true"); ap.add_argument("--mappa", action="store_true", help="riscrive mappa_celle.json")
    a = ap.parse_args()
    caso = json.load(open(a.caso, encoding="utf-8")) if a.caso else caso_sintetico()
    if a.pubblica:
        if a.caso or a.vuoto: raise SystemExit("--pubblica usa solo il caso inventato")
        a.mappa = True; a.out = os.path.join(SITO, "strumenti", "CHP_autoconsumo.xlsx")
    p = Piano(caso, a.vuoto); wb = p.costruisci(); wb.save(a.out)
    print("ingressi del v4 rimasti vuoti:", [x for x in p.scarti if p.wb[x.split("!")[0]][x.split("!")[1]].value is None])
    print("citazioni sotto i grafici:", p.citazioni)
    if a.mappa:
        s = json.dumps(dict(nota="Generato da costruisci_piano.py --mappa. dati: indirizzo di ogni ingresso nel foglio Dati; piano: celle di Piano con formula propria, con il motivo e gli ingressi collegati; auto: risultati con nome.", **p.mappa), ensure_ascii=False, indent=0)
        open(os.path.join(QUI, "mappa_celle.json"), "w", encoding="utf-8").write(re.sub(r"\n(?=[^\"}]|\"(?:cella|zona|tipo|attivo|motivo|dati)\":)", "", s) + "\n")
    if a.pubblica: p.pubblica_campi()
    if not a.senza_ricalcolo:
        n, err = ricalcola(a.out, leggero=True); print("formule:", n, "errori:", len(err), err[:20])
    print("peso MB:", round(os.path.getsize(a.out) / 1e6, 2))


if __name__ == "__main__":
    main()
