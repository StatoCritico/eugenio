"""Prova di riservatezza (solo in locale): cerca nei file pubblici i valori dell'originale (consumi, bollette, temperature e irradianza CTI, tabella ENEA).

Uso:  python -I riservatezza.py originale.xlsx FILE…     (file di testo, cartelle o .xlsx; negli .xlsx guarda tutto lo zip)
"""
from __future__ import annotations

import html
import re
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ricalcola  # noqa: E402

NUM = re.compile(r"(?<![\w.,-])-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?(?![\w])")


def serie_riservate(originale) -> dict[str, list]:
    v = ricalcola.valori(originale)
    p = v["PV"]
    col = lambda k: [p.get((r, k)) for r in range(4, 8764)]
    s = {"consumi AB": col(28), "irradianza AS": col(45), "temperatura AV": col(48), "consumi usati AC": col(29)}
    s["bollette"] = [p.get((r, 4)) for a in (43, 60, 77) for r in range(a, a + 12) if p.get((r, 4))]
    s["consumi mensili"] = [p.get((r, 5)) for a in (43, 60, 77) for r in range(a, a + 13)]
    s["medie CTI"] = [p.get((r, 5)) for r in range(93, 105)]
    s["ENEA"] = [x for (r, k), x in sorted(v["rad"].items()) if 4 <= r <= 1629 and 6 <= k <= 17]
    return s


def testi(percorso: Path):
    if percorso.is_dir():
        for f in sorted(percorso.rglob("*")):
            if f.is_file() and "__pycache__" not in f.parts:
                yield from testi(f)
    elif percorso.suffix == ".xlsx":
        z = zipfile.ZipFile(percorso)
        for n in z.namelist():
            yield f"{percorso.name}:{n}", html.unescape(z.read(n).decode("utf-8", "replace"))
    else:
        yield str(percorso), percorso.read_text("utf-8", "replace")


def prova(originale, percorsi) -> list[str]:
    S = serie_riservate(originale)
    # valori singoli abbastanza lunghi da non capitare per caso, e sequenze di 6 valori consecutivi per quelli corti
    lunghi = {}
    for n, v in S.items():
        for x in v if n != "medie CTI" else ():      # 12 medie: si cercano come sequenza, da sole coincidono per caso con altri numeri
            if isinstance(x, float) and len(f"{abs(x):.10g}".replace(".", "").strip("0")) >= (4 if n in ("bollette",) else 6):
                lunghi[f"{x:.6g}"] = n
    passi = {}
    for n, v in S.items():
        w = [f"{x:.4g}" if isinstance(x, float) else "" for x in v]
        for i in range(len(w) - 5):
            t = tuple(w[i:i + 6])
            y = v[i:i + 6]
            if len(set(t)) >= 4 and max(abs(a) for a in y if isinstance(a, float)) > 9:      # le file di piccoli interi capitano ovunque
                passi[t] = n
    trovati = []
    for nome, t in testi_unici(percorsi):
        for m in re.finditer(r"IT001E\d{8}", t):
            trovati.append(f"{nome}: testo «{m[0]}»")
        # valori di cella (<v>…</v>) oppure numeri del testo, nell'ordine in cui compaiono e colonna per colonna
        gruppi = {}
        if "<c r=" in t:
            for m in re.finditer(r'<c r="([A-Z]+)\d+"[^>/]*>(?:<f[^>]*?(?:/>|>[^<]*</f>))?<v>([^<]+)</v>', t):
                gruppi.setdefault(m[1], []).append(m[2])
            for m in re.finditer(r'<row [^>]*>(.*?)</row>', t):
                gruppi.setdefault("righe", []).extend(re.findall(r"<v>([^<]+)</v>", m[1]) if len(m[1]) < 20000 else [])
        else:
            gruppi["testo"] = [m[0] for m in NUM.finditer(t)]
        for g, w in gruppi.items():
            k = []
            for x in w:
                try:
                    k.append(f"{float(x):.4g}")
                    y = f"{float(x):.6g}"
                    if y in lunghi:
                        trovati.append(f"{nome} [{g}]: {y} ({lunghi[y]})")
                except ValueError:
                    k.append("")
            for i in range(len(k) - 5):
                t6 = tuple(k[i:i + 6])
                if t6 in passi:
                    trovati.append(f"{nome} [{g}]: sequenza {t6} ({passi[t6]})")
    return trovati


def testi_unici(percorsi):
    for p in percorsi:
        yield from testi(Path(p))


if __name__ == "__main__":
    r = prova(sys.argv[1], sys.argv[2:])
    print(len(r), "corrispondenze", *r[:40], sep="\n  ")
    sys.exit(bool(r))
