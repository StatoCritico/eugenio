"""python -m territorio <comando> …

  patrimonio EDIFICI.csv --comuni comuni.parquet [--anncsu anncsu_civici.parquet] [--uscita risultato] [--dettagli]
      geolocalizza un patrimonio edilizio (coordinate → catasto → indirizzo)
  anncsu-scarica --dest CARTELLA [--comuni comuni.parquet --regioni 08] [--zip file.zip]
      scarica l'indirizzario ANNCSU (mensile, CC BY 4.0) e lo salva come anncsu_civici.parquet
  immobili-pa --dest CARTELLA [--anno 2023] [--regioni-ade LOMBARDIA,UMBRIA]
      immobili delle PA (censimento MEF, CC BY 4.0) con i confini della particella (cartografia AdE, CC BY 4.0)
  immobili-pa-sito --dest CARTELLA --tessere CARTELLA_EDIFICI/immobili_pa --indice DATI/immobili_pa [--anno 2023]
      tessere (PMTiles, serve tippecanoe) e indice di ricerca (SQLite) per Territorio › Edifici pubblici
  cabine-raccordo --dati-cp CARTELLA --osm italy.osm.pbf --aree-gse CARTELLA --istat CARTELLA --dest CARTELLA
                  [--mappa ../fase5-sito/sito/dati/mappa] [--scarica-gse] [--comuni-ed comuni_gestiti.json]
      raccordo cabine primarie e-distribuzione ↔ aree GSE (COD_AC) ↔ sottostazioni OSM, criticità dei comuni,
      comuni non concessionari (le aree GSE si scaricano solo nella cartella di lavoro, mai nel repository)
  comuni-raccordo --dest CARTELLA [--cache CARTELLA] [--aggiorna-repository]
      raccordo dei codici dei comuni dal 21/10/2001 (ISTAT via geojson-italy, CC BY 4.0, versione bloccata in
      territorio/geojson_italy.lock.json): codice vecchio ↔ nuovo, Belfiore, nome, intervallo di validità, motivo
  comuni-raccordo-blocca [--commit SHA] [--cache CARTELLA]
      adotta un'altra versione di geojson-italy (predefinito: ultimo commit di main), con le impronte dei file
  istat-sezioni-2011 --dest CARTELLA [--zip dati-cpa_2011.zip] [--confini] [--regioni 08,11]
      (10/12/2026) tabella leggera sezioni_istat_2011 (E3, E5–E20: edifici residenziali per materiale, epoca e piani) dal
      Censimento ISTAT 2011 per sezione (CC BY 4.0) e, con --confini, gli zip dei confini delle sezioni per regione

La chiave Zornade si legge da ZORNADE_API_KEY (variabile d'ambiente) o da --chiave-file.
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from pathlib import Path

import pandas as pd

from . import anncsu, immobili_pa, immobili_pa_sito, patrimonio
from .zornade import Zornade


def _comuni(percorso: str) -> pd.DataFrame:
    return pd.read_parquet(percorso) if percorso.endswith(".parquet") else pd.read_json(percorso, dtype={"istat": str})


def main(argv=None):
    p = argparse.ArgumentParser(prog="territorio", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("comando", choices=["patrimonio", "anncsu-scarica", "immobili-pa", "immobili-pa-sito", "cabine-raccordo",
                                       "comuni-raccordo", "comuni-raccordo-blocca", "istat-sezioni-2011"])
    p.add_argument("file", nargs="?", help="patrimonio: CSV degli edifici")
    p.add_argument("--comuni", help="comuni.parquet o comuni.json della fase 3")
    p.add_argument("--anncsu", help="patrimonio: anncsu_civici.parquet (prima fonte per gli indirizzi)")
    p.add_argument("--uscita", default=None, help="prefisso dei file di uscita (predefinito: accanto all'ingresso)")
    p.add_argument("--chiave-file")
    p.add_argument("--cache", default=".cache_zornade.sqlite")
    p.add_argument("--dettagli", action="store_true", help="aggiunge i blocchi edifici/terreno della particella")
    p.add_argument("--dest", help="anncsu-scarica: cartella di destinazione (fuori dal repository)")
    p.add_argument("--regioni", help='anncsu-scarica (serve --comuni), istat-sezioni-2011: solo queste regioni ISTAT (es. "08")')
    p.add_argument("--zip", help="anncsu-scarica, istat-sezioni-2011: usa uno ZIP già scaricato invece di scaricarlo")
    p.add_argument("--confini", action="store_true", help="istat-sezioni-2011: scarica anche i confini delle sezioni 2011")
    p.add_argument("--anno", type=int, default=2023, help="immobili-pa: anno dei dati MEF (ultimo pubblicato: 2023)")
    p.add_argument("--regioni-ade", help="immobili-pa: solo questi ZIP regionali AdE (es. UMBRIA,VALLE-AOSTA)")
    p.add_argument("--tessere", help="immobili-pa-sito: cartella del PMTiles (sul server CARTELLA_EDIFICI/immobili_pa)")
    p.add_argument("--indice", help="immobili-pa-sito: cartella dell'indice SQLite (sul server /srv/energia/dati/immobili_pa)")
    p.add_argument("--dati-cp", help="cabine-raccordo: cartella di cabine_edistribuzione.py (grezzi/PPP.json)")
    p.add_argument("--osm", help="cabine-raccordo: italy.osm.pbf o JSON/GeoJSON delle sottostazioni già estratte")
    p.add_argument("--aree-gse", help="cabine-raccordo: cartella di lavoro dei poligoni GSE (fuori dal repository)")
    p.add_argument("--scarica-gse", action="store_true", help="cabine-raccordo: scarica prima i poligoni GSE")
    p.add_argument("--istat", help="cabine-raccordo: cartella con i CSV ISTAT (elenco, soppressi, variazioni)")
    p.add_argument("--mappa", default=str(Path(__file__).resolve().parents[2] / "fase5-sito" / "sito" / "dati" / "mappa"),
                   help="cabine-raccordo: file di mappa dei comuni del sito")
    p.add_argument("--linee-luoghi", help="cabine-raccordo: JSON {linee, luoghi} già estratti (altrimenti, con "
                                          "--verifica e il PBF, si estraggono)")
    p.add_argument("--documenti", nargs="*", default=[], help="cabine-raccordo: testi (pdftotext -layout) delle "
                                                             "appendici dei Piani di Sviluppo e-distribuzione")
    p.add_argument("--eccezioni", default=str(Path(__file__).resolve().parents[1] / "cabine_eccezioni.csv"),
                   help="cabine-raccordo: CSV delle verifiche a mano (predefinito fase7-territorio/cabine_eccezioni.csv)")
    p.add_argument("--verifica", action="store_true", help="cabine-raccordo: secondo passaggio di verifica")
    p.add_argument("--comuni-ed", help="cabine-raccordo: JSON degli attributi di View_ComuniGestitiED2021Is "
                                       "(se manca si scarica)")
    p.add_argument("--cache-raccordo", help="comuni-raccordo: cartella dei file scaricati da geojson-italy "
                                           "(predefinito DEST/sorgenti; ~360 MB, fuori dal repository)")
    p.add_argument("--aggiorna-repository", action="store_true",
                   help="comuni-raccordo: riscrive anche territorio/cambi_codice_comuni.json (il file nel repository)")
    p.add_argument("--commit", help="comuni-raccordo-blocca: commit di geojson-italy da adottare")
    a = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)

    if a.comando == "istat-sezioni-2011":
        from . import istat_sezioni as IS
        if not a.dest:
            p.error("istat-sezioni-2011 richiede --dest")
        reg = [int(x) for x in a.regioni.split(",") if x.strip()] if a.regioni else None
        print(json.dumps(IS.prepara(Path(a.dest), Path(a.zip) if a.zip else None, a.confini, reg), ensure_ascii=False))
        return 0

    if a.comando in ("comuni-raccordo", "comuni-raccordo-blocca"):
        from . import raccordo_comuni as RC
        if a.comando == "comuni-raccordo-blocca":
            cache = Path(a.cache_raccordo or ".cache_geojson_italy")
            b = RC.blocca(cache, a.commit)
            print(f"Bloccato {b['repository']} al commit {b['commit']} ({b['data_commit']}); "
                  "rieseguire comuni-raccordo --aggiorna-repository e le prove")
            return 0
        if not a.dest:
            p.error("comuni-raccordo richiede --dest")
        base = RC.scarica(Path(a.cache_raccordo or Path(a.dest) / "sorgenti"))
        n = RC.costruisci(base, Path(a.dest), a.aggiorna_repository)
        print(f"{n['comuni']} comuni in {n['versioni']} versioni, {n['intervalli']} intervalli "
              f"({n['correnti']} comuni oggi), {n['cambi']} cambi di codice. Fonte: {RC.ATTRIBUZIONE}")
        print(f"Creati in {a.dest}: comuni_versioni.csv, comuni_intervalli.csv, cambi_codice_comuni.json, INDEX.csv, "
              "fonte.json" + (" (e territorio/cambi_codice_comuni.json)" if a.aggiorna_repository else ""))
        return 0

    if a.comando == "immobili-pa-sito":
        if not (a.dest and a.tessere and a.indice):
            p.error("immobili-pa-sito richiede --dest, --tessere e --indice")
        print(immobili_pa_sito.prepara(Path(a.dest), a.anno, Path(a.tessere), Path(a.indice),
                                       immobili_pa.ATTRIBUZIONE.format(anno=a.anno)))
        return 0

    if a.comando == "immobili-pa":
        if not a.dest:
            p.error("immobili-pa richiede --dest")
        dest = Path(a.dest)
        f = dest / f"mef_immobili_pa_{a.anno}.parquet"
        if not f.exists():
            f = immobili_pa.scarica_mef(dest, a.anno)
        beni = pd.read_parquet(f, dtype_backend="pyarrow")
        reg = [x.strip().upper() for x in a.regioni_ade.split(",")] if a.regioni_ade else None
        pol = immobili_pa.scarica_poligoni(dest, beni, reg)
        del beni  # componi rilegge il parquet a pezzi: la tabella intera non serve più
        print(immobili_pa.componi(f, pol, dest, a.anno))
        return 0

    if a.comando == "anncsu-scarica":
        if not a.dest:
            p.error("anncsu-scarica richiede --dest")
        istat = None
        if a.regioni:
            if not a.comuni:
                p.error("--regioni richiede --comuni")
            reg = [x.strip().zfill(2) for x in a.regioni.split(",")]
            cm = _comuni(a.comuni)
            istat = set(cm[cm.regione_cod.isin(reg)].istat)
        f = anncsu.scarica(Path(a.dest), zip_locale=Path(a.zip) if a.zip else None, istat=istat)
        print(f"Creato {f}")
        return 0

    if a.comando == "cabine-raccordo":
        from . import cabine
        for k in ("dati_cp", "osm", "aree_gse", "istat", "dest"):
            if not getattr(a, k):
                p.error(f"cabine-raccordo richiede --{k.replace('_', '-')}")
        if a.scarica_gse:
            cabine.scarica_aree_gse(Path(a.aree_gse))
        cg = json.loads(Path(a.comuni_ed).read_text(encoding="utf-8")) if a.comuni_ed else cabine.scarica_comuni_gestiti()
        linee = luoghi = docs = None
        if a.verifica:
            if a.linee_luoghi:
                ll = json.loads(Path(a.linee_luoghi).read_text(encoding="utf-8"))
                linee, luoghi = ll["linee"], ll["luoghi"]
            elif a.osm.endswith(".pbf"):
                linee, luoghi = cabine.estrai_linee_luoghi(Path(a.osm))
            else:
                p.error("--verifica richiede --linee-luoghi oppure il PBF in --osm")
            docs = [d for f in a.documenti for d in cabine.schede_piano_sviluppo(
                Path(f).read_text(encoding="utf-8"), Path(f).stem)]
        r = cabine.costruisci(Path(a.dati_cp), Path(a.osm), Path(a.aree_gse), Path(a.mappa), Path(a.istat),
                              Path(a.dest), comuni_gestiti=cg, linee=linee, luoghi=luoghi, documenti=docs,
                              eccezioni=cabine.leggi_eccezioni(Path(a.eccezioni)))
        for x in r["avvisi_eccezioni"]:
            print("Avviso:", x)
        if r["verifica"]:
            print(f"Secondo passaggio: prima {r['verifica']['prima']}, dopo {r['verifica']['dopo']}")
        print(f"Cabine e-distribuzione: {r['cabine']}; esiti: {dict(r['esiti'])}; aree GSE {r['versione_ac']}")
        print(f"Creati in {a.dest}: raccordo_cp.csv, cabine_primarie.geojson, comuni_criticita.json, "
              "comuni_non_concessionari.json, osm_sottostazioni.geojson")
        return 0

    if not a.file or not a.comuni:
        p.error("patrimonio richiede il file degli edifici e --comuni")
    chiave = os.environ.get("ZORNADE_API_KEY") or (Path(a.chiave_file).read_text().strip() if a.chiave_file else "")
    df = patrimonio.leggi(a.file)
    idx = anncsu.Indirizzario(a.anncsu) if a.anncsu else None
    ris = patrimonio.geolocalizza(df, Zornade(chiave, Path(a.cache)), _comuni(a.comuni), a.dettagli, idx)
    base = Path(a.uscita) if a.uscita else Path(a.file).with_suffix("")
    ris.to_csv(f"{base}_geolocalizzato.csv", sep=";", index=False)
    Path(f"{base}_punti.geojson").write_text(json.dumps(patrimonio.geojson(ris), ensure_ascii=False), encoding="utf-8")
    print(patrimonio.riepilogo(ris))
    print(f"Creati {base}_geolocalizzato.csv e {base}_punti.geojson")
    return 0


if __name__ == "__main__":
    sys.exit(main())
