"""Catalogo unico degli ingressi di «Calcolo FV in autoconsumo»: catalogo.csv -> campi.json (scheda «Valori» della pagina
e foglio «Dati» dell'Excel). Qui si assegna a ogni ingresso la sua cella, una volta sola.

Uso:  python campi.py            riscrive fase5-sito/sito/dati/fv/campi.json
      python campi.py --controlla  esce con 1 se il file non è aggiornato
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

QUI = Path(__file__).resolve().parent
USCITA = QUI.parent / "fase5-sito" / "sito" / "dati" / "fv" / "campi.json"
PRIMA_RIGA, RIGA_ORE = 6, 1001                      # serie orarie: righe 1001-9760 di «Dati» (ora n → riga 1000 + n)
COL = "DEFGHIJKLMNOPQRSTUVWXYZ"                      # i valori partono da D; note e fonti stanno in S, T, U
MESI = ["gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"]
# forma dei valori non scalari: (righe, colonne, etichette delle righe)
FORME = {
    "prezzi_zonali_mf": (3, 12, ["F1", "F2", "F3"]), "pun_mf": (3, 12, ["F1", "F2", "F3"]),
    "ppa_prezzi_ipotesi": (3, 2, ["F1", "F2", "F3"]), "mesi_chiusi": (1, 12, ["1 = chiuso"]),
    "tab_costo_copertura": (2, 4, ["fino a kW", "€/kWp"]), "tab_costo_terra": (2, 3, ["fino a kW", "€/kWp"]),
    "tab_iper_b": (2, 5, ["fino a kW", "€/kWp"]), "tab_iper_c": (2, 5, ["fino a kW", "€/kWp"]),
    "tab_iper_alfa": (2, 5, ["fino a kW", "rapporto"]), "tab_tip": (3, 3, ["fino a kW", "base €/MWh", "tetto €/MWh"]),
    "tab_ferx": (2, 3, ["zona", "€/MWh"]), "tab_cusf": (3, 4, ["utenza", "reti €/MWh", "oneri €/MWh"]),
    "curva_inverter": (2, 6, ["carico %", "rendimento relativo %"]), "profili_orari": (24, 11, [f"{h}-{h + 1}" for h in range(24)]),
    "festivi": (1, 14, [""]), "taglie": (1, 6, [""]), "capacita_confronto": (1, 8, [""]), "dc_ac_confronto": (1, 6, [""]),
    "iper_aliquote": (1, 3, [""]), "ore_fasce": (1, 3, [""]), "scenari_tasso_sconto": (1, 3, [""]),
    "scenari_crescita_prezzo": (1, 3, [""]), "scenari_crescita_oneri": (1, 4, [""]), "giornate_tipo": (1, 8, [""]),
}
ORARIE = {"curva_consumi": "D", "irradianza": "E", "irradianza_diffusa": "F", "temperatura": "G", "curva_membri": "H",
          "curva_quarto_1": "I", "curva_quarto_2": "J", "curva_quarto_3": "K", "curva_quarto_4": "L"}
MENSILI = {"albedo", "temperatura_mensile", "escursione_mensile", "consumi_f1", "consumi_f2", "consumi_f3", "produzione_misurata",
           "prelievo_misurato", "immissione_misurata", "radiazione_mensile"}
# sezione 12 di «Dati»: la pagina scrive i suoi risultati in D, il foglio mette i propri in E e lo scarto in F
RIGA_CONTROLLO = 355
CONTROLLO = [
    ("produzione", "Energia prodotta nel primo anno", "kWh", "anno.produzione"), ("consumo", "Consumo annuo", "kWh", "anno.consumo"),
    ("autoconsumo", "Energia autoconsumata", "kWh", "anno.autoconsumo"), ("da_batteria", "di cui dalla batteria", "kWh", "anno.da_batteria"),
    ("immissione", "Energia immessa in rete", "kWh", "anno.immissione"), ("prelievo", "Energia prelevata dalla rete", "kWh", "anno.prelievo"),
    ("tagliata", "Energia tagliata", "kWh", "anno.tagliata"), ("investimento", "Investimento", "€", "economia.investimento"),
    ("van", "VAN", "€", "economia.van"), ("tir", "TIR", "%", "economia.tir"), ("pbt", "Tempo di ritorno semplice", "anni", "economia.pbt"),
    ("lcoe", "Costo dell'energia prodotta (LCOE)", "€/kWh", "economia.lcoe"),
    ("fonte_meteo", "Fonte e licenza dei dati meteo", "", None), ("compilato", "Compilato il", "", None),
]


def controllo() -> list[dict]:
    return [{"id": i, "nome": n, "unita": u, "percorso": p, "tipo": "numero" if p else "testo", "cella": f"D{RIGA_CONTROLLO + k}",
             "cella_foglio": f"E{RIGA_CONTROLLO + k}" if p else None, "nome_excel": "c_" + i} for k, (i, n, u, p) in enumerate(CONTROLLO)]


def _v(t: str, testo: bool = False):
    t = t.strip()
    if t == "":
        return None
    if not testo:
        try:
            x = float(t)
            return int(x) if x == int(x) and "." not in t else x
        except ValueError:
            pass
    return t


def matrice(codice: str, testo: str, righe: int, colonne: int):
    """Predefiniti di una tabella come righe × colonne («20:1500|200:1100», «200:80/120|…», «0.2|0.2|…»)."""
    m = [[None] * colonne for _ in range(righe)]
    solo_testo = codice in {"festivi", "giornate_tipo"}
    for c, voce in enumerate(x for x in testo.split("|") if x.strip()):
        parti = voce.replace("/", ":").split(":")
        for r, p in enumerate(parti):
            m[r][c] = _v(p, solo_testo)
    return m


def catalogo() -> list[dict]:
    with open(QUI / "catalogo.csv", encoding="utf-8") as f:
        righe = list(csv.DictReader(f, delimiter=";"))
    gruppi: dict[str, dict[str, list]] = {}
    for r in righe:                                    # stesso ordine del file, sottogruppi riuniti
        gruppi.setdefault(r["gruppo"], {}).setdefault(r["sottogruppo"], []).append(r)
    campi, riga = [], PRIMA_RIGA
    for g, sotto in gruppi.items():
        if g.startswith("11"):
            break
        riga += 1                                      # titolo del gruppo
        for s, voci in sotto.items():
            riga += 1                                  # titolo del sottogruppo
            for r in voci:
                cod = r["codice"]
                nr, nc, et = FORME.get(cod, (1, 12, [""]) if cod in MENSILI else (1, 1, [""]))
                scalare = nr == nc == 1
                campo = {"id": cod, "gruppo": g, "sottogruppo": s, "nome": r["etichetta"], "unita": r["unita"], "tipo": r["tipo"],
                         "livello": r["livello"], "righe": nr, "colonne": nc, "etichette_righe": et,
                         "etichette_colonne": MESI if nc == 12 else [],
                         "predefinito": _v(r["predefinito"], r["tipo"] in {"data", "scelta"}) if scalare else matrice(cod, r["predefinito"], nr, nc),
                         "min": _v(r["minimo"]), "max": _v(r["massimo"]),
                         "scelte": [x for x in r["scelte"].split("|") if x] if r["tipo"] == "scelta" and cod not in {"comune", "mesi_chiusi"} else [],
                         "nota": r["aiuto"], "fonte": r["fonte"], "url": r["url"], "data_fonte": r["data_fonte"], "stato": r["stato"],
                         "cella": f"D{riga}" if scalare else f"D{riga}:{COL[nc - 1]}{riga + nr - 1}",
                         "nome_excel": "d_" + cod, "celle_pv": r["cella_originale"]}
                campi.append(campo)
                riga += nr
    if riga >= RIGA_CONTROLLO - 2:
        raise SystemExit("troppe righe prima della sezione di controllo")
    for r in righe:
        if r["codice"] in ORARIE:
            c = ORARIE[r["codice"]]
            campi.append({"id": r["codice"], "gruppo": r["gruppo"], "sottogruppo": r["sottogruppo"], "nome": r["etichetta"], "unita": r["unita"],
                          "tipo": "oraria", "livello": r["livello"], "righe": 8760, "colonne": 1, "etichette_righe": [], "etichette_colonne": [],
                          "predefinito": None, "min": _v(r["minimo"]), "max": _v(r["massimo"]), "scelte": [], "nota": r["aiuto"], "fonte": r["fonte"],
                          "url": r["url"], "data_fonte": r["data_fonte"], "stato": r["stato"],
                          "cella": f"{c}{RIGA_ORE}:{c}{RIGA_ORE + 8759}", "nome_excel": "d_" + r["codice"], "celle_pv": r["cella_originale"]})
    return campi


def testo() -> str:
    c = catalogo()
    return json.dumps({"versione": 1, "foglio": "Dati", "riga_ore": RIGA_ORE, "campi": c, "controllo": controllo()}, ensure_ascii=False, indent=1) + "\n"


if __name__ == "__main__":
    t = testo()
    if "--controlla" in sys.argv:
        sys.exit(0 if USCITA.exists() and USCITA.read_text(encoding="utf-8") == t else 1)
    USCITA.parent.mkdir(parents=True, exist_ok=True)
    USCITA.write_text(t, encoding="utf-8")
    d = json.loads(t)["campi"]
    print(len(d), "campi, ultima riga scalare", max(int("".join(x for x in k["cella"].split(":")[-1] if x.isdigit())) for k in d if k["tipo"] != "oraria"))
