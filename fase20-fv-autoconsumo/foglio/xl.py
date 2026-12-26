"""Scrittura diretta di un file .xlsx: celle, stili, commenti, convalide e grafici, con la sola libreria standard.

Serve perché il foglio PV deve restare identico all'originale (openpyxl riscrive grafici e commenti) e perché 8.760 righe con un
centinaio di colonne pesano meno con le formule condivise. Le formule che citano un altro foglio non si condividono mai.
"""
from __future__ import annotations

import re
import zipfile
from html import escape as _esc

NS = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
NSR = 'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
TESTA = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/"


def esc(t) -> str:
    return _esc(str(t), quote=True).replace("\n", "&#10;")


def lettera(n: int) -> str:
    s = ""
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def numero(c: str) -> int:
    n = 0
    for x in c:
        n = n * 26 + ord(x) - 64
    return n


def rif(c: str) -> tuple[int, int]:
    m = re.match(r"([A-Z]+)(\d+)$", c)
    return int(m[2]), numero(m[1])


def cifre(v: float, n: int = 15) -> str:
    if isinstance(v, bool):
        return "1" if v else "0"
    if isinstance(v, int) or v == int(v) and abs(v) < 1e15:
        return str(int(v))
    return f"{v:.{n}g}"


class Stili:
    """Aggiunge caratteri, fondi, bordi, formati e combinazioni in coda a uno styles.xml esistente, senza toccare i precedenti."""

    def __init__(self, xml: str):
        self.xml = xml
        self.parti = {t: re.search(rf"<{t} count=\"\d+\"[^>]*>(.*?)</{t}>", xml, re.S)[1] for t in ("numFmts", "fonts", "fills", "borders", "cellXfs", "dxfs")}
        self.n = {t: int(re.search(rf"<{t} count=\"(\d+)\"", xml)[1]) for t in self.parti}
        self.xfs = re.findall(r"<xf .*?(?:/>|</xf>)", self.parti["cellXfs"], re.S)
        if len(self.xfs) != self.n["cellXfs"]:
            raise SystemExit("stili.xml: numero di xf inatteso")
        self.fatti: dict = {}
        self.formati = 200

    def _agg(self, parte: str, x: str) -> int:
        k = (parte, x)
        if k not in self.fatti:
            self.fatti[k] = self.n[parte]
            self.parti[parte] += x
            self.n[parte] += 1
        return self.fatti[k]

    def formato(self, cod: str) -> int:
        if ("f", cod) not in self.fatti:
            self.fatti[("f", cod)] = self.formati
            self.parti["numFmts"] += f'<numFmt numFmtId="{self.formati}" formatCode="{esc(cod)}"/>'
            self.n["numFmts"] += 1
            self.formati += 1
        return self.fatti[("f", cod)]

    def xf(self, *, grassetto=False, corsivo=False, colore="FF000000", corpo=9, fondo=None, bordo=None, formato=None, oriz=None, vert="center", a_capo=False,
           rientro=0, sottolineato=False) -> int:
        f = self._agg("fonts", "<font>" + ("<b/>" if grassetto else "") + ("<i/>" if corsivo else "") + ("<u/>" if sottolineato else "")
                      + f'<sz val="{corpo}"/><color rgb="{colore}"/><name val="Arial"/><family val="2"/></font>')
        r = self._agg("fills", f'<fill><patternFill patternType="solid"><fgColor rgb="{fondo}"/><bgColor indexed="64"/></patternFill></fill>') if fondo else 0
        b = 0
        if bordo:
            lato = lambda n: f'<{n} style="thin"><color rgb="{bordo}"/></{n}>'
            b = self._agg("borders", "<border>" + "".join(lato(n) for n in ("left", "right", "top", "bottom")) + "<diagonal/></border>")
        n = self.formato(formato) if formato else 0
        al = f'<alignment vertical="{vert}"' + (f' horizontal="{oriz}"' if oriz else "") + (' wrapText="1"' if a_capo else "") + (f' indent="{rientro}"' if rientro else "") + "/>"
        return self._agg("cellXfs", f'<xf numFmtId="{n}" fontId="{f}" fillId="{r}" borderId="{b}" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" '
                                    f'applyBorder="1" applyAlignment="1">{al}</xf>')

    def dxf(self, colore: str, fondo: str) -> int:
        return self._agg("dxfs", f'<dxf><font><color rgb="{colore}"/></font><fill><patternFill patternType="solid"><fgColor rgb="{fondo}"/><bgColor rgb="{fondo}"/></patternFill></fill></dxf>')

    def testo(self) -> str:
        x = self.xml
        for t, c in self.parti.items():
            x = re.sub(rf"<{t} count=\"\d+\"([^>]*)>.*?</{t}>", lambda m, t=t, c=c: f'<{t} count="{self.n[t]}"{m[1]}>{c}</{t}>', x, count=1, flags=re.S)
        return x


