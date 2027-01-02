"""indicatori() e superfici() di modello.py (shapely) e di edifici_calcoli.js (node) sugli stessi edifici (02/01/2027): tetti, quote del
terreno, cortili, corpi uno sopra l'altro, edifici ruotati, più un giro di forme a caso. I casi semplici sono anche calcolati a mano."""
from __future__ import annotations

import json
import math
import random
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from shapely.affinity import rotate
from shapely.geometry import Polygon, box

QUI = Path(__file__).resolve().parent
sys.path.insert(0, str(QUI.parent))
from edifici3d import modello as M  # noqa: E402

JS = QUI.parents[1] / "fase5-sito" / "sito" / "edifici_calcoli.js"
senza_node = pytest.mark.skipif(not shutil.which("node"), reason="node non installato")


def c(i, g, h, colmo=None, tetto="piano", quota=None, ed="E", piani=None):
    return M.Corpo(id=str(i), edificio=ed, sagoma=g, quota_terreno=quota, gronda=h, colmo=colmo, tetto=tetto, piani=piani, uso="residenziale")


def sito(casi):
    def j(x):
        return {"id": x.id, "edificio": x.edificio, "ring": [list(p) for p in x.sagoma.exterior.coords], "buchi": [[list(p) for p in r.coords] for r in x.sagoma.interiors],
                "gronda": x.gronda, "colmo": x.colmo, "tetto": x.tetto, "piani": x.piani, "uso": x.uso, **({} if x.quota_terreno is None else {"quota": x.quota_terreno})}
    dati = [{"corpi": [j(x) for x in a], "vicini": [j(x) for x in b]} for a, b in casi]
    prova = ("const E = require(process.argv[1]), D = JSON.parse(require('fs').readFileSync(0, 'utf8'));"
             "console.log(JSON.stringify(D.map((d) => ({ ...E.indicatori(d.corpi, d.vicini, { dettaglio: true }), lorda: E.superfici(d.corpi).superficie_lorda.valore }))));")
    r = subprocess.run(["node", "-e", prova, str(JS)], input=json.dumps(dati), capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def confronta(casi):
    for n, ((corpi, vicini), js) in enumerate(zip(casi, sito(casi))):
        e = M.Edificio("E", corpi)
        py = M.indicatori(e, vicini)
        for k, v in py.items():
            if isinstance(v, dict):
                assert js[k] == pytest.approx(v, rel=1e-6, abs=1e-5), (n, k)
            elif isinstance(v, bool):
                assert js[k] is v, (n, k)
            else:
                assert js[k] == pytest.approx(v, rel=1e-6, abs=1e-5), (n, k)
        assert js["lorda"] == pytest.approx(e.superfici()["superficie_lorda"].valore, rel=1e-6), n
        # le righe della scheda sommano ai totali
        aria = sum(x["area"] for x in js["voci"] if x["confine"] == "aria")
        assert aria == pytest.approx(py["pareti_esposte"] + py["superficie_tetti"], rel=1e-4, abs=0.1), n
        assert sum(x["area"] for x in js["voci"] if x["tipo"] == "pavimento") == pytest.approx(py["superficie_pavimento_terra"], rel=1e-4, abs=0.1), n


ELLE = Polygon([(0, 0), (20, 0), (20, 8), (8, 8), (8, 18), (0, 18)])
CASI = {
    "scatola": ([c(1, box(0, 0, 20, 10), 9)], []),
    "capanna": ([c(1, box(0, 0, 20, 10), 6, 9, "capanna")], []),
    "una falda": ([c(1, box(0, 0, 20, 10), 6, 9, "monofalda")], []),
    "padiglione": ([c(1, box(0, 0, 20, 10), 6, 9, "padiglione")], []),
    "elle": ([c(1, ELLE, 7)], []),
    "capanna ruotata": ([c(1, rotate(box(0, 0, 20, 10), 27), 6, 8.5, "capanna")], []),
    "cortile": ([c(1, Polygon(box(0, 0, 30, 30).exterior.coords, [list(box(10, 10, 20, 20).exterior.coords)]), 10)], []),
    "pendio fra corpi": ([c(1, box(0, 0, 10, 10), 9, quota=0.0), c(2, box(10, 0, 20, 10), 9, quota=3.0)], []),
    "vicino più su": ([c(1, box(0, 0, 10, 10), 9, quota=10.0)], [c("v", box(10, 0, 20, 10), 6, quota=15.0, ed="V")]),
    "vicino sotto terra": ([c(1, box(0, 0, 10, 10), 9, quota=10.0)], [c("v", box(10, 0, 20, 10), 4, quota=2.0, ed="V")]),
    "quota ignota": ([c(1, box(0, 0, 10, 10), 9)], [c("v", box(10, 0, 20, 10), 6, quota=50.0, ed="V")]),
    "stessa pianta": ([c(1, box(0, 0, 20, 10), 6), c(2, box(0, 0, 20, 10), 9)], []),
    "torre sul basso": ([c(1, box(0, 0, 20, 10), 6), c(2, box(5, 2, 10, 7), 15)], []),
    "a metà": ([c(1, box(0, 0, 20, 10), 6), c(2, box(13.3, -4, 27, 7.7), 12.5)], [c("v", box(27, 0, 40, 5), 20, ed="V")]),
    "torre ruotata": ([c(1, rotate(box(0, 0, 30, 12), 33, origin=(0, 0)), 7), c(2, rotate(box(4, 3, 13, 9), 33, origin=(0, 0)), 16, 18, "capanna")], []),
    "pari altezza": ([c(1, box(0, 0, 12, 10), 9), c(2, box(8, 0, 20, 10), 9)], []),
}


def test_casi_a_mano():
    ind = {k: M.indicatori(M.Edificio("E", a), b) for k, (a, b) in CASI.items()}
    v = lambda k, *n: [ind[k][x] for x in n]                                   # noqa: E731
    assert v("una falda", "volume_lordo", "superficie_tetti", "pareti_esposte") == pytest.approx([1500, 20 * math.hypot(10, 3), 360 + 30 + 60])
    assert v("capanna", "volume_sottotetto", "pareti_sopra_gronda") == pytest.approx([300, 30])
    assert v("elle", "volume_lordo", "pareti_esposte", "perimetro_esposto") == pytest.approx([240 * 7, 76 * 7, 76])
    assert v("cortile", "volume_lordo", "pareti_esposte") == pytest.approx([8000, 1600])
    assert v("vicino più su", "pareti_in_comune_con_vicini", "pareti_esposte") == pytest.approx([90, 270])     # la gronda del vicino è a 11 m dal nostro terreno
    assert v("vicino sotto terra", "pareti_in_comune_con_vicini", "perimetro_esposto") == pytest.approx([0, 40])
    assert v("quota ignota", "pareti_in_comune_con_vicini") == pytest.approx([60])
    # la torre (15 m) esce dal corpo basso (6 m): volume 175 × 6 + 25 × 15, pareti 60 × 6 + 20 × 9, contatto interno 20 × 6
    assert v("torre sul basso", "volume_lordo", "pareti_esposte", "superficie_tetti", "pareti_in_comune_tra_corpi") == pytest.approx([1425, 540, 200, 120])
    assert v("stessa pianta", "volume_lordo", "pareti_esposte", "superficie_pavimento_terra") == pytest.approx([1800, 540, 200])
    assert v("pari altezza", "volume_lordo", "pareti_esposte") == pytest.approx([1800, 540])
    # superficie lorda: 175 m² × 2 piani + 25 m² × 4 piani
    assert M.Edificio("E", CASI["torre sul basso"][0]).superfici()["superficie_lorda"].valore == pytest.approx(450)


@senza_node
def test_python_e_sito_uguali():
    confronta(list(CASI.values()))


@senza_node
def test_python_e_sito_uguali_su_forme_a_caso():
    random.seed(20270102)
    casi = []
    for _ in range(60):
        g, corpi = random.uniform(0, 90), []
        for i in range(random.randint(1, 4)):
            x, y = random.uniform(0, 25), random.uniform(0, 25)
            p = rotate(box(x, y, x + random.uniform(5, 20), y + random.uniform(4, 15)), g, origin=(0, 0))
            h = random.uniform(3, 20)
            t = random.choice(["piano", "capanna", "monofalda", "padiglione"])
            corpi.append(c(i, p, h, None if t == "piano" else h + random.uniform(1, 4), t, random.choice([None, 0.0, random.uniform(0, 3)])))
        casi.append((corpi, [c("v", rotate(box(-10, 0, 0, 12), g, origin=(0, 0)), 8, ed="V", quota=1.0)]))
    confronta(casi)
