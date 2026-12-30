"""Ricava dal foglio originale di Paolo Bianco («programma PV RN v2.xls», convertito in .xlsx) l'ossatura del foglio PV:
celle, stili, colonne, commenti, stampa e grafici, SENZA dati. Si usa una volta sola e solo in locale: l'originale contiene
consumi reali e temperature CTI e non sta nel repository.

Uso:  python -I estrai_ossatura.py cartella_xlsx_estratta     → riscrive ossatura/

Passa solo ciò che è scritto qui: testi, formule e le costanti di struttura (numeri di mese, giorni, ore, anni). Ogni altro numero
si scarta e viene elencato a video.
"""
from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path

USCITA = Path(__file__).resolve().parent / "ossatura"
ULTIMA_SX, ULTIMA_DX = 482, 3                       # righe con contenuto a sinistra (A:S) e intestazioni a destra (T:BF)
DOPPI = {"chart24.xml", "chart25.xml"}              # grafici uguali e sovrapposti ad altri due


def _in(colonna: str, prima: int, ultima: int) -> set[str]:
    return {f"{colonna}{r}" for r in range(prima, ultima + 1)}


STRUTTURA = (_in("B", 43, 54) | _in("C", 43, 54) | _in("C", 59, 59) | _in("B", 60, 71) | _in("B", 77, 88) | _in("B", 93, 104)
             | _in("B", 108, 119) | _in("B", 124, 135) | _in("H", 163, 174) | _in("H", 177, 188) | _in("H", 191, 202)
             | _in("M", 242, 267) | _in("G", 283, 481) | {"P228", "R228", "P229", "P231", "R231", "P232", "P234", "R234"})


def colonna(c: str) -> int:
    n = 0
    for x in c:
        n = n * 26 + ord(x) - 64
    return n


def senza_cache(x: str) -> str:
    """Toglie dai grafici i valori salvati e sistema due difetti della conversione da .xls."""
    x = re.sub(r"<c:(num|str)Cache>.*?</c:\1Cache>", "", x, flags=re.S)
    # nomi di serie scritti come testo: forma che Excel riconosce
    x = re.sub(r"<c:tx><c:strRef><c:f>&quot;(.*?)&quot;</c:f></c:strRef></c:tx>", r"<c:tx><c:v>\1</c:v></c:tx>", x)
    if "<c:barChart>" in x:                         # nel .xls le barre stanno «tra» le tacche (record CatSerRange)
        x = x.replace('<c:crossBetween val="midCat"/>', '<c:crossBetween val="between"/>')
    return x


def main(base: Path) -> None:
    xl = base / "xl"
    testi = [html.unescape("".join(re.findall(r"<t[^>]*>(.*?)</t>", s, re.S)))
             for s in re.findall(r"<si>(.*?)</si>", (xl / "sharedStrings.xml").read_text("utf-8"), re.S)]
    foglio = (xl / "worksheets" / "sheet1.xml").read_text("utf-8")
    celle, orarie, eccezioni, scartati = {}, {}, {}, []
    for riga in re.finditer(r'<row r="(\d+)"[^>]*?(?:/>|>(.*?)</row>)', foglio, re.S):
        r = int(riga[1])
        for m in re.finditer(r'<c r="([A-Z]+)\d+"((?: [a-z]+="[^"]*")*)(?:/>|>(.*?)</c>)', riga[2] or "", re.S):
            col, attr, dentro = m[1], m[2], m[3] or ""
            s = int(re.search(r's="(\d+)"', attr)[1])
            if colonna(col) >= 20 and r > ULTIMA_DX:
                if r == 4:
                    orarie[col] = s
                elif r <= 8763 and s != orarie[col]:
                    eccezioni[f"{col}{r}"] = s
                continue
            if r > ULTIMA_SX:
                continue
            f = re.search(r"<f([^>]*)>(.*?)</f>", dentro, re.S)
            v = re.search(r"<v>(.*?)</v>", dentro, re.S)
            if f:
                celle[f"{col}{r}"] = [s, "fa" if 't="array"' in f[1] else "f", html.unescape(f[2])]
            elif v and 't="s"' in attr:
                celle[f"{col}{r}"] = [s, "t", testi[int(v[1])]]
            elif v and f"{col}{r}" in STRUTTURA:
                celle[f"{col}{r}"] = [s, "n", float(v[1])]
            else:
                celle[f"{col}{r}"] = [s]
                if v:
                    scartati.append(f"{col}{r}")
    celle["D91"][2:] = ["Lungo per."]               # le due intestazioni della temperatura: la fonte ora è quella dei dati
    celle["E91"][2:] = ["Orari"]
    commenti = []
    c = (xl / "comments1.xml").read_text("utf-8")
    ancore = re.findall(r"<x:Anchor>(.*?)</x:Anchor>", (xl / "drawings" / "vmlDrawing1.vml").read_text("utf-8"))
    for i, m in enumerate(re.finditer(r'<comment ref="(\w+)".*?<text>(.*?)</text>', c, re.S)):
        commenti.append([m[1], html.unescape("".join(re.findall(r"<t[^>]*>(.*?)</t>", m[2], re.S))), ancore[i]])
    coda = foglio[foglio.index("</sheetData>") + 12:]
    pv = {"colonne": re.search(r"<cols>.*?</cols>", foglio, re.S)[0], "unioni": re.findall(r'<mergeCell ref="([^"]+)"', coda),
          "stampa": "".join(re.search(p, coda, re.S)[0] for p in (r"<printOptions[^>]*/>", r"<pageMargins[^>]*/>", r"<pageSetup[^>]*/>")),
          "interruzioni": re.search(r"<rowBreaks.*?</rowBreaks>", coda, re.S)[0], "area_stampa": "$B$1:$S$279", "filtro": "T1:BD8763",
          "orarie": orarie, "eccezioni": eccezioni, "commenti": commenti, "celle": celle}
    (USCITA / "grafici").mkdir(parents=True, exist_ok=True)
    (USCITA / "pv.json").write_text(json.dumps(pv, ensure_ascii=False, indent=0) + "\n", "utf-8")
    (USCITA / "stili.xml").write_text((xl / "styles.xml").read_text("utf-8"), "utf-8")
    (USCITA / "tema.xml").write_text((xl / "theme" / "theme1.xml").read_text("utf-8"), "utf-8")
    disegno = (xl / "drawings" / "drawing1.xml").read_text("utf-8")
    rel = dict(re.findall(r'Id="(\w+)"[^>]*?Target="\.\./charts/(\w+\.xml)"', (xl / "drawings" / "_rels" / "drawing1.xml.rels").read_text("utf-8")))
    n = 0

    def ancora(m):
        nonlocal n
        rid = re.search(r'r:id="(\w+)"', m[0])[1]
        if rel[rid] in DOPPI:
            return ""
        n += 1
        (USCITA / "grafici" / f"pv{n:02d}.xml").write_text(senza_cache((xl / "charts" / rel[rid]).read_text("utf-8")), "utf-8")
        a = re.sub(r'<xdr:cNvPr id="\d+"', f'<xdr:cNvPr id="{n + 1}"', m[0])
        return a.replace(f'r:id="{rid}"', f'r:id="rId{n}"')
    disegno = re.sub(r"<xdr:twoCellAnchor.*?</xdr:twoCellAnchor>", ancora, disegno, flags=re.S)
    (USCITA / "disegno_pv.xml").write_text(disegno, "utf-8")
    print(n, "grafici;", len(celle), "celle; numeri scartati:", ", ".join(scartati))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