class Foglio:
    def __init__(self, nome: str):
        self.nome = nome
        self.celle: dict[int, dict[int, tuple]] = {}
        self.righe: dict[int, dict] = {}
        self.colonne_xml = ""
        self.unioni: list[str] = []
        self.convalide: list[str] = []
        self.condizionali: list[str] = []
        self.commenti: list[tuple[str, str, str]] = []
        self.collegamenti: list[tuple[str, str]] = []
        self.disegno: str | None = None              # xml del disegno
        self.grafici: list[str] = []                 # xml dei grafici, rId1…
        self.vista = ""
        self.formato_righe = '<sheetFormatPr defaultRowHeight="12.75"/>'
        self.pr = ""
        self.filtro = ""
        self.stampa = ""
        self.intestazione = ""
        self.interruzioni = ""
        self._si = 0
        self.valori: dict[tuple[int, int], object] = {}   # risultati ricalcolati
        self.senza_valori: set[int] = set()               # righe in cui i risultati non si salvano
        self.cifre_ore = 15

    # --- scrittura
    def metti(self, c: str, v=None, s: int = 0):
        r, k = rif(c)
        riga = self.celle.setdefault(r, {})
        if v is None or v == "":
            riga[k] = (s, "", None)
        elif isinstance(v, str) and v.startswith("="):
            riga[k] = (s, "f", v[1:])
        elif isinstance(v, str) and v.startswith("{="):
            riga[k] = (s, "fa", v[2:-1])
        elif isinstance(v, str):
            riga[k] = (s, "t", v)
        else:
            riga[k] = (s, "n", v)

    def stile(self, c: str) -> int:
        r, k = rif(c)
        return self.celle.get(r, {}).get(k, (0,))[0]

    def colonna(self, col: str, prima: int, ultima: int, formula: str, s: int = 0, stili: dict | None = None):
        """Formula su tutta la colonna: `{r}` riga, `{p}` riga precedente, `{x+997}` riga più uno scarto."""
        k = numero(col)
        f = lambda r: re.sub(r"\{x([+-]\d+)\}", lambda m: str(r + int(m[1])), formula).replace("{r}", str(r)).replace("{p}", str(r - 1))
        condivisa = "!" not in formula
        if condivisa:
            si = self._si
            self._si += 1
        for r in range(prima, ultima + 1):
            st = stili.get(f"{col}{r}", s) if stili else s
            riga = self.celle.setdefault(r, {})
            if not condivisa:
                riga[k] = (st, "f", f(r))
            elif r == prima:
                riga[k] = (st, "sm", f(r), si, f"{col}{prima}:{col}{ultima}")
            else:
                riga[k] = (st, "s", si)

    def riga(self, r: int, **a):
        self.righe.setdefault(r, {}).update(a)

    # --- lettura delle formule (per le prove)
    def formule(self):
        for r, riga in self.celle.items():
            for k, c in riga.items():
                if c[1] in ("f", "fa", "sm"):
                    yield f"{lettera(k)}{r}", c[2]

    # --- XML
    def _cella(self, r: int, k: int, c: tuple) -> str:
        a = f'<c r="{lettera(k)}{r}" s="{c[0]}"'
        t = c[1]
        if t == "":
            return a + "/>"
        if t == "n":
            return f"{a}><v>{cifre(c[2])}</v></c>"
        if t == "t":
            return f'{a} t="inlineStr"><is><t xml:space="preserve">{esc(c[2])}</t></is></c>' if c[2] != c[2].strip() or "\n" in c[2] else f'{a} t="inlineStr"><is><t>{esc(c[2])}</t></is></c>'
        v = None if r in self.senza_valori else self.valori.get((r, k))
        ta = tv = ""
        if v is not None:
            if isinstance(v, str):
                ta, tv = ' t="str"', f"<v>{esc(v)}</v>"
            elif isinstance(v, bool):
                ta, tv = ' t="b"', f"<v>{int(v)}</v>"
            else:
                tv = f"<v>{cifre(v, self.cifre_ore if r >= 1000 or k >= 20 else 15)}</v>"
        if t == "f":
            f = f"<f>{_esc(c[2], quote=False)}</f>"
        elif t == "fa":
            f = f'<f t="array" ref="{lettera(k)}{r}">{_esc(c[2], quote=False)}</f>'
        elif t == "sm":
            f = f'<f t="shared" ref="{c[4]}" si="{c[3]}">{_esc(c[2], quote=False)}</f>'
        else:
            f = f'<f t="shared" si="{c[2]}"/>'
        return f"{a}{ta}>{f}{tv}</c>"

    def xml(self) -> str:
        o = [TESTA, f"<worksheet {NS} {NSR}>", self.pr]
        tutte = sorted(set(self.celle) | set(self.righe))
        largo = max((max(x) for x in self.celle.values() if x), default=1)
        o.append(f'<dimension ref="A1:{lettera(largo)}{tutte[-1] if tutte else 1}"/>')
        o += [self.vista, self.formato_righe, self.colonne_xml, "<sheetData>"]
        for r in tutte:
            a = self.righe.get(r, {})
            at = f'<row r="{r}"'
            if "ht" in a:
                at += f' ht="{a["ht"]}" customHeight="1"'
            if a.get("hidden"):
                at += ' hidden="1"'
            if a.get("livello"):
                at += f' outlineLevel="{a["livello"]}"'
            if a.get("chiusa"):
                at += ' collapsed="1"'
            riga = self.celle.get(r, {})
            o.append(at + ">" + "".join(self._cella(r, k, riga[k]) for k in sorted(riga)) + "</row>")
        o.append("</sheetData>")
        if self.filtro:
            o.append(f'<autoFilter ref="{self.filtro}"/>')
        if self.unioni:
            o.append(f'<mergeCells count="{len(self.unioni)}">' + "".join(f'<mergeCell ref="{u}"/>' for u in self.unioni) + "</mergeCells>")
        o += self.condizionali
        if self.convalide:
            o.append(f'<dataValidations count="{len(self.convalide)}">' + "".join(self.convalide) + "</dataValidations>")
        if self.collegamenti:
            o.append("<hyperlinks>" + "".join(f'<hyperlink ref="{c}" r:id="rIdL{i + 1}"/>' if not u.startswith("#") else f'<hyperlink ref="{c}" location="{esc(u[1:])}"/>'
                                              for i, (c, u) in enumerate(self.collegamenti)) + "</hyperlinks>")
        o += [self.stampa, self.intestazione, self.interruzioni]
        if self.disegno:
            o.append('<drawing r:id="rIdD"/>')
        if self.commenti:
            o.append('<legacyDrawing r:id="rIdV"/>')
        o.append("</worksheet>")
        return "".join(o)

    # --- convalide
    def convalida_elenco(self, zona: str, scelte=None, formula: str | None = None, titolo="", testo=""):
        f = formula or '"' + ",".join(scelte) + '"'
        if len(f) > 257:
            raise SystemExit(f"elenco troppo lungo in {zona}")
        self.convalide.append(f'<dataValidation type="list" allowBlank="1" showInputMessage="1" showErrorMessage="1" errorTitle="{esc(titolo[:32])}" error="{esc(testo[:225])}" '
                              f'sqref="{zona}"><formula1>{esc(f)}</formula1></dataValidation>')

    def convalida_numero(self, zona: str, minimo, massimo, testo: str):
        if minimo is None and massimo is None:
            return
        if minimo is not None and massimo is not None:
            op, f = "between", f"<formula1>{minimo}</formula1><formula2>{massimo}</formula2>"
        elif minimo is not None:
            op, f = "greaterThanOrEqual", f"<formula1>{minimo}</formula1>"
        else:
            op, f = "lessThanOrEqual", f"<formula1>{massimo}</formula1>"
        self.convalide.append(f'<dataValidation type="decimal" operator="{op}" allowBlank="1" showInputMessage="1" showErrorMessage="1" errorTitle="Valore fuori dai limiti" '
                              f'error="{esc(testo[:225])}" sqref="{zona}">{f}</dataValidation>')


