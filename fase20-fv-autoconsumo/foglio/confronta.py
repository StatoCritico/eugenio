"""Confronta i risultati del foglio con quelli del motore della pagina (JSON con calcola() e confronti())."""
from __future__ import annotations

import json
import re
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import analisi  # noqa: E402
import ricalcola  # noqa: E402
from xl import numero, rif  # noqa: E402


def nomi(percorso) -> dict[str, tuple[str, str]]:
    wb = zipfile.ZipFile(percorso).read("xl/workbook.xml").decode()
    return {n: tuple(d.replace("$", "").split("!")) for n, d in re.findall(r'<definedName [^>]*?name="([^"]+)"[^>]*>([^<]*)</definedName>', wb) if "!" in d}


def pagina(valori: dict, serie: dict, cartella: Path) -> dict:
    """Risultati della pagina (Node) per gli stessi ingressi."""
    import subprocess
    fase = Path(__file__).resolve().parents[1]
    f = Path(cartella) / "ingressi.json"
    f.write_text(json.dumps({"valori": {k: v for k, v in valori.items() if not k.startswith("c_")}, "serie": serie, "indici": []}), "utf-8")
    r = subprocess.run(["node", str(fase / "tests" / "esegui.js"), str(fase.parent / "fase5-sito" / "sito"), str(f)], capture_output=True, text=True, check=True)
    d = json.loads(r.stdout)
    return {**d["r"], "conf": d["c"]}


def confronta(percorso, js: dict, tolleranza: float = 1e-6, tolleranza_eco: float = 1e-4) -> list[tuple[str, float, float, float, bool]]:
    N, V = nomi(percorso), ricalcola.valori(percorso)
    A = V["Analisi"]

    def cella(n):
        f, c = N["a_" + n]
        return V[f].get(rif(c.split(":")[0]))
    righe = []

    def voce(nome, foglio, pagina, tol):
        if pagina is None or foglio in (None, ""):
            uguale = pagina is None and foglio in (None, "")
            righe.append((nome, foglio, pagina, 0.0 if uguale else 1.0, uguale))
            return
        s = abs(foglio - pagina) / max(1e-9, abs(pagina)) if abs(pagina) > 1e-6 else abs(foglio - pagina)
        righe.append((nome, foglio, pagina, s, s <= tol))
    for n in ("produzione", "resa", "pr", "consumo", "autoconsumo", "autoconsumo_pct", "autosufficienza_pct", "da_batteria", "immissione", "prelievo", "tagliata", "picco_prelievo", "picco_immissione", "cicli", "potenza_ac"):
        voce(n, cella(n), js["anno"][n], tolleranza)
    m0 = next(r for (r, k), x in A.items() if k == 1 and x == "gen")
    for i, m in enumerate(js["mesi"]):
        for k, n in ((3, "produzione"), (4, "consumo"), (7, "da_batteria"), (8, "immissione"), (9, "tagliata"), (10, "prelievo"), (14, "irradiazione_piano")):
            voce(f"{n} mese {i + 1}", A.get((m0 + i, k)), m[n], tolleranza)
    e = js["economia"] or {}
    for n in ("investimento", "risparmio_1", "ricavi_1", "costi_1", "van", "tir", "tir_reale", "pbt", "pbt_attualizzato", "lcoe", "tirm", "indice_profitto", "benefici_costi", "rendita_annua", "roi", "tir_progetto", "llcr"):
        voce(n, cella(n), e.get(n), tolleranza_eco)
    voce("dscr", cella("dscr"), e.get("dscr_minimo"), tolleranza_eco)
    for n in ("co2_evitata", "co2_netta", "tep", "ep_nren", "ep_tot"):
        voce(n, cella(n), js["ambiente"][n], tolleranza)
    # casi: tabella con le sigle in colonna B
    riga = {x: r for (r, k), x in A.items() if k == 2 and isinstance(x, str) and r < 900}
    caso = {}
    for (r, k), x in sorted(A.items()):
        if k == 2 and isinstance(x, str) and x not in caso and (r, 1) in A and any(x == s for s, _ in analisi.casi()):
            caso[x] = r
    q = lambda c, n: A.get((caso[c], numero(analisi.KC[n])))
    C = js["conf"]
    for pref, lista in (("tg", C["taglie"]), ("cp", C["capacita"]), ("dc", C["dc_ac"])):
        for j, x in enumerate(lista, 1):
            s = f"{pref}{j}"
            voce(f"{s} produzione", q(s, "sp"), x["produzione"], tolleranza)
            voce(f"{s} autoconsumo", sum(q(s, c) for c in ("ad1", "ad2", "ad3", "as1", "as2", "as3")), x["autoconsumo"], tolleranza)
            voce(f"{s} immissione", q(s, "si"), x["immissione"], tolleranza)
            for n, m in (("van", "van"), ("tir", "tir"), ("pbt", "pbt"), ("i0", "investimento")):
                if x[m] is not None or js["economia"]:
                    voce(f"{s} {m}", q(s, n), x[m], tolleranza_eco)
    for s, x in zip(("prezzo", "prod", "costo", "costi", "vend", "tasso"), C["sensibilita"]):
        voce(f"sens {s} basso", q(s + "_b", "van"), x["van_basso"], tolleranza_eco)
        voce(f"sens {s} alto", q(s + "_a", "van"), x["van_alto"], tolleranza_eco)
    for x in C["scenari"]:
        if x["scenario"]:
            voce(f"scenario {x['scenario']} van", q(f"sc{x['scenario']}", "van"), x["van"], tolleranza_eco)
    b = C.get("batteria") or {}
    voce("capacità suggerita", cella("cap_suggerita"), b.get("capacita_suggerita"), tolleranza)
    if "van" in b:
        for n in ("van", "tir", "pbt"):
            voce(f"batteria {n}", cella("bat_" + n), b[n], tolleranza_eco)
    if js.get("terzo"):
        r0 = next(r for (r, k), x in A.items() if k == 1 and x == "Risparmio del cliente, anno 1")
        for j, x in enumerate(js["terzo"]["ipotesi"]):
            for i, n in enumerate(("risparmio_cliente_1", "ricavo_1", "van", "tir", "pbt")):
                voce(f"terzo {j + 1} {n}", A.get((r0 + i, 3 + j)), x.get(n), tolleranza_eco)
    for n in ("chiusura", "chiusura_consumi", "chiusura_van"):
        voce(n, cella(n) or 0.0, 0.0, 1e-3)
    return righe


if __name__ == "__main__":
    f, sec = (Path(sys.argv[1]), 0) if "--salvati" in sys.argv else ricalcola.ricalcola(Path(sys.argv[1]))
    r = confronta(f, json.load(open(sys.argv[2])))
    male = [x for x in r if not x[4]]
    print(f"ricalcolo {sec:.0f} s; {len(r)} confronti, {len(male)} diversi; errori nel foglio: {ricalcola.errori(ricalcola.valori(f))[:10]}")
    for x in (r if "-v" in sys.argv else male):
        print(*x)
    sys.exit(bool(male))
