"""Database pubblico dei cogeneratori a gas naturale: scrive `fase5-sito/sito/dati/chp/modelli.json`.

    python3 costruisci_modelli.py --origine <cartella con database_cogeneratori_gas_naturale_Modelli.json> [--uscita file]

L'origine è la raccolta completa fatta leggendo le schede dei costruttori: contiene anche note, costi indicativi e
modelli di fonti che non permettono il riuso, quindi resta fuori dal repository. Qui passano solo i dati tecnici delle
fonti elencate in `FONTI`; le escluse, con il motivo, sono in `ESCLUSE`. Una fonte che non sta in nessuno dei due
elenchi ferma lo script: prima se ne leggono le condizioni d'uso, poi la si aggiunge (vedi LEGGIMI.md).
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from urllib.parse import urlparse

RADICE = Path(__file__).resolve().parents[2]
NOME_ORIGINE = "database_cogeneratori_gas_naturale_Modelli.json"
VERSIONE = "2026-12-30"

# Esito del controllo delle condizioni d'uso (30/12/2026):
#   "lette"      pagina delle condizioni letta: nessun divieto sulla raccolta di dati
#   "opere"      condizioni che limitano la copia di testi, immagini e documenti: qui ci sono solo dati, riscritti
#   "non trovate" nessuna pagina di condizioni trovata con la ricerca
FONTI = {
    "2-g.com": ("2G Energy, pagine dei prodotti", "lette"),
    "www.key-expo.com": ("AB Energy, catalogo ECOMAX (allegato della fiera KEY 2026)", "lette"),
    "www.ecpower.eu": ("EC POWER, dati tecnici XRGI", "non trovate"),
    "www.ice.it": ("Enerblu Cogeneration, documenti della vetrina dell'Agenzia ICE", "lette"),
    "energifera.com": ("Energifera, schede TEMA FIX", "non trovate"),
    "files.supersite.aruba.it": ("Green Power Technologies, presentazione", "non trovate"),
    "www.mtu-solutions.com": ("mtu, brochure Series 4000 a gas naturale", "opere"),
    "www.sokratherm.de": ("Sokratherm, elenco dei modelli a gas naturale 2026", "non trovate"),
    "www.tedom.com": ("TEDOM, cataloghi dei cogeneratori", "non trovate"),
    "www.asja.energy": ("TOTEM (Asja), schede tecniche", "non trovate"),
    "d1io3yog0oux5.cloudfront.net": ("Capstone, schede delle microturbine", "non trovate"),
    "flexenergy.com": ("FlexEnergy Solutions, schede Flex Turbine", "non trovate"),
    "global.kawasaki.com": ("Kawasaki, catalogo dei gruppi con turbina a gas", "opere"),
    "www.bloomenergy.com": ("Bloom Energy, scheda del recupero di calore", "lette"),
}
_CAT = "le condizioni di Caterpillar, che valgono per i siti del gruppo, vietano di estrarre dati per creare banche dati e di ripubblicarli"
_COPIA = "copia ospitata da un sito terzo: provenienza e permesso non accertati"
ESCLUSE = {
    "www.jenbacher.com": "le condizioni del sito vietano di estrarre o raccogliere qualunque dato",
    "www.seda.gov.my": _COPIA,
    "emc.cat.com": _CAT, "www.cat.com": _CAT, "www.mwm.net": _CAT, "www.solarturbines.com": _CAT,
    "v2.zeppelin.sk": _COPIA, "www.pon-cat.com": _COPIA,
    "cummins.com": "le condizioni vietano ogni uso delle informazioni su altri siti",
    "mart.cummins.com": "le condizioni vietano ogni uso delle informazioni su altri siti",
    "plantandequipment.com": "notizia di stampa con soli valori massimi, non una scheda",
    "guascor-energy.com": "la nota legale vieta di copiare o pubblicare informazioni e dati senza consenso",
    "www.siemens-energy.com": "le condizioni vietano di copiare o usare le informazioni e di darle a terzi",
    "www.viessmann.it": "la nota legale vieta di riprodurre o usare in altro modo tutto il materiale del sito",
    "www.viessmann.co.uk": "stesso gruppo di viessmann.it",
    "www.senertec.de": "la nota legale vieta di riportare i contenuti in banche dati",
    "centraxgt.com": "le condizioni vietano di ripubblicare i contenuti, informazioni comprese",
    "www.ansaldoenergia.com": "un'altra brochure dello stesso costruttore vieta uso e comunicazione a terzi: esclusa per prudenza",
    "dtsheet.com": _COPIA, "dieselduck.ca": _COPIA, "ordingegneri.it": _COPIA,
    "pdf.directindustry.com": _COPIA, "directindustry.com": _COPIA,
    # senza un modello completo (mancano calore o rendimenti)
    "www.wartsila.com": "dati incompleti", "www.rolls-royce.com": "dati incompleti", "www.mhi.com": "dati incompleti",
    "www.gasworld.com": "dati incompleti", "www.bakerhughes.com": "dati incompleti",
    "dam.bakerhughes.com": "dati incompleti", "www.manelservice.com": "dati incompleti",
}
# campo di modelli.json → colonna del foglio (tabella «modelli» di campi.json)
COLONNE = {"nome": "ElencoModelli", "kWe": "DB_kWe", "el50": "DB_el50", "el75": "DB_el75", "el100": "DB_el100",
           "th50": "DB_th50", "th75": "DB_th75", "th100": "DB_th100", "min": "DB_min", "orerev": "DB_orerev",
           "marca": "DB_marca", "tecnologia": "DB_tec", "fonte": "DB_fonte"}
LIMITE_SECCO, LIMITE_CONDENSAZIONE = 0.95, 1.08
NOMI_MARCA = {"2G Energy": "2G", "AB Energy (Gruppo AB)": "AB Energy", "TOTEM (Asja)": "TOTEM",
              "mtu (Rolls-Royce Power Systems)": "mtu", "Enerblu Cogeneration": "Enerblu",
              "Kawasaki Heavy Industries": "Kawasaki", "Capstone Green Energy": "Capstone"}


def dominio(url: str) -> str:
    d = urlparse(url or "").netloc.lower()
    return "flexenergy.com" if d == "www.flexenergy.com" else d


def avvisi(m: dict) -> list[str]:
    """Controlli fisici: rendimento globale, coerenza fra potenze e rendimenti, andamento ai carichi parziali."""
    out = []
    limite, come = (LIMITE_CONDENSAZIONE, "con condensazione") if m["condensazione"] else (LIMITE_SECCO, "senza condensazione")
    alti = [(c, m[f"el{c}"] + m[f"th{c}"]) for c in (100, 75, 50) if m[f"el{c}"] + m[f"th{c}"] > limite + 1e-9]
    if alti:
        out.append("rendimento globale " + ", ".join(f"{100 * g:.1f} % a carico {c} %" for c, g in alti)
                   + f": più del {100 * limite:.0f} % che ci si aspetta {come}")
    scarto = (m["kWt"] / m["kWe"]) / (m["th100"] / m["el100"]) - 1
    if abs(scarto) > 0.03:
        out.append(f"potenze e rendimenti a pieno carico non tornano fra loro ({100 * scarto:+.1f} %)")
    return [a.replace(".", ",") for a in out]


def modello(x: dict, url_fonte: dict) -> dict:
    marca = NOMI_MARCA.get(x["marca"], x["marca"])
    nome = re.sub(r"^(\S+) \1 ", r"\1 ", x["nome_unico"])
    m = {"id": x["id"], "nome": nome, "marca": marca, "modello": x["modello"], "tecnologia": x["tecnologia"],
         "kWe": x["kWe"], "kWt": x["kWt_sim"]}
    for c in (50, 75, 100):
        m[f"el{c}"], m[f"th{c}"] = x[f"sim_el{c}"], x[f"sim_th{c}"]
    m["min"] = x["sim_min"]
    m["orerev"] = x["ore_revisione_generale"]              # solo se dichiarate dal costruttore: mai il valore indicativo
    m["tMandata"], m["tRitorno"] = x["t_mandata_C"], x["t_ritorno_C"]
    m["condensazione"] = str(x["condensazione"]).startswith("sì")
    origini = {f"{t}{c}": x[f"sim_{t}{c}_o"] for t in ("el", "th") for c in (50, 75, 100)}
    origini.update(min=x["sim_min_o"], kWt=x["kWt_sim_origine"])
    m["stimato"] = sorted(k for k, o in origini.items() if o.startswith("stimato"))
    m["calcolato"] = sorted(k for k, o in origini.items() if o.startswith("calcolato"))
    m["fonte"] = url_fonte[x["fonte_url"]]
    m["avvisi"] = avvisi(m)
    return m


def costruisci(righe: list[dict]) -> tuple[dict, dict]:
    ignote = sorted({dominio(x["fonte_url"]) for x in righe} - set(FONTI) - set(ESCLUSE))
    if ignote:
        raise SystemExit(f"Fonti senza controllo delle condizioni d'uso: {', '.join(ignote)}")
    presi = [x for x in righe if x["simulabile"] and dominio(x["fonte_url"]) in FONTI]
    fonti, url_fonte = [], {}
    for x in presi:
        u = x["fonte_url"]
        if u in url_fonte:
            continue
        titolo, esito = FONTI[dominio(u)]
        url_fonte[u] = f"F{len(fonti) + 1:02d}"
        fonti.append({"id": url_fonte[u], "titolo": titolo, "indirizzo": u, "letta": x["scaricato_il"], "condizioni": esito})
    conta = {}
    for x in righe:
        d = dominio(x["fonte_url"])
        if x["simulabile"] and d in ESCLUSE:
            conta[d] = conta.get(d, 0) + 1
    modelli = sorted((modello(x, url_fonte) for x in presi), key=lambda m: (m["marca"].lower(), m["kWe"], m["nome"]))
    dati = {
        "versione": VERSIONE,
        "titolo": "Cogeneratori a gas naturale: dati tecnici dalle schede dei costruttori",
        "nota": "Rendimenti sul potere calorifico inferiore, da 0 a 1, in condizioni di riferimento: sono dati di catalogo, non "
                "garanzie. «stimato» elenca i campi ricavati con una regola di EuGEnio, non dichiarati dal costruttore; "
                "«calcolato» quelli ricavati dai numeri della scheda. L'elenco non è completo: marche importanti mancano "
                "perché le condizioni d'uso delle loro schede non permettono, o non chiariscono, se i dati si possono riportare. Costo dell'impianto e manutenzione non "
                "ci sono: vanno chiesti al fornitore.",
        "colonne": COLONNE, "fonti": fonti, "modelli": modelli}
    return dati, conta


def scrivi(dati: dict, uscita: Path) -> None:
    """Una riga per fonte e per modello: file piccolo e differenze leggibili."""
    uno = lambda o: json.dumps(o, ensure_ascii=False, separators=(",", ":"))       # noqa: E731
    testa = [f'"{k}":{uno(v)}' for k, v in dati.items() if k not in ("fonti", "modelli")]
    corpo = [f'"{k}":[\n' + ",\n".join(uno(r) for r in dati[k]) + "\n]" for k in ("fonti", "modelli")]
    uscita.parent.mkdir(parents=True, exist_ok=True)
    uscita.write_text("{" + ",\n".join(testa + corpo) + "}\n", encoding="utf-8")


def main() -> None:
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("--origine", type=Path, required=True)
    a.add_argument("--uscita", type=Path, default=RADICE / "fase5-sito" / "sito" / "dati" / "chp" / "modelli.json")
    o = a.parse_args()
    dati, conta = costruisci(json.loads((o.origine / NOME_ORIGINE).read_text(encoding="utf-8")))
    scrivi(dati, o.uscita)
    print(f"{len(dati['modelli'])} modelli, {len(dati['fonti'])} fonti → {o.uscita}")
    print(f"esclusi per la fonte: {sum(conta.values())} " + ", ".join(f"{k} {v}" for k, v in sorted(conta.items())))
    for m in dati["modelli"]:
        for v in m["avvisi"]:
            print(f"  {m['nome']}: {v}")


if __name__ == "__main__":
    main()
