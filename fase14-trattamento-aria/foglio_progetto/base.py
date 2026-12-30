"""Mattoni del foglio «Progetto UTA»: celle con un nome, formule scritte con [nome] al posto degli indirizzi, formule psicrometriche.

Nelle formule `[M.t]` diventa l'indirizzo della cella chiamata «M.t» (con il nome del foglio se sta altrove): gli indirizzi si
risolvono alla fine, quindi una formula può citare celle scritte dopo. Gli ingressi si citano con i nomi di Excel `u_…`.
"""
from __future__ import annotations

import csv
import re
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as L

QUI = Path(__file__).resolve().parent
FONTE = "Fonte: EuGEnio – eugenio.statocritico.it"
LICENZA = "software AGPL-3.0, dati elaborati CC BY 4.0"
TITOLO = "Progetto UTA"
# stessi colori del foglio del fotovoltaico
GIALLO, GRIGIO, SCURO, MEDIO, BORDO, BLU = "FFFFCC", "F2F2F2", "1F3864", "D9E1F2", "BFBFBF", "0000FF"
TESTA, TENUE, ROSSO, FREDDO, CALDO = "595959", "595959", "C00000", "0070C0", "C00000"
_LATO = Side(style="thin", color=BORDO)
RIGHE = Border(left=_LATO, right=_LATO, top=_LATO, bottom=_LATO)


def campi() -> list[dict]:
    with open(QUI.parent / "progetto_campi.csv", encoding="utf-8", newline="") as f:
        out = []
        for r in csv.DictReader(f, delimiter=";"):
            r["spiegazione"] = ";".join([r["spiegazione"], *r.pop(None, [])])          # le spiegazioni possono contenere un punto e virgola
            r["scelte"] = dict(s.split("=", 1) for s in r["scelte"].split("|")) if r["scelte"] else None
            for k in ("minimo", "massimo"):
                r[k] = float(r[k]) if r[k] else None
            if r["tipo"] == "numero":
                r["partenza"] = float(r["partenza"]) if r["partenza"] else None
            out.append(r)
    return out


CAMPI = campi()
CAMPO = {c["nome"]: c for c in CAMPI}


def num(v) -> str:
    """Numero come lo scrive una formula."""
    return str(int(v)) if v == int(v) and abs(v) < 1e15 else repr(float(v)).upper()


def stringa(t: str) -> str:
    """Testo in una formula: spezzato perché Excel non accetta costanti oltre 255 caratteri."""
    pezzi = [t[i:i + 240] for i in range(0, len(t), 240)] or [""]
    return "&".join('"' + p.replace('"', '""') + '"' for p in pezzi)


def scelto(nome: str, codice: str) -> str:
    return f"u_{nome}={stringa(CAMPO[nome]['scelte'][codice])}"


def cifre(x: str, d: int = 1) -> str:
    """Numero in una frase, sempre con la virgola qualunque sia la lingua di Excel."""
    return f'SUBSTITUTE(FIXED(ROUND({x},{d}),{d},TRUE),".",",")'


def frase(modello: str, **parti) -> str:
    """«testo {a} testo» → "testo "&a&" testo"."""
    out = []
    for p in re.split(r"(\{\w+\})", modello):
        if p:
            out.append(parti[p[1:-1]] if re.fullmatch(r"\{\w+\}", p) else stringa(p))
    return "&".join(out)


# ---------------------------------------------------------------- aria umida (stesse formule di aria/psicro.py)
def lnps_ramo(t, acqua):
    """Logaritmo della pressione di saturazione, sopra l'acqua o sopra il ghiaccio."""
    T = f"({t}+273.15)"
    return (f"1.3914993-5800.2206/{T}-0.048640239*{T}+4.1764768E-05*{T}^2-1.4452093E-08*{T}^3+6.5459673*LN({T})" if acqua else
            f"6.3925247-5674.5359/{T}-0.009677843*{T}+6.2215701E-07*{T}^2+2.0747825E-09*{T}^3-9.484024E-13*{T}^4+4.1635019*LN({T})")


def dlnps_ramo(t, acqua):
    T = f"({t}+273.15)"
    return (f"(5800.2206/{T}^2-0.048640239+2*4.1764768E-05*{T}-3*1.4452093E-08*{T}^2+6.5459673/{T})" if acqua else
            f"(5674.5359/{T}^2-0.009677843+2*6.2215701E-07*{T}+3*2.0747825E-09*{T}^2-4*9.484024E-13*{T}^3+4.1635019/{T})")


def lnps(t):
    return f"IF({t}<=0.01,{lnps_ramo(t, False)},{lnps_ramo(t, True)})"


