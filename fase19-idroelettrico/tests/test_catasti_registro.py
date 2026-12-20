"""Registro dei catasti regionali: «tutti» prende solo i moduli con la licenza confermata."""
from idro import catasti as C


def test_tutti_senza_licenze_da_confermare():
    mod = C.moduli()
    tutti = C.scelta("tutti")
    for nome, m in mod.items():
        assert (nome in tutti) == C.confermata(m), nome
        assert m.FONTE == f"cat_{nome}" and m.ATTRIBUZIONE and m.URL and callable(m.scarica) and callable(m.leggi)
    if "fvg" in mod and not C.confermata(mod["fvg"]):
        assert C.scelta("fvg") == {"fvg": "scarica"}          # nominato uno per uno sì


def test_pratiche_diverse_della_stessa_fonte_non_si_fondono():
    from idro import impianti as I
    a = I._elemento("cat_calabria", "1", "centrale", 16.40, 39.05, "Derivazione 04/CZ_2016 – Cerva", pratica="04/CZ_2016")
    b = I._elemento("cat_calabria", "2", "centrale", 16.41, 39.05, "Derivazione 05/CZ_2016 – Cerva", pratica="05/CZ_2016")
    c = I._elemento("rse", "9", "centrale", 16.4005, 39.05, "Cerva", potenza_mw=0.3)
    gruppi = [g for g in I.fondi([a, b, c]) if g["tipo"] == "centrale"]
    assert len(gruppi) == 2                                       # RSE si fonde con una delle due, non le unisce