def commenti_xml(f: Foglio) -> tuple[str, str]:
    """Note di cella (comments + VML) con l'aspetto classico di Excel."""
    c = [TESTA, f"<comments {NS}><authors><author>EuGEnio</author></authors><commentList>"]
    v = ['<xml xmlns:v="urn:schemas-microsoft-com:vml" xmlns:o="urn:schemas-microsoft-com:office:office" xmlns:x="urn:schemas-microsoft-com:office:excel">'
         '<o:shapelayout v:ext="edit"><o:idmap v:ext="edit" data="1"/></o:shapelayout><v:shapetype id="_x0000_t202" coordsize="21600,21600" o:spt="202" '
         'path="m,l,21600r21600,l21600,xe"><v:stroke joinstyle="miter"/><v:path gradientshapeok="t" o:connecttype="rect"/></v:shapetype>']
    for i, (cella, testo, ancora) in enumerate(sorted(f.commenti, key=lambda x: rif(x[0]))):
        r, k = rif(cella)
        c.append(f'<comment ref="{cella}" authorId="0"><text><r><rPr><sz val="8"/><color rgb="FF000000"/><rFont val="Tahoma"/><family val="2"/></rPr>'
                 f'<t xml:space="preserve">{esc(testo)}</t></r></text></comment>')
        v.append(f'<v:shape id="_x0000_s{1025 + i}" type="#_x0000_t202" style="position:absolute;margin-left:60pt;margin-top:10pt;width:140pt;height:60pt;z-index:{i + 1};visibility:hidden" '
                 'fillcolor="#ffffe1" o:insetmode="auto"><v:fill color2="#ffffe1"/><v:shadow on="t" color="black" obscured="t"/><v:path o:connecttype="none"/><v:textbox style="mso-direction-alt:auto">'
                 f'<div style="text-align:left"></div></v:textbox><x:ClientData ObjectType="Note"><x:MoveWithCells/><x:SizeWithCells/><x:Anchor>{ancora}</x:Anchor><x:AutoFill>False</x:AutoFill>'
                 f"<x:Row>{r - 1}</x:Row><x:Column>{k - 1}</x:Column></x:ClientData></v:shape>")
    return "".join(c) + "</commentList></comments>", "".join(v) + "</xml>"


