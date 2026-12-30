"""Il modello pubblicato, riempito come fa la pagina e ricalcolato con LibreOffice, dà i risultati del motore. Uso: python3 tests/test_riempimento.py"""
import datetime as dt
import json
import os
import subprocess
import sys
import tempfile

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [QUI, os.path.dirname(QUI)]
import test_foglio as T  # noqa: E402
import costruisci_piano as CP  # noqa: E402
import verifica as V  # noqa: E402


def main():
    male = 0
    for nome in ("modello_pubblico", "dati_gme", "tutte_economico"):
        c = T.varianti_nuove()[nome]; c["campi"]["FestaExtra"] = "2025-10-04"          # data come testo, come la dà la pagina
        with tempfile.TemporaryDirectory() as t:
            j, f = os.path.join(t, "c.json"), os.path.join(t, "x.xlsx"); json.dump(c, open(j, "w"), default=lambda x: x.strftime("%Y-%m-%d"))
            p = subprocess.run(["node", os.path.join(QUI, "riempi.js"), j, f], capture_output=True, text=True)
            if p.returncode: print("MALE", nome, p.stderr[-500:]); male += 1; continue
            mb = os.path.getsize(f) / 1e6; val = CP.valori_ricalcolati(f); D = val["Dati"]
            i = next(k for k, r in enumerate(D) if r[1] == "Controllo: risultati della pagina e del foglio"); righe = D[i + 2:i + 17]
            err = [(s, r, x) for s, w in val.items() for r, v in enumerate(w) for x in v if isinstance(x, str) and x.startswith("#")]
            q = [(r[1], r[2], r[4], r[5]) for r in righe]; ok = not err and len(q) == 15 and all(x[3] == "uguale" for x in q)
            print("ok  " if ok else "MALE", nome, f"{mb:.1f} MB, errori {len(err)}", err[:3], [x for x in q if x[3] != "uguale"], q[9][:3], flush=True); male += not ok
    return male


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