def dlnps(t):
    return f"IF({t}<=0.01,{dlnps_ramo(t, False)},{dlnps_ramo(t, True)})"


def psat(t):
    return f"EXP({lnps(t)})"


def x_di(ps):
    return f"0.621945*{ps}/([p]-{ps})"


def xsat(t):
    return x_di(psat(t))


def ent(t, x):
    return f"(1.006*{t}+{x}*(2501+1.86*{t}))"


def cp(x):
    return f"(1.006+1.86*{x})"


def t_hx(h, x):
    return f"({h}-2501*{x})/(1.006+1.86*{x})"


def pw_x(x):
    return f"MAX([p]*{x}/(0.621945+{x}),0.001)"


def media_log(a, b):
    return f'IF(OR({a}<=0,{b}<=0),"",IF(ABS({a}-{b})<0.000001*MAX({a},{b}),({a}+{b})/2,({a}-{b})/LN({a}/{b})))'


# ---------------------------------------------------------------- celle con un nome
class Modello:
    def __init__(self):
        self.wb = Workbook()
        self.wb.remove(self.wb.active)
        self.celle: dict[str, tuple[str, str]] = {}
        self.formule: list[tuple[str, str, str]] = []

    def foglio(self, nome, titolo, larghezze, colore, orizzontale=True, ripeti=None, ultima=None):
        ws = self.wb.create_sheet(nome)
        for i, w in enumerate(larghezze, 1):
            ws.column_dimensions[L(i)].width = w
        ws.sheet_view.showGridLines = False
        ws.sheet_properties.tabColor = colore
        ws["A1"], ws["A2"] = f"{TITOLO} – {titolo}", f"{FONTE} ({LICENZA})."
        ws["A1"].font = Font(name="Arial", size=14, bold=True, color=SCURO)
        ws["A2"].font = Font(name="Arial", size=8, italic=True, color=TENUE)
        ws.page_setup.paperSize, ws.page_setup.orientation = 9, "landscape" if orizzontale else "portrait"
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 0
        m = ws.page_margins
        m.left = m.right = 0.4
        m.top, m.bottom, m.header, m.footer = 0.6, 0.65, 0.3, 0.3
        ws.oddHeader.left.text, ws.oddHeader.right.text = f"{TITOLO} – {titolo}", "&P/&N"
        ws.oddFooter.left.text, ws.oddFooter.left.size = f"{FONTE} ({LICENZA})", 8
        ws.oddFooter.right.text, ws.oddFooter.right.size = "&D", 8
        if ripeti:
            ws.print_title_rows = ripeti
        return ws

    def metti(self, ws, cella, v=None, nome=None, *, formato=None, b=False, i=False, colore="000000", corpo=9, fondo=None, bordo=False,
              oriz=None, vert="center", a_capo=False, rientro=0):
        c = ws[cella]
        if nome:
            assert nome not in self.celle, nome
            self.celle[nome] = (ws.title, cella)
        if isinstance(v, str) and v.startswith("="):
            self.formule.append((ws.title, cella, v))
        elif v is not None:
            c.value = v
        c.font = Font(name="Arial", size=corpo, bold=b, italic=i, color=colore)
        if fondo:
            c.fill = PatternFill("solid", start_color=fondo)
        if bordo:
            c.border = RIGHE
        c.alignment = Alignment(horizontal=oriz or ("left" if rientro else None), vertical=vert, wrap_text=a_capo, indent=rientro)
        if formato:
            c.number_format = formato
        return c

    def fascia(self, ws, riga, testi, n, fondo=SCURO, colore="FFFFFF", oriz=None, altezza=16):
        """Riga colorata di n colonne: titolo di sezione o intestazione di tabella."""
        for k in range(1, n + 1):
            t = testi[k - 1] if k <= len(testi) else None
            self.metti(ws, f"{L(k)}{riga}", t, b=True, colore=colore, fondo=fondo, oriz=(oriz if k > 1 else None), a_capo=oriz is not None, corpo=10 if fondo == SCURO else 9)
        ws.row_dimensions[riga].height = altezza

    def indirizzo(self, nome, da=None):
        f, c = self.celle[nome]
        a = re.sub(r"([A-Z]+)(\d+)", r"$\1$\2", c)
        return a if f == da else f"{f}!{a}"

    def risolvi(self):
        for f, c, v in self.formule:
            v = re.sub(r"\[([\w.]+)\]", lambda m: self.indirizzo(m[1], f), v)
            assert len(v) < 8000, (f, c, len(v))
            self.wb[f][c].value = v
