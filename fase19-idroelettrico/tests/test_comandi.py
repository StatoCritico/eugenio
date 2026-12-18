"""Riga di comando `python -m idro` (agente B): rete, salti e profilo sul DTM sintetico."""
from __future__ import annotations

import json

from idro.__main__ import main


def test_comandi_rete_salti_profilo(tmp_path, dtm_tif, bacini_geojson, capsys):
    dest, lavoro = tmp_path / "dati", tmp_path / "lavoro"
    comune = ["--hydrobasins", str(bacini_geojson), "--regione", "prova", "--dtm", str(dtm_tif), "--riquadro",
              "10,44,13,45", "--dest", str(dest), "--lavoro", str(lavoro), "--area-min", "0.05"]
    assert main(["rete", *comune, "--limite", "1"]) == 0
    r = json.loads(capsys.readouterr().out)
    assert r["mancano"] == 1
    assert main(["rete", *comune]) == 0
    r = json.loads(capsys.readouterr().out)
    assert r["mancano"] == 0 and r["tratti"] > 0
    archivio = str(dest / "rete_prova.sqlite")
    assert main(["salti", "--archivio", archivio, "--riquadro", "10,44,13,45", "--q-specifica", "0.01"]) == 0
    s = json.loads(capsys.readouterr().out)
    assert s["B"] and "portata di prova" in s["nota"]
    da, a = s["B"][0]["nodi"]
    assert main(["profilo", "--archivio", archivio, "--da", str(da), "--a", str(a)]) == 0
    p = json.loads(capsys.readouterr().out)
    assert p["salto_m"] == s["B"][0]["salto_m"]
