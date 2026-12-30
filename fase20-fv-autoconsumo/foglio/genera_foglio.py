"""Genera il foglio di «Calcolo FV in autoconsumo».

Uso:  python genera_foglio.py                       file pubblico con esempio sintetico (fase5-sito/sito/strumenti/FV_autoconsumo.xlsx)
      python genera_foglio.py --dati D.json --uscita F.xlsx     stesso foglio con altri dati (D = {valori, serie, testo, fonte_meteo}), fuori dal repository
      python genera_foglio.py --senza-ricalcolo      non chiede i risultati a LibreOffice (prove veloci)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

QUI = Path(__file__).resolve().parent
sys.path.insert(0, str(QUI))

import analisi, dati, esempio, guida, pv, ricalcola, xl  # noqa: E402,E401

RADICE = QUI.parents[1]
CAMPI = RADICE / "fase5-sito" / "sito" / "dati" / "fv" / "campi.json"
PUBBLICO = RADICE / "fase5-sito" / "sito" / "strumenti" / "FV_autoconsumo.xlsx"

# posizione del sole nelle colonne di PV: stesse formule della pagina (NOAA), con declinazione ed equazione del tempo da Analisi
SOLE = {"AE": "Analisi!{decl}{x+997}", "AF": "MOD(({ora}+0.5-Analisi!{ol}{x+997})*60+Analisi!{eqt}{x+997}+($E$12-$E$13)*4+1440,1440)", "AG": "(AF{r}-720)/4",
        "AH": "MAX(-1,MIN(1,COS(RADIANS($E$11))*COS(RADIANS(AG{r}))*COS(RADIANS(AE{r}))+SIN(RADIANS($E$11))*SIN(RADIANS(AE{r}))))",
        "AN": "IF(AH{r}>0,1/(AH{r}+0.50572*(DEGREES(ASIN(AH{r}))+6.07995)^-1.6364),0)", "AO": "1367*(1+0.033*COS(2*PI()*INT(MOD(Analisi!{tj}{x+997}*36525+0.5,365.25))/365.25))",
        "AR": "AH{r}*COS(RADIANS($E$15))+SQRT(1-AH{r}^2)*SIN(RADIANS($E$15))*COS(RADIANS(AM{r}-$E$16))"}


def cartella(valori: dict, serie: dict, testo: str) -> xl.Cartella:
    c = xl.Cartella(xl.Stili((pv.OSSATURA / "stili.xml").read_text("utf-8")), (pv.OSSATURA / "tema.xml").read_text("utf-8"))
    c.titolo, c.soggetto = "Calcolo FV in autoconsumo", "Valutazione tecnico-economica di un impianto fotovoltaico in autoconsumo"
    campi = json.loads(CAMPI.read_text("utf-8"))
    testi = {"esempio": testo}
    A, risultati, usati = analisi.costruisci(c)
    D = dati.costruisci(c, campi, valori, serie, testi, usati, risultati)
    sole = {k: v.replace("{ora}", "U{r}").replace("{decl}", analisi.H("decl")).replace("{ol}", analisi.H("ol")).replace("{eqt}", analisi.H("eqt")).replace("{tj}", analisi.H("tj")) for k, v in SOLE.items()}
    P = pv.costruisci(c, analisi.H, sole, campi)
    G = guida.costruisci(c, testi)
    c.fogli = [D, P, A, G]
    return c


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dati")
    ap.add_argument("--uscita")
    ap.add_argument("--senza-ricalcolo", action="store_true")
    a = ap.parse_args()
    if bool(a.dati) != bool(a.uscita):
        ap.error("--dati e --uscita vanno insieme")
    if a.dati:
        d = json.loads(Path(a.dati).read_text("utf-8"))
        valori, serie, testo, uscita = d["valori"], d["serie"], d.get("testo", ""), Path(a.uscita)
        valori.setdefault("c_fonte_meteo", d.get("fonte_meteo"))
    else:
        valori, serie, testo, uscita = {**esempio.VALORI, "c_fonte_meteo": esempio.FONTE_METEO}, esempio.serie(), esempio.TESTO, PUBBLICO
    c = cartella(valori, serie, testo)
    c.salva(uscita)
    if not a.senza_ricalcolo:
        f, sec = ricalcola.ricalcola(uscita)
        v = ricalcola.valori(f)
        err = ricalcola.errori(v)
        for foglio in c.fogli:
            foglio.valori = v[foglio.nome]
            foglio.cifre_ore = 6
            if foglio.nome == "Analisi":                       # le ore di Analisi si ricalcolano all'apertura: senza risultati il file pesa la metà
                foglio.senza_valori = set(range(dati.RIGA_ORE - 1, dati.RIGA_ORE + dati.ORE))
        c.salva(uscita)
        print(f"ricalcolo {sec:.0f} s, errori {len(err)}", *err[:20], sep="\n  ")
    print(uscita, f"{uscita.stat().st_size / 1e6:.2f} MB")


if __name__ == "__main__":
    main()
