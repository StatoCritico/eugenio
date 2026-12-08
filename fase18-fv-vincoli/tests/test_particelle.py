

def test_richiesta_non_valida_riprova_con_pagine_piu_piccole():
    """08/12/2026 (Paolo, Forlì foglio 137): per alcuni riquadri l'Agenzia risponde sempre «Richiesta non valida» a COUNT=1000
    e risponde bene a COUNT=100: si riprova con pagine più piccole invece di fermarsi."""
    from fv_vincoli import particelle as P
    chieste = []
    vuota = '<?xml version="1.0"?><wfs:FeatureCollection numberMatched="0"></wfs:FeatureCollection>'
    errore = '<?xml version="1.0"?><ServiceExceptionReport><ServiceException code="InvalidFormat">Richiesta non valida</ServiceException></ServiceExceptionReport>'

    def wfs(p):
        chieste.append(int(p["COUNT"]))
        return errore if int(p["COUNT"]) > 100 else vuota
    assert P._tutte(wfs, "CadastralParcel", 44.23, 11.99, 44.25, 12.01) == [vuota]
    assert chieste == [1000, 1000, 100]