# --- grafici nuovi (foglio Analisi)
def _tx(corpo: int, grassetto=False, colore="404040") -> str:
    return (f'<c:txPr><a:bodyPr/><a:lstStyle/><a:p><a:pPr><a:defRPr sz="{corpo * 100}" b="{int(grassetto)}"><a:solidFill><a:srgbClr val="{colore}"/></a:solidFill>'
            '<a:latin typeface="Arial"/></a:defRPr></a:pPr><a:endParaRPr lang="it-IT"/></a:p></c:txPr>')


def _titolo(t: str, corpo: int, grassetto=True) -> str:
    return (f'<c:title><c:tx><c:rich><a:bodyPr/><a:lstStyle/><a:p><a:pPr><a:defRPr sz="{corpo * 100}" b="{int(grassetto)}"/></a:pPr><a:r><a:rPr lang="it-IT" sz="{corpo * 100}" '
            f'b="{int(grassetto)}"><a:solidFill><a:srgbClr val="202020"/></a:solidFill><a:latin typeface="Arial"/></a:rPr><a:t>{esc(t)}</a:t></a:r></a:p></c:rich></c:tx><c:overlay val="0"/></c:title>')


def grafico(tipo: str, titolo: str, serie: list[dict], asse_x: str = "", asse_y: str = "", *, impilato=False, formato_y="#,##0", formato_x="General", minimo=None) -> str:
    """tipo: barre | linee | aree | punti. serie: {nome (riferimento o testo), x, y, colore, tipo?, spessore?, tratteggio?}."""
    def ser(i, s, t):
        nome = s["nome"]
        tx = f"<c:tx><c:strRef><c:f>{esc(nome)}</c:f></c:strRef></c:tx>" if "!" in nome else f"<c:tx><c:v>{esc(nome)}</c:v></c:tx>"
        o = f'<c:ser><c:idx val="{i}"/><c:order val="{i}"/>{tx}'
        fondo = f'<a:solidFill><a:srgbClr val="{s["colore"]}"/></a:solidFill>'
        tratto = f'<a:prstDash val="{s["tratteggio"]}"/>' if s.get("tratteggio") else ""
        linea = f'<a:ln w="{s.get("spessore", 22225)}" cap="rnd">{fondo}{tratto}<a:round/></a:ln>'
        o += f"<c:spPr>{linea}</c:spPr>" if t in ("linee", "punti") else f"<c:spPr>{fondo}</c:spPr>"
        if t in ("linee", "punti"):
            m = s.get("segno")
            o += f'<c:marker><c:symbol val="{m}"/><c:size val="6"/><c:spPr>{fondo}<a:ln w="6350">{fondo}</a:ln></c:spPr></c:marker>' if m else '<c:marker><c:symbol val="none"/></c:marker>'
        if t == "barre":
            o += '<c:invertIfNegative val="0"/>'
        cat = f'<c:strRef><c:f>{esc(s["x"])}</c:f></c:strRef>' if s.get("x_testo") else f'<c:numRef><c:f>{esc(s["x"])}</c:f></c:numRef>'
        y = f'<c:numRef><c:f>{esc(s["y"])}</c:f></c:numRef>'
        o += f"<c:xVal>{cat}</c:xVal><c:yVal>{y}</c:yVal><c:smooth val=\"0\"/>" if t == "punti" else f"<c:cat>{cat}</c:cat><c:val>{y}</c:val>" + ('<c:smooth val="0"/>' if t == "linee" else "")
        return o + "</c:ser>"
    gruppi: dict[str, list] = {}
    for i, s in enumerate(serie):
        gruppi.setdefault(s.get("tipo", tipo), []).append((i, s))
    corpo = ""
    assi = '<c:axId val="111"/><c:axId val="222"/>'
    for t, g in gruppi.items():
        ss = "".join(ser(i, s, t) for i, s in g)
        gr = "stacked" if impilato and t in ("barre", "aree") else "standard"
        if t == "barre":
            corpo += (f'<c:barChart><c:barDir val="col"/><c:grouping val="{"stacked" if impilato else "clustered"}"/><c:varyColors val="0"/>{ss}<c:gapWidth val="60"/>'
                      f'<c:overlap val="{100 if impilato else 0}"/>{assi}</c:barChart>')
        elif t == "aree":
            corpo += f'<c:areaChart><c:grouping val="{gr}"/><c:varyColors val="0"/>{ss}{assi}</c:areaChart>'
        elif t == "linee":
            corpo += f'<c:lineChart><c:grouping val="standard"/><c:varyColors val="0"/>{ss}<c:marker val="1"/>{assi}</c:lineChart>'
        else:
            corpo += f'<c:scatterChart><c:scatterStyle val="lineMarker"/><c:varyColors val="0"/>{ss}{assi}</c:scatterChart>'
    griglia = '<c:majorGridlines><c:spPr><a:ln w="6350"><a:solidFill><a:srgbClr val="D9D9D9"/></a:solidFill></a:ln></c:spPr></c:majorGridlines>'
    riga = '<c:spPr><a:ln w="6350"><a:solidFill><a:srgbClr val="808080"/></a:solidFill></a:ln></c:spPr>'
    comune_x = (f'<c:delete val="0"/><c:axPos val="b"/>{_titolo(asse_x, 8, False) if asse_x else ""}<c:numFmt formatCode="{esc(formato_x)}" sourceLinked="0"/><c:majorTickMark val="out"/>'
                f'<c:minorTickMark val="none"/><c:tickLblPos val="low"/>{riga}{_tx(8)}<c:crossAx val="222"/><c:crosses val="autoZero"/>')
    scala = '<c:scaling><c:orientation val="minMax"/></c:scaling>'
    ax = f'<c:valAx><c:axId val="111"/>{scala}{comune_x}<c:crossBetween val="midCat"/></c:valAx>' if tipo == "punti" else \
        f'<c:catAx><c:axId val="111"/>{scala}{comune_x}<c:auto val="1"/><c:lblAlgn val="ctr"/><c:lblOffset val="100"/><c:noMultiLvlLbl val="0"/></c:catAx>'
    scala_y = f'<c:scaling><c:orientation val="minMax"/>{f"<c:min val=\"{minimo}\"/>" if minimo is not None else ""}</c:scaling>'
    ay = (f'<c:valAx><c:axId val="222"/>{scala_y}<c:delete val="0"/><c:axPos val="l"/>{griglia}{_titolo(asse_y, 8, False) if asse_y else ""}<c:numFmt formatCode="{esc(formato_y)}" sourceLinked="0"/>'
          f'<c:majorTickMark val="none"/><c:minorTickMark val="none"/><c:tickLblPos val="low"/><c:spPr><a:ln><a:noFill/></a:ln></c:spPr>{_tx(8)}<c:crossAx val="111"/><c:crosses val="autoZero"/>'
          f'<c:crossBetween val="{"between" if "barre" in gruppi else "midCat"}"/></c:valAx>')
    leg = f'<c:legend><c:legendPos val="b"/><c:overlay val="0"/>{_tx(8)}</c:legend>' if len(serie) > 1 else ""
    return (TESTA + '<c:chartSpace xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
            f'{NSR}><c:roundedCorners val="0"/><c:chart>{_titolo(titolo, 10)}<c:autoTitleDeleted val="0"/><c:plotArea><c:layout/>{corpo}{ax}{ay}</c:plotArea>{leg}<c:plotVisOnly val="0"/>'
            '<c:dispBlanksAs val="gap"/></c:chart><c:spPr><a:solidFill><a:srgbClr val="FFFFFF"/></a:solidFill><a:ln w="6350"><a:solidFill><a:srgbClr val="BFBFBF"/></a:solidFill></a:ln></c:spPr></c:chartSpace>')


