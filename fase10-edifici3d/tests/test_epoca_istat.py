"""Epoca per sezione ISTAT 2011 (31/12/2026): dai confini e dalla tabella della fase 7 all'archivio della rotta del server."""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from test_piani import LAT, LON, _confini  # noqa: E402

from edifici3d import __main__ as M, epoca_istat as EI  # noqa: E402


def _tabella(f: Path) -> Path:
    con = sqlite3.connect(f)
    con.execute(f"CREATE TABLE sezioni_istat_2011 (sez INTEGER PRIMARY KEY, {', '.join(c + ' INTEGER' for c in EI.CLASSI)})")
    con.execute("INSERT INTO sezioni_istat_2011 VALUES (990140000001, 0, 0, 5, 40, 12, 3, 0, 0, 0)")
    con.commit()
    con.close()
    return f


def test_archivio_e_comando(tmp_path, capsys):
    pytest.importorskip("pyogrio")
    conf, tab, out = _confini(tmp_path), _tabella(tmp_path / "s.sqlite"), tmp_path / "istat" / "epoca_sezioni.sqlite"
    assert M.main(["epoca-istat", "--istat", str(tab), "--confini", str(conf), "--uscita", str(out)]) == 0
    assert '"sezioni": 2' in capsys.readouterr().out and not out.with_suffix(".tmp").exists()
    con = sqlite3.connect(out)
    r = con.execute("SELECT sez, E11, length(geom) FROM sezioni ORDER BY sez").fetchall()
    assert [x[0] for x in r] == ["0990140000001", "0990140000002"] and r[0][1] == 40 and r[1][1] == 0 and r[0][2] > 50
    x0, x1 = con.execute("SELECT x0, x1 FROM indice WHERE id = 1").fetchone()
    con.close()
    assert x0 < LON <= x1 + 1e-4 and LAT > 40


def test_senza_confini(tmp_path):
    (tmp_path / "vuota").mkdir()
    with pytest.raises(FileNotFoundError):
        EI.prepara(_tabella(tmp_path / "s.sqlite"), tmp_path / "vuota", tmp_path / "x.sqlite")
