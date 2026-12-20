"""(20/12/2026) Shapefile con due campi dallo stesso nome (nomi tagliati a 10 caratteri), come le zone umide del PIT
toscano (Lett_i_zone_umide, «AP_RAMSAR_» due volte): la lettura non deve fermarsi, i campi ripetuti si saltano."""
import pytest

pyogrio = pytest.importorskip("pyogrio")
shapely = pytest.importorskip("shapely")

from fv_vincoli import scaricatori as S  # noqa: E402


def _shp_con_campi_doppi(cartella):
    import numpy as np
    from shapely.geometry import box
    p = cartella / "umide.shp"
    geom = np.array([shapely.to_wkb(box(1600000, 4800000, 1600100, 4800100))], dtype=object)
    pyogrio.raw.write(p, geom, [np.array(["Padule"], dtype=object), np.array(["si"], dtype=object),
                                np.array(["no"], dtype=object)],
                      fields=["NOME", "AP_RAMSAR_", "AP_RAMSAZZ"], geometry_type="Polygon", crs="EPSG:3003",
                      driver="ESRI Shapefile", encoding="UTF-8")
    dbf = p.with_suffix(".dbf")
    b = bytearray(dbf.read_bytes())
    # descrittori dei campi da 32 byte dopo l'intestazione di 32: il terzo campo prende il nome del secondo
    terzo = 32 + 2 * 32
    assert bytes(b[terzo:terzo + 10]) == b"AP_RAMSAZZ"
    b[terzo:terzo + 10] = b"AP_RAMSAR_"
    dbf.write_bytes(bytes(b))
    return p


def test_campi_ripetuti_saltati_senza_errore(tmp_path, caplog):
    p = _shp_con_campi_doppi(tmp_path)
    assert S.colonne_senza_doppioni(p) == ["NOME"]
    righe = list(S.leggi_vettoriale(p))
    assert len(righe) == 1
    g, a = righe[0]
    assert a == {"NOME": "Padule"} and 10.0 < g.centroid.x < 14.0      # riproiettato in EPSG:4326
    assert "AP_RAMSAR_" in caplog.text


def test_senza_doppioni_nessun_filtro(tmp_path):
    import numpy as np
    from shapely.geometry import box
    p = tmp_path / "ok.shp"
    pyogrio.raw.write(p, np.array([shapely.to_wkb(box(0, 0, 1, 1))], dtype=object), [np.array(["a"], dtype=object)],
                      fields=["NOME"], geometry_type="Polygon", crs="EPSG:4326", driver="ESRI Shapefile")
    assert S.colonne_senza_doppioni(p) is None