def disegno(ancore: list[tuple[int, int, int, int]], nomi: list[str]) -> str:
    """ancore: (colonna, riga, colonna, riga) da 0; il grafico i usa rId(i+1)."""
    o = [TESTA, '<xdr:wsDr xmlns:xdr="http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">']
    for i, (c1, r1, c2, r2) in enumerate(ancore):
        o.append(f'<xdr:twoCellAnchor editAs="oneCell"><xdr:from><xdr:col>{c1}</xdr:col><xdr:colOff>0</xdr:colOff><xdr:row>{r1}</xdr:row><xdr:rowOff>0</xdr:rowOff></xdr:from>'
                 f'<xdr:to><xdr:col>{c2}</xdr:col><xdr:colOff>0</xdr:colOff><xdr:row>{r2}</xdr:row><xdr:rowOff>0</xdr:rowOff></xdr:to><xdr:graphicFrame macro=""><xdr:nvGraphicFramePr>'
                 f'<xdr:cNvPr id="{i + 2}" name="Grafico {i + 1}" descr="{esc(nomi[i])}"/><xdr:cNvGraphicFramePr/></xdr:nvGraphicFramePr><xdr:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/></xdr:xfrm>'
                 '<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/chart"><c:chart xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart" '
                 f'{NSR} r:id="rId{i + 1}"/></a:graphicData></a:graphic></xdr:graphicFrame><xdr:clientData/></xdr:twoCellAnchor>')
    return "".join(o) + "</xdr:wsDr>"


