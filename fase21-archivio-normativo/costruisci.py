#!/usr/bin/env python3
"""Archivio normativo regionale: costruisce fase5-sito/sito/dati/normativa/archivio.json.

  python costruisci.py                    # coperture.toml + atti_aura.json + atti_aggiunti.toml + pagine_regionali.toml
  python costruisci.py --controlla        # esce con 1 se il file del sito non è aggiornato
  python costruisci.py --estrai <AURA>    # prima rilegge gli atti citati dal clone di AURA (rifà atti_aura.json)

Dell'archivio di AURA si copiano solo gli atti citati in coperture.toml (estremi, titolo, descrizione, stato, indirizzo).
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tomllib
from pathlib import Path
from urllib.parse import quote, urlsplit

QUI = Path(__file__).resolve().parent
SITO = QUI.parent / "fase5-sito" / "sito"
USCITA = SITO / "dati" / "normativa" / "archivio.json"
AURA = QUI / "atti_aura.json"
# codice di AURA → (codice nel disegno della mappa, nome, bollettino se AURA non ne ha uno con quel nome)
ENTI = {
    "piemonte": ("01", "Piemonte"), "valle_d_aosta": ("02", "Valle d'Aosta"), "lombardia": ("03", "Lombardia"),
    "trentino_bolzano": ("BZ", "Provincia autonoma di Bolzano"), "trentino_trento": ("TN", "Provincia autonoma di Trento"),
    "veneto": ("05", "Veneto"), "friuli_venezia_giulia": ("06", "Friuli Venezia Giulia"), "liguria": ("07", "Liguria"),
    "emilia_romagna": ("08", "Emilia-Romagna"), "toscana": ("09", "Toscana"), "umbria": ("10", "Umbria"),
    "marche": ("11", "Marche"), "lazio": ("12", "Lazio"), "abruzzo": ("13", "Abruzzo"), "molise": ("14", "Molise"),
    "campania": ("15", "Campania"), "puglia": ("16", "Puglia"), "basilicata": ("17", "Basilicata"),
    "calabria": ("18", "Calabria"), "sicilia": ("19", "Sicilia"), "sardegna": ("20", "Sardegna"),
}
LEGGI = {"legge_regionale", "legge_provinciale"}
REGOLAMENTI = {"regolamento_regionale", "regolamento_provinciale"}
STATI = {"vigente", "da_verificare", "proposta"}


def leggi(nome: str) -> dict:
    return tomllib.loads((QUI / nome).read_text(encoding="utf-8"))


def citate(cop: dict) -> dict[str, set[str]]:
    """regione → chiavi di AURA citate (quelle che cominciano con x- stanno in atti_aggiunti.toml)."""
    u: dict[str, set[str]] = {}
    for a in cop["argomento"]:
        for r, v in a["regioni"].items():
            u.setdefault(r, set()).update(k for k in v.get("atti", []) if not k.startswith("x-"))
    return u


def estrai(aura: Path) -> None:
    import yaml
    base = aura / "pacchetto" / "specialistica"
    fonti = {}
    for r in yaml.safe_load((base / "regioni.yaml").read_text(encoding="utf-8"))["regioni"]:
        fonti[r["codice"]] = r["fonti"]
    atti, mancano = {}, []
    for reg, chiavi in sorted(citate(leggi("coperture.toml")).items()):
        trovati = {}
        for f in sorted((base / "regioni" / reg).glob("*.yaml")):
            for n in yaml.safe_load(f.read_text(encoding="utf-8"))["norme"]:
                if n["chiave"] in chiavi:
                    v = trovati.get(n["chiave"])
                    # la stessa norma può stare in più elenchi: vale la voce con la descrizione e con l'indirizzo
                    if v is None or (not v["breve"] and n.get("breve")) or (not v["url"] and n.get("url")):
                        trovati[n["chiave"]] = {k: n.get(k) or "" for k in ("chiave", "tipo", "estremi", "titolo", "breve", "url", "stato")}
        mancano += sorted(f"{reg}/{k}" for k in chiavi - trovati.keys())
        atti[reg] = [trovati[k] for k in sorted(trovati)]
    if mancano:
        sys.exit("non trovati in AURA: " + ", ".join(mancano))
    commit = subprocess.run(["git", "-C", str(aura), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    AURA.write_text(json.dumps({
        "fonte": "AURA, assistente specialistico: https://github.com/StatoCritico/AURA (AGPL-3.0)", "commit": commit,
        "attribuzione": "atti-pa – Francesco Bertozzi; AURA è una versione modificata", "portali": fonti, "atti": atti,
    }, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def tipo_collegamento(url: str) -> str:
    """Che cosa si apre: bollettino, Gazzetta, copia del GSE o altra pagina ufficiale."""
    h, p = urlsplit(url).netloc.lower(), urlsplit(url).path.lower()
    if not url:
        return ""
    if h.startswith(("bur.", "burp.", "bura.", "burc.", "buras.", "bollettino.")) or "burl.it" in h or "/bollettino/" in p:
        return "BUR"
    if "gazzettaufficiale" in h:
        return "Gazzetta Ufficiale"
    if "gse.it" in h:
        return "copia sul sito del GSE"
    return "testo"


def portali(voci: list[dict]) -> dict:
    u = {}
    for v in voci:
        n = v["nome"].lower()
        if "bollettino" in n or "burert" in n:
            u["bur"] = v["url"]
        elif "leggi e regolamenti" in n or "demetra" in n:
            u["leggi"] = v["url"]
        elif "istituzionale" in n:
            u["sito"] = v["url"]
        elif "delibere" in n:
            u["delibere"] = v["url"]
    if "bur" not in u:            # Basilicata e Piemonte: le delibere si cercano nel bollettino stesso
        u["bur"] = u.pop("delibere")
    return u


def costruisci() -> dict:
    cop, aura = leggi("coperture.toml"), json.loads(AURA.read_text(encoding="utf-8"))
    pagine = leggi("pagine_regionali.toml")
    agg = {a["chiave"]: a for a in leggi("atti_aggiunti.toml")["atto"]}
    tutti = {reg: {a["chiave"]: a for a in v} for reg, v in aura["atti"].items()}
    ver = leggi("verifiche.toml") if (QUI / "verifiche.toml").exists() else {}
    for gruppo in (agg, *tutti.values()):               # le correzioni della verifica valgono sopra gli atti di partenza
        for k, x in gruppo.items():
            x.update({c: v for c, v in ver.get(k, {}).items() if c not in ("esito", "letto")})
    atti, argomenti, usati = {}, [], set()
    for a in cop["argomento"]:
        assert set(a["regioni"]) == set(ENTI), f"{a['id']}: regioni mancanti o in più"
        regioni = {}
        for reg, (cod, _) in ENTI.items():
            v = a["regioni"][reg]
            assert v["copertura"] in "TPNV" and set(v) <= {"copertura", "atti", "nota", "catasto"}, (a["id"], reg)
            elenco = []
            for k in v.get("atti", []):
                x = agg[k] if k.startswith("x-") else tutti[reg][k]
                assert x["stato"] in STATI, (k, x["stato"])
                usati.add(k)
                atti[k] = {"e": x["estremi"], "t": x["tipo"], "d": x["breve"] or x.get("titolo", ""), "s": x["stato"]}
                if x.get("titolo") and x["breve"]:
                    atti[k]["o"] = x["titolo"]
                if x["url"]:
                    atti[k]["u"] = quote(x["url"], safe=":/?#[]@!$&'()*+,;=%~")
                    atti[k]["c"] = tipo_collegamento(x["url"])
                    if ver.get(k, {}).get("esito") == "non_controllabile":
                        atti[k]["n"] = 1                # il sito non ha risposto al controllo: la pagina lo dice
                elenco.append(k)
            in_vigore = [k for k in elenco if atti[k]["s"] != "proposta"]
            assert (v["copertura"] in "TP") <= bool(elenco), f"{a['id']}/{reg}: copertura senza atti"
            r = {"c": v["copertura"], "a": elenco,
                 "l": [k for k in in_vigore if atti[k]["t"] in LEGGI],
                 "r": any(atti[k]["t"] in REGOLAMENTI or "regolamento" in atti[k]["d"].lower() for k in in_vigore)}
            for k in ("nota", "catasto"):
                if v.get(k):
                    r[k] = v[k]
            if pagine.get(a["id"], {}).get(reg):
                r["p"] = pagine[a["id"]][reg]
            regioni[cod] = r
        argomenti.append({**{k: a[k] for k in ("id", "nome", "breve", "domanda", "totale", "parziale", "senza", "stato")},
                          "strumento": a.get("strumento", "legge"), "regioni": regioni})
    assert usati >= agg.keys(), f"atti aggiunti mai citati: {agg.keys() - usati}"
    return {"versione": cop["versione"], "verificato": cop["verificato"], "aura": aura["commit"][:10],
            "enti": {cod: {"nome": n, **portali(aura["portali"][reg]), **leggi("portali.toml").get(reg, {})} for reg, (cod, n) in ENTI.items()},
            "argomenti": argomenti, "atti": atti}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--controlla", action="store_true")
    p.add_argument("--estrai", type=Path, metavar="AURA")
    a = p.parse_args(argv)
    if a.estrai:
        estrai(a.estrai)
    testo = json.dumps(costruisci(), ensure_ascii=False, separators=(",", ":")) + "\n"
    if a.controlla:
        uguale = USCITA.exists() and USCITA.read_text(encoding="utf-8") == testo
        print("aggiornato" if uguale else "da rifare")
        return 0 if uguale else 1
    USCITA.parent.mkdir(parents=True, exist_ok=True)
    USCITA.write_text(testo, encoding="utf-8")
    print(f"{USCITA.relative_to(QUI.parent)}: {len(testo) // 1024} kB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
