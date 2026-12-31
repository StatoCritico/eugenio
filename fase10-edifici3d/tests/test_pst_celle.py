"""Regola Piemonte (31/12/2026): altezze del BDTRE solo dove il PST ha un riquadro rilevato."""
import json

import pytest
from pyproj import Transformer

from edifici3d import pst_celle as P


def test_celle_di_torino():
    """Celle guardate a mano nel quadro del MASE: 7,67–7,68 E 45,07–45,08 N rilevata; 7,65–7,67 E 45,04–45,06 N no."""
    assert P.rilevata(7.675, 45.075) and P.rilevata(7.67, 45.07)                 # anche l'angolo sud-ovest
    assert not P.rilevata(7.665, 45.055) and not P.rilevata(7.645, 45.045)
    d = json.loads(P.FILE.read_text(encoding="utf-8"))
    assert d["celle"] == sum(b - a + 1 for t in d["righe"].values() for a, b in t)


def test_fuori_dal_rettangolo_e_un_errore():
    with pytest.raises(ValueError, match="fuori dalle celle"):
        P.rilevata(11.34, 44.49)


def test_dubbi_nella_forma_del_lettore_eubucco():
    t = Transformer.from_crs("EPSG:4326", "EPSG:32632", always_xy=True)
    x, y = zip(t.transform(7.675, 45.075), t.transform(7.665, 45.055))
    assert P.dubbi_senza_pst(x, y) == [None, P.MOTIVO] and P.dubbi_senza_pst([], []) == []