class Cartella:
    def __init__(self, stili: Stili, tema: str):
        self.stili, self.tema, self.fogli, self.nomi = stili, tema, [], []
        self.titolo = self.soggetto = ""

    def nome(self, n: str, dove: str, foglio: int | None = None):
        self.nomi.append((n, dove, foglio))

    def salva(self, percorso):
        ct = ['<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>'
              '<Default Extension="vml" ContentType="application/vnd.openxmlformats-officedocument.vmlDrawing"/>']
        ov = lambda p, t: ct.append(f'<Override PartName="/{p}" ContentType="application/vnd.openxmlformats-{t}+xml"/>')
        rels = lambda x: f'{TESTA}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">{x}</Relationships>'
        rel = lambda i, t, d, e="": f'<Relationship Id="{i}" Type="{REL}{t}" Target="{esc(d)}"{e}/>'
        parti: dict[str, str] = {}
        wr, fogli, ng = "", "", 0
        for i, f in enumerate(self.fogli, 1):
            p = f"xl/worksheets/sheet{i}.xml"
            parti[p] = f.xml()
            ov(p, "officedocument.spreadsheetml.worksheet")
            r = ""
            for j, (_, u) in enumerate(f.collegamenti, 1):
                if not u.startswith("#"):
                    r += rel(f"rIdL{j}", "hyperlink", u, ' TargetMode="External"')
            if f.disegno:
                parti[f"xl/drawings/drawing{i}.xml"] = f.disegno
                ov(f"xl/drawings/drawing{i}.xml", "officedocument.drawing")
                r += rel("rIdD", "drawing", f"../drawings/drawing{i}.xml")
                dr = ""
                for j, g in enumerate(f.grafici, 1):
                    ng += 1
                    parti[f"xl/charts/chart{ng}.xml"] = g
                    ov(f"xl/charts/chart{ng}.xml", "officedocument.drawingml.chart")
                    dr += rel(f"rId{j}", "chart", f"../charts/chart{ng}.xml")
                parti[f"xl/drawings/_rels/drawing{i}.xml.rels"] = rels(dr)
            if f.commenti:
                parti[f"xl/comments{i}.xml"], parti[f"xl/drawings/vmlDrawing{i}.vml"] = commenti_xml(f)
                ov(f"xl/comments{i}.xml", "officedocument.spreadsheetml.comments")
                r += rel("rIdC", "comments", f"../comments{i}.xml") + rel("rIdV", "vmlDrawing", f"../drawings/vmlDrawing{i}.vml")
            if r:
                parti[f"xl/worksheets/_rels/sheet{i}.xml.rels"] = rels(r)
            wr += rel(f"rId{i}", "worksheet", f"worksheets/sheet{i}.xml")
            fogli += f'<sheet name="{esc(f.nome)}" sheetId="{i}" r:id="rId{i}"/>'
        n = len(self.fogli)
        wr += rel(f"rId{n + 1}", "styles", "styles.xml") + rel(f"rId{n + 2}", "theme", "theme/theme1.xml")
        nomi = "".join(f'<definedName name="{a}"' + (f' localSheetId="{f}"' if f is not None else "") + (' hidden="1"' if a.endswith("_FilterDatabase") else "") + f">{esc(d)}</definedName>"
                       for a, d, f in sorted(self.nomi, key=lambda x: (x[0].lower(), x[2] or 0)))
        parti["xl/workbook.xml"] = (f"{TESTA}<workbook {NS} {NSR}><workbookPr defaultThemeVersion=\"124226\"/><bookViews><workbookView xWindow=\"0\" yWindow=\"0\" windowWidth=\"24000\" windowHeight=\"12000\" "
                                    f'tabRatio="600" activeTab="0"/></bookViews><sheets>{fogli}</sheets><definedNames>{nomi}</definedNames><calcPr calcId="191029" fullCalcOnLoad="1"/></workbook>')
        parti["xl/_rels/workbook.xml.rels"] = rels(wr)
        parti["xl/styles.xml"], parti["xl/theme/theme1.xml"] = self.stili.testo(), self.tema
        ov("xl/workbook.xml", "officedocument.spreadsheetml.sheet.main")
        ov("xl/styles.xml", "officedocument.spreadsheetml.styles")
        ov("xl/theme/theme1.xml", "officedocument.theme")
        parti["docProps/core.xml"] = (f'{TESTA}<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/" '
                                      f'xmlns:dcterms="http://purl.org/dc/terms/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"><dc:title>{esc(self.titolo)}</dc:title><dc:subject>{esc(self.soggetto)}</dc:subject>'
                                      "<dc:creator>EuGEnio – eugenio.statocritico.it</dc:creator></cp:coreProperties>")
        ov("docProps/core.xml", "package.core-properties")
        ct_xml = f'{TESTA}<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">{"".join(ct)}</Types>'
        radice = rels(rel("rId1", "officeDocument", "xl/workbook.xml") + '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>')
        with zipfile.ZipFile(percorso, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            for nome, testo in [("[Content_Types].xml", ct_xml), ("_rels/.rels", radice), *parti.items()]:
                i = zipfile.ZipInfo(nome, (2026, 1, 1, 0, 0, 0))     # data fissa: stesso ingresso, stesso file
                i.compress_type = zipfile.ZIP_DEFLATED
                z.writestr(i, testo)
