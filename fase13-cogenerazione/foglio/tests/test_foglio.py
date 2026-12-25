"""Prove del foglio piano_CHP (solo dati sintetici). Uso: python3 tests/test_foglio.py [--simula CARTELLA] [--solo NOME ...]

Per ogni variante: costruisce il foglio, lo ricalcola con LibreOffice, controlla 0 errori, bilanci chiusi e,
se si indica la cartella di simula.py, la parità con il calcolo indipendente (scarto relativo < 0,1 %; in pratica 1e-9).
"""
import argparse
import copy
import datetime as dt
import json
import os
import sys
import tempfile

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(QUI))
import costruisci_piano as CP  # noqa: E402
import verifica as V  # noqa: E402


def varianti():
    b = CP.caso_sintetico()

    def v(tab=None, serie=None, **k):
        c = copy.deepcopy(b); c["campi"].update(k); c["tabelle"].update(tab or {}); c["serie"].update(serie or {}); return c
    pers = lambda m: dict(MatricePers=[[m] * 3] * 12)
    misto = [["Scambio zero", "Economico", "Inseguimento elettrico"]] * 6 + [["Economico", "Inseguimento termico", "Fermo"]] * 6
    vuote = dict(ElMis=[], ReattivaMis=[], GasGiorno=[])
    reg16 = "16. ins termico F1-F2, fermo F3"
    return {
        "base": b,
        "bisestile_senza_misure": v(Anno=2024, serie=vuote),
        "gradi_giorno": v(serie=dict(GasGiorno=[])),
        "accumulo": v(CapAcc=1500),
        "economico_accumulo": v(pers("Economico"), UsaPers="Sì", CapAcc=1500),
        "misto_assorbitore": v(dict(MatricePers=misto), UsaPers="Sì", PotAss=250, CapAcc=800, SottoMinimo="Spento"),
        "regime16": v(RegimeScelto=reg16),
        "in_perdita": v(dict(PrezzoAcqF=[[0.06, 0.055, 0.05]]), PGchp=0.9),
        "senza_prezzi": v(dict(PrezzoAcqF=[[None] * 3], PrezzoCesF=[[None] * 3]), PGcald=None, PGchp=None),
        "fermo": v(pers("Fermo"), UsaPers="Sì"),
        "iva_detraibile_tee": v(IVAdet="Sì", PrezzoTEE=50, MetodoK="unico", TabPerditeCB="Reg. UE 2015/2402 all. IV"),
        "taglia_grande_importo": v(ModelloScelto="generico 1121 kWe (indicativo)", Scala=1.3, MetodoInvest="importo a mano", InvestOverride=900000, Durata=25, IVAgasCHP="22 % (ordinaria)"),
        "prezzi_mese_moltiplicatori": v(dict(PrezzoAcqMese=[[0.21, 0.19, None]] * 6 + [[None] * 3] * 6, PrezzoCesMese=[[None, 0.03, 0.02]] * 12), MoltTh=0.85, MoltEl=1.1, TaraGas="No", ZeriMancanti="No", FestaExtra=dt.datetime(2025, 10, 4)),
        "zona_b_bt_vapore": v(ZonaClima="Zona B", Tensione="< 0,45 kV", TipoRecupero="Vapore", MetodoC="di base", AnnoEsercizio=2040, SelCO2="Produzione termoelettrica", CreditoImm="No"),
    }


def riservatezza(cartella, privato):
    """Nessun dato vero nei file: confronto con un file privato di numeri (mai nel repository)."""
    import re
    d = json.load(open(privato)); vietati = set(d["numeri"]); seq = d["sequenze"]; esito = {}
    for base, _, nomi in os.walk(cartella):
        for n in nomi:
            p = os.path.join(base, n)
            if n.endswith(".pyc"): continue
            if n.endswith(".xlsx"):          # per colonna: nel testo XML i valori di una serie non sono vicini
                import zipfile
                from openpyxl import load_workbook
                z = zipfile.ZipFile(p); t = "\n".join(z.read(i).decode("utf8", "ignore") for i in z.namelist()); num = []
                f = lambda x: str(int(x)) if float(x) == int(x) else f"{x:g}" if abs(x) < 1e5 else repr(x)
                for sola in (False, True):
                    for w in load_workbook(p, data_only=sola).worksheets:
                        for c in w.iter_cols(values_only=True): num += [f(x) for x in c if isinstance(x, (int, float)) and not isinstance(x, bool)] + ["|"]
            else:
                t = open(p, encoding="utf8", errors="ignore").read(); num = re.findall(r"(?<![\w.])\d+(?:\.\d+)?(?![\w.])", t)
            ins = set(num) | set(re.findall(r"(?<![\w.])\d+(?:\.\d+)?(?![\w.])", t))
            tr = sorted(ins & vietati)
            cerca = {tuple(x) for x in seq}
            sq = [i for i in range(len(num) - 4) if tuple(num[i:i + 5]) in cerca]
            parole = [w for w in d["parole"] if re.search(w, t)]
            if tr or sq or parole: esito[p] = dict(numeri=tr[:20], sequenze=len(sq), parole=parole)
    return esito


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--simula"); ap.add_argument("--solo", nargs="*"); ap.add_argument("--privato"); ap.add_argument("--anche", nargs="*", default=[]); a = ap.parse_args()
    if a.privato:
        for c in [os.path.dirname(QUI)] + a.anche: print("RISERVATEZZA", c, riservatezza(c, a.privato) or "nessun dato vero trovato")
        if a.solo == []: return 0
    simula = None
    if a.simula: sys.path.insert(0, a.simula); import simula
    male = 0
    for n, c in varianti().items():
        if a.solo and n not in a.solo: continue
        with tempfile.TemporaryDirectory() as t:
            f = os.path.join(t, "x.xlsx"); CP.Piano(c).costruisci().save(f); nf, err = CP.ricalcola(f); F = V.Foglio(f)
            b = max(V.bilanci(F).values()); r = f"{n}: formule {nf}, errori {len(err)} {err[:4]}, bilancio peggiore {b:.1e}"; ok = not err and b < 1e-3
            if simula:
                p, _ = V.parita(F, simula); m = max(p, key=lambda x: x[3]); r += f", parità {len(p)} grandezze scarto max {m[3]:.1e} ({m[0]})"; ok = ok and m[3] < 1e-3
                if m[3] > 1e-6: r += " " + str([x for x in p if x[3] > 1e-6][:6])
            r += f", ritorno {F.wb['Piano']['G42'].value}, risparmio {F.v('Risparmio'):.0f} €"
            print("ok  " if ok else "MALE", r, flush=True); male += not ok
    # foglio vuoto: nessun errore di formula anche senza dati
    if not a.solo:
        with tempfile.TemporaryDirectory() as t:
            f = os.path.join(t, "x.xlsx"); CP.Piano({}, vuoto=True).costruisci().save(f); nf, err = CP.ricalcola(f); print("foglio con i soli predefiniti (senza anno, modello, prezzi): celle con errore", len(err))
    return male


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
