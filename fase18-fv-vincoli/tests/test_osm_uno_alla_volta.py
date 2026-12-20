"""(20/12/2026) Scaricamento OpenStreetMap: indirizzo nuovo di Geofabrik, un solo «scarica» per cartella, data
dell'estratto letta prima del filtro."""
import os

import pytest

from fv_vincoli import strati_infrastrutture as S


def test_indirizzo_nuovo_geofabrik():
    assert S.URL_GEOFABRIK == "https://download.geofabrik.de/europe/italy/italy-latest.osm.pbf"


def test_secondo_scarica_si_ferma(tmp_path):
    blocco = tmp_path / "italy-latest.osm.pbf.blocco"
    with S._uno_alla_volta(blocco):
        with pytest.raises(S.GiaInCorso, match="FV_VINCOLI_TMP"):
            with S._uno_alla_volta(blocco):
                pass
    assert not blocco.exists()
    with S._uno_alla_volta(blocco):        # finito il primo, si può ripartire
        pass


def test_estratto_sparito_durante_il_filtro(tmp_path, monkeypatch):
    pbf = tmp_path / "italy-latest.osm.pbf"
    pbf.write_bytes(b"x")
    os.utime(pbf, (1_766_000_000, 1_766_000_000))
    visto = {}

    def filtra(x, r):
        x.unlink()                           # come il 19-20/12: un altro processo lo cancella
        r.write_bytes(b"")

    def costruisci_da_oggetti(oggetti, dest, fonte, url, edizione, strati):
        visto["edizione"] = edizione
        return {"ok": 1}

    monkeypatch.setattr(S, "filtra_pbf", filtra)
    monkeypatch.setattr(S, "oggetti_pbf", lambda r: iter(()))
    monkeypatch.setattr(S, "costruisci_da_oggetti", costruisci_da_oggetti)
    assert S.costruisci(tmp_path / "dest", pbf, tmp=tmp_path) == {"ok": 1}
    assert visto["edizione"] == "2025-12-17"
