"""Tabella `sezioni_istat_2011` (10/12/2026): zip sintetico nello stesso formato di `dati-cpa_2011.zip` dell'ISTAT
(cartella «Sezioni di Censimento», un CSV per regione separato da «;», righe CRLF, testo latin-1), nessuna rete."""
from __future__ import annotations

import json
import sqlite3
import sys
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from territorio import istat_sezioni as IS  # noqa: E402

INTESTAZIONE = ("CODREG;REGIONE;CODPRO;PROVINCIA;CODCOM;COMUNE;PROCOM;SEZ2011;NSEZ;ACE;CODLOC;CODASC;P1;E1;E2;E3;E4;"
                + ";".join(f"E{i}" for i in range(5, 32)))


def _riga(reg, nome_reg, procom, nsez, comune, e: dict, sez2011=True):
    e = {"E3": sum(e.get(f"E{i}", 0) for i in (17, 18, 19, 20)), **e}
    valori = [str(e.get(f"E{i}", "")) for i in range(5, 32)]
    return ";".join([str(reg), nome_reg, str(procom // 1000), "Prov", str(procom % 1000), comune, str(procom),
                     str(procom * 10 ** 7 + nsez) if sez2011 else "", str(nsez), "0", "10001", "", "826", "9", "9",
                     str(e["E3"]), "0"] + valori)


def _zip(f: Path) -> Path:
    r08 = "\r\n".join([INTESTAZIONE,
                       _riga(8, "Emilia-Romagna", 99014, 1, "Rimini", {"E5": 4, "E6": 6, "E8": 2, "E12": 8, "E17": 1, "E18": 5, "E19": 3, "E20": 1}),
                       _riga(8, "Emilia-Romagna", 99014, 2, "Rimini", {"E17": 0, "E18": 0, "E19": 2, "E20": 7, "E16": 9}),
                       _riga(8, "Emilia-Romagna", 33001, 7, "Agazzano", {"E18": 3}, sez2011=False),   # SEZ2011 vuoto
                       ]) + "\r\n"
    r11 = "\r\n".join([INTESTAZIONE, _riga(11, "Marche", 41035, 12, "Montecopiolo", {"E17": 2, "E18": 1})]) + "\r\n"
    with zipfile.ZipFile(f, "w") as z:
        z.writestr("Sezioni di Censimento/R08_indicatori_2011_sezioni.csv", r08.encode("latin-1"))
        z.writestr("Sezioni di Censimento/R11_indicatori_2011_sezioni.csv", r11.encode("latin-1"))
        z.writestr("Sezioni di Censimento/tracciato_2011_sezioni.csv", "NOME_CAMPO;DEFINIZIONE\r\nE17;Edifici ad uso "
                   "residenziale con un piano\r\n".encode("latin-1"))
        z.writestr("Aree di Censimento/R08_indicatori_2011_areecensimento.csv", "CODREG;E17\r\n8;99\r\n")
    return f


def test_tabella(tmp_path):
    zf = _zip(tmp_path / "dati-cpa_2011.zip")
    r = IS.tabella(zf, tmp_path / "uscita")
    assert r["sezioni"] == 4 and r["per_regione"] == {"08": 3, "11": 1}
    con = sqlite3.connect(r["file"])
    cols = [x[1] for x in con.execute("PRAGMA table_info(sezioni_istat_2011)")]
    assert cols == ["sez", "procom", "regione", "E3"] + [f"E{i}" for i in range(5, 21)]
    righe = {x[0]: dict(zip(cols, x)) for x in con.execute("SELECT * FROM sezioni_istat_2011").fetchall()}
    a = righe[990140000001]
    assert (a["procom"], a["regione"], a["E3"], a["E5"], a["E6"], a["E7"], a["E12"]) == (99014, 8, 10, 4, 6, 0, 8)
    assert [a[f"E{i}"] for i in (17, 18, 19, 20)] == [1, 5, 3, 1]
    assert righe[990140000002]["E20"] == 7 and righe[990140000002]["E16"] == 9
    assert righe[330010000007]["E18"] == 3                                   # codice da PROCOM e NSEZ
    assert righe[410350000012]["regione"] == 11
    fonte = dict(con.execute("SELECT chiave, valore FROM fonte"))
    con.close()
    assert fonte["attribuzione"] == "Fonte: ISTAT, Censimento 2011, dati per sezione di censimento"
    assert fonte["licenza"] == "CC BY 4.0" and len(fonte["sha256_zip"]) == 64
    assert json.loads(fonte["variabili"])[-4:] == ["E17", "E18", "E19", "E20"]


def test_solo_alcune_regioni_e_zip_annidato(tmp_path):
    interno = _zip(tmp_path / "interno.zip")
    esterno = tmp_path / "esterno.zip"
    with zipfile.ZipFile(esterno, "w") as z:
        z.write(interno, "dati/dati-cpa_2011.zip")
    r = IS.tabella(esterno, tmp_path / "u", regioni=[11])
    assert r["sezioni"] == 1 and r["per_regione"] == {"11": 1}


def test_csv_senza_colonne(tmp_path):
    with pytest.raises(ValueError, match="E17"):
        list(IS.righe_csv(b"PROCOM;SEZ2011;E18\r\n1;10000001;3\r\n"))
    zf = tmp_path / "vuoto.zip"
    with zipfile.ZipFile(zf, "w") as z:
        z.writestr("altro.csv", "x")
    with pytest.raises(ValueError, match="nessun CSV"):
        IS.tabella(zf, tmp_path / "u")


def test_comando_e_scaricamento(tmp_path, capsys):
    """Comando con lo zip già scaricato; i confini con un client simulato (stesso nome dei file ISTAT)."""
    httpx = pytest.importorskip("httpx")
    zf = _zip(tmp_path / "dati-cpa_2011.zip")
    from territorio.__main__ import main
    assert main(["istat-sezioni-2011", "--dest", str(tmp_path / "d"), "--zip", str(zf)]) == 0
    assert json.loads(capsys.readouterr().out.strip().splitlines()[-1])["sezioni"] == 4
    chiesti = []

    def risponde(req):
        chiesti.append(str(req.url))
        return httpx.Response(200, content=b"PK\x05\x06" + b"\0" * 18)
    c = httpx.Client(transport=httpx.MockTransport(risponde))
    r = IS.prepara(tmp_path / "d2", zf, confini=True, regioni=[8], client=c)
    assert chiesti == ["https://www.istat.it/storage/cartografia/basi_territoriali/WGS_84_UTM/2011/R08_11_WGS84.zip"]
    assert Path(r["confini"][0]).name == "R08_11_WGS84.zip" and Path(r["confini"][0]).stat().st_size == 22
    IS.prepara(tmp_path / "d2", zf, confini=True, regioni=[8], client=c)     # già scaricato: nessuna richiesta
    assert len(chiesti) == 1
