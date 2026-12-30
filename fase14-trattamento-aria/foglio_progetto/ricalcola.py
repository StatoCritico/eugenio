"""Ricalcolo con LibreOffice e risultati salvati nel file, senza farlo riscrivere a LibreOffice (rovinerebbe stili e grafico).

Come per gli altri fogli del sito: LibreOffice ricalcola una copia, qui si leggono i valori e si scrivono nelle celle con formula del
file di partenza; il resto del file non cambia di un byte.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
import zipfile
from html import escape
from pathlib import Path

from openpyxl import load_workbook

ERRORI = ("#REF!", "#DIV/0!", "#VALUE!", "#NAME?", "#N/A", "#NUM!", "#NULL!", "Err:")


def converti(file: list[Path], cartella: Path, formato: str = "xlsx", limite: int = 900) -> list[Path]:
    """Copie ricalcolate (o PDF) dei file in `cartella`, con un profilo di LibreOffice temporaneo."""
    profilo = Path(tempfile.mkdtemp(prefix="excel_lo_", dir=os.environ.get("TMPDIR")))
    cartella.mkdir(parents=True, exist_ok=True)
    try:
        subprocess.run(["soffice", f"-env:UserInstallation={profilo.as_uri()}", "--headless", "--norestore", "--calc", "--convert-to", formato, "--outdir", str(cartella), *map(str, file)],
                       check=True, capture_output=True, timeout=limite)
    finally:
        shutil.rmtree(profilo, ignore_errors=True)
    out = [cartella / f"{Path(f).stem}.{formato}" for f in file]
    mancano = [str(f) for f in out if not f.exists()]
    if mancano:
        raise RuntimeError(f"LibreOffice non ha prodotto {mancano[:3]}")
    return out


def valori(file: Path) -> dict[str, dict[str, object]]:
    wb = load_workbook(file, data_only=True)
    return {ws.title: {c.coordinate: c.value for r in ws.iter_rows() for c in r if c.value is not None} for ws in wb}


def errori(v: dict) -> list[str]:
    return [f"{f}!{c} {x}" for f, d in v.items() for c, x in d.items() if isinstance(x, str) and x.startswith(ERRORI)]


def salva_risultati(file: Path, v: dict) -> int:
    """Scrive in ogni cella con formula il risultato calcolato. Le celle le ha scritte openpyxl: <c r= s=><f>…</f><v/></c>."""
    nomi = load_workbook(file, read_only=True).sheetnames
    n = 0
    tmp = file.with_suffix(".tmp")
    with zipfile.ZipFile(file) as z, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as w:
        for i in z.infolist():
            dati = z.read(i)
            m = re.fullmatch(r"xl/worksheets/sheet(\d+)\.xml", i.filename)
            if m:
                celle = v[nomi[int(m[1]) - 1]]

                def metti(c):
                    nonlocal n
                    n += 1
                    x = celle.get(c[1], "")
                    attr = re.sub(r'\st="\w+"', "", c[2])
                    if isinstance(x, bool):
                        attr, x = attr + ' t="b"', str(int(x))
                    elif isinstance(x, (int, float)):
                        x = repr(x)
                    else:
                        attr, x = attr + ' t="str"', escape(str(x), quote=False)
                    return f'<c r="{c[1]}"{attr}>{c[3]}<v>{x}</v></c>'
                dati = re.sub(r'<c r="([A-Z]+\d+)"([^>]*)>(<f>.*?</f>)<v\s*/?>(?:</v>)?</c>', metti, dati.decode("utf-8"), flags=re.S).encode("utf-8")
            elif i.filename == "docProps/core.xml":                                 # openpyxl ci scrive l'ora del salvataggio
                dati = re.sub(rb"(<dcterms:modified[^>]*>)[^<]*", rb"\g<1>2026-01-01T00:00:00Z", dati)
            j = zipfile.ZipInfo(i.filename, (2026, 1, 1, 0, 0, 0))          # data fissa: stesso ingresso, stesso file
            j.compress_type = zipfile.ZIP_DEFLATED
            w.writestr(j, dati)
    tmp.replace(file)
    return n
