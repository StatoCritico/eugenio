"""Ricalcolo con LibreOffice e lettura dei risultati, senza riscrivere il file di partenza."""
from __future__ import annotations

import html
import re
import shutil
import subprocess
import tempfile
import time
import zipfile
from pathlib import Path

from xl import numero

ERRORI = ("#REF!", "#DIV/0!", "#VALUE!", "#NAME?", "#N/A", "#NUM!", "#NULL!", "Err:")


def ricalcola(percorso: Path, formato: str = "xlsx", limite: int = 600) -> tuple[Path, float]:
    """Copia ricalcolata (o PDF) in una cartella temporanea e secondi impiegati."""
    fuori = Path(tempfile.mkdtemp(prefix="foglio_fv_"))
    t = time.time()
    subprocess.run(["soffice", f"-env:UserInstallation={(fuori / 'profilo').as_uri()}", "--headless", "--convert-to", formato, "--outdir", str(fuori), str(percorso)],
                   check=True, capture_output=True, timeout=limite)
    shutil.rmtree(fuori / "profilo", ignore_errors=True)
    f = fuori / (Path(percorso).stem + "." + formato)
    if not f.exists():
        raise SystemExit("LibreOffice non ha prodotto il file")
    return f, time.time() - t


def valori(percorso: Path) -> dict[str, dict[tuple[int, int], object]]:
    """{foglio: {(riga, colonna): valore}} di tutte le celle piene."""
    z = zipfile.ZipFile(percorso)
    wb = z.read("xl/workbook.xml").decode()
    rel = dict(re.findall(r'<Relationship Id="(\w+)"[^>]*?Target="([^"]+)"', z.read("xl/_rels/workbook.xml.rels").decode()))
    testi = []
    if "xl/sharedStrings.xml" in z.namelist():
        testi = [html.unescape("".join(re.findall(r"<t[^>]*>(.*?)</t>", s, re.S))) for s in re.findall(r"<si>(.*?)</si>", z.read("xl/sharedStrings.xml").decode(), re.S)]
    fuori = {}
    for nome, rid in re.findall(r'<sheet name="([^"]+)"[^>]*?r:id="(\w+)"', wb):
        d = fuori[nome] = {}
        x = z.read("xl/" + rel[rid].removeprefix("/xl/")).decode()
        for m in re.finditer(r'<c r="([A-Z]+)(\d+)"([^>/]*)>(.*?)</c>', x, re.S):
            t = re.search(r'\bt="(\w+)"', m[3])
            t = t[1] if t else "n"
            if t == "inlineStr":
                d[(int(m[2]), numero(m[1]))] = html.unescape("".join(re.findall(r"<t[^>]*>(.*?)</t>", m[4], re.S)))
                continue
            v = re.search(r"<v>(.*?)</v>", m[4], re.S)
            if not v:
                continue
            v = v[1]
            d[(int(m[2]), numero(m[1]))] = testi[int(v)] if t == "s" else html.unescape(v) if t in ("str", "e") else bool(int(v)) if t == "b" else float(v)
    return fuori


def errori(v: dict) -> list[str]:
    from xl import lettera
    return [f"{f}!{lettera(k)}{r} {x}" for f, d in v.items() for (r, k), x in d.items() if isinstance(x, str) and x.startswith(ERRORI)]
