"""Prepara dati/griglia_er.json per lo strumento guidato (si rilancia solo se cambia il portale o l'edizione). 31/12/2026

  python genera_dati.py --quadri quadriraster.js --corpi dbtr_uvl_2021_eubucco.sqlite --dbsn cartella_gpkg

`quadriraster.js` è il file pubblico dei quadri d'unione che la pagina del Geoportale carica da sola. Per ogni cella di
1 km (EPSG:7791) scrive quante UVL ci si aspetta (edizione 2021, da EUBUCCO; nei comuni che lì mancano una stima dalle
sagome DBSN) e in quali comuni stanno; per ogni foglio 1:50.000 l'area e i comuni toccati."""
import argparse
import json
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path

QUI = Path(__file__).resolve().parent
sys.path.insert(0, str(QUI.parents[1]))
LIMITE_KM2 = 653                # «LimiteComunale (653 Kmq)» accanto a EDI_GPG nella pagina, letto il 31/12/2026
SENZA_2021 = {"099030", "099031"}  # Montecopiolo e Sassofeltrio: passati dalle Marche nel 2021, non sono nell'edizione 2021
UVL_PER_SAGOMA = 1.05           # rapporto prudente per la stima nei due comuni


def main():
    import numpy as np
    import shapely
    from edifici3d import dbsn as DB, dividi as DV
    a = argparse.ArgumentParser()
    a.add_argument("--quadri", type=Path, required=True)
    a.add_argument("--corpi", type=Path, required=True)
    a.add_argument("--dbsn", type=Path, required=True)
    a.add_argument("--uscita", type=Path, default=QUI / "dati" / "griglia_er.json")
    a = a.parse_args()
    t = a.quadri.read_text(encoding="utf-8")
    i = t.index("'Quadro50000'")
    j = t.find("'Quadro", i + 5)
    fogli = {k: shapely.from_wkt(w) for k, w in
             re.findall(r"'([^']+)'\s*:\s*\{\s*'wkt'\s*:\s*'([^']+)'", t[i:j if j > 0 else len(t)])}
    comuni = DV.confini("08")
    ix = {c[0]: n for n, c in enumerate(comuni)}
    alb = shapely.STRtree([c[2] for c in comuni])

    def comune(p):
        out = np.full(len(p), -1)
        x, y = alb.query(p, predicate="within")
        out[x] = y
        for k in np.where(out < 0)[0]:
            out[k] = alb.nearest(p[k])
        return out

    celle = defaultdict(Counter)
    con = sqlite3.connect(a.corpi)
    b = np.array(con.execute("SELECT (x0 + x1) / 2, (y0 + y1) / 2 FROM corpi_rtree").fetchall())
    for (x, y), c in zip(b, comune(shapely.points(b))):
        celle[f"{int(x // 1000)}_{int(y // 1000)}"][int(c)] += 1
    from pyproj import Transformer
    tr = Transformer.from_crs("EPSG:4326", "EPSG:7791", always_xy=True)
    manca, stima = Counter(), defaultdict(Counter)
    for f in sorted(a.dbsn.glob("??.gpkg")):
        con = sqlite3.connect(f)
        r = con.execute("SELECT geom, h_regionale IS NULL FROM edifici").fetchall()
        e = np.array([DB.da_blob(g)[1] for g, _ in r])
        x, y = tr.transform((e[:, 0] + e[:, 1]) / 2, (e[:, 2] + e[:, 3]) / 2)
        for xx, yy, c, (_, n) in zip(x, y, comune(shapely.points(x, y)), r):
            k = f"{int(xx // 1000)}_{int(yy // 1000)}"
            manca[k] += n
            if comuni[c][0] in SENZA_2021:
                stima[k][int(c)] += 1
    for k, v in stima.items():
        for c, n in v.items():
            celle[k][c] = max(celle[k][c], round(n * UVL_PER_SAGOMA))
    fg, preso = {}, {}
    for k, g in fogli.items():
        x0, y0, x1, y1 = g.bounds
        dentro = [f"{x}_{y}" for x in range(int(x0 // 1000), int(x1 // 1000) + 1) for y in range(int(y0 // 1000), int(y1 // 1000) + 1)
                  if g.contains(shapely.Point(x * 1000 + 500, y * 1000 + 500))]
        for z in dentro:
            preso[z] = k
        fg[k] = {"km2": round(g.area / 1e6, 1)}
    for z in celle:                       # celle col centro appena fuori da ogni foglio
        if z not in preso:
            p = shapely.Point(*(int(v) * 1000 + 500 for v in z.split("_")))
            preso[z] = min(fogli, key=lambda k: fogli[k].distance(p))
    for k, d in fg.items():
        cc = [z for z in celle if preso[z] == k]
        n = Counter()
        for z in cc:
            n.update(celle[z])
        d.update(uvl=sum(n.values()), senza_altezza=sum(manca[z] for z in cc), comuni=[c for c, _ in n.most_common()])
        assert d["km2"] <= LIMITE_KM2, (k, d["km2"])
    out = {"edizione": "31/12/2026", "limite_km2": LIMITE_KM2, "richieste_giorno": 10,
           "comuni": [[c[0], c[1]] for c in comuni], "fogli": {k: v for k, v in fg.items() if v["uvl"]},
           "celle": {z: [preso[z], [[c, n] for c, n in v.items()]] for z, v in sorted(celle.items())}}
    a.uscita.parent.mkdir(exist_ok=True)
    a.uscita.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(len(out["fogli"]), "fogli,", len(celle), "celle,", sum(d["uvl"] for d in out["fogli"].values()), "UVL attese")


if __name__ == "__main__":
    main()
