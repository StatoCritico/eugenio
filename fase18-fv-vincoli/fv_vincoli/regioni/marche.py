"""Marche (18/12/2026, agente `centro`): strati regionali per i vincoli del fotovoltaico a terra.

Solo strati (le regole delle aree idonee della Regione Marche stanno in un altro ramo, `claude/2026-12-16-marche-aree-
idonee`: qui nessuna regola). Ricerca del 18/12/2026 sul repertorio cartografico della Regione
(https://www.regione.marche.it/Regione-Utile/Ambiente/Cartografia-e-informazioni-territoriali/Repertorio, licenza della
pagina e dei dati: CC BY 4.0), sul GeoServer `wmscartografia.regione.marche.it` (solo limiti, reticoli cartografici,
ortofoto) e sui MapServer `map.regione.marche.it/arcgis` (rete ecologica, catasti):

  mrc_reticolo   reticolo idrografico regionale 1:10.000 aggiornato al DBGT 2019 (corsi d'acqua naturali e canali),
                 fascia di polizia idraulica di 10 m (R.D. 523/1904 art. 96 lett. f). Linee del 2024, EPSG:7792
                 (RDN2008 / UTM 33N). Prende il posto, nelle Marche, dello strato nazionale da OpenStreetMap
                 (`reticolo_polizia_idraulica`, altro ramo del 18/12/2026: `sostituisce` da aggiungere all'unione).

Non trovati come dato aperto (voci nell'Allegato 2, `allegati.toml`): PPAR e beni paesaggistici regionali (solo WebGIS
«edifici da tutelare» e PDF del PPAR 1989), vincolo idrogeologico (competenza delle Unioni montane e dei Comuni),
anagrafe dei siti contaminati (elenco ARPAM e Regione senza perimetri). Gli elettrodotti della CTR 2019 non ci sono
come linee (solo i sostegni/tralicci, punti): restano gli strati nazionali.

Il server `static.regione.marche.it` non manda il certificato intermedio GlobalSign: è in `../certificati/`.

Sull'host (venv della fase 18):
    python -m fv_vincoli scarica --modulo regioni.marche
    python -m fv_vincoli.regioni.marche scarica [--dest DIR] [--tmp DIR]
"""
from __future__ import annotations

import argparse
import json
import logging
import re
import sys
from pathlib import Path

from .. import DATI, TEMPORANEI
from . import costruisci_tutti, valuta as valuta_regione

log = logging.getLogger(__name__)
MODULO = "regioni.marche"
REGIONE = "Marche"
URL_RETICOLO = ("https://static.regione.marche.it/Portals/0/Paesaggio_Territorio_Urbanistica/Cartografia/Banche_dati/"
                "Idrografia-2019-Reticolo.zip")
# shapefile «uniti» (un elemento per tratto, con nome e codici): nome del file → tipo leggibile
FILE_RETICOLO = {"CorsoAcquaNaturale": "corso_acqua_naturale", "Canale": "canale"}
_CODICE = re.compile(r"^[a-z_]+_[a-z]?\d+$", re.I)          # «esino_2471», «esino_C11»: codici, non nomi


def nome_tratto(a: dict, tipo: str) -> str:
    n = " ".join(str(a.get("NOME_SCR") or "").split())
    leggibile = "corso d'acqua" if tipo == "corso_acqua_naturale" else "canale"
    if not n or _CODICE.match(n):
        bac = str(a.get("BACINO") or "").replace("_", " ")
        return f"{leggibile} senza nome (bacino {bac})" if bac else f"{leggibile} senza nome"
    return n


def righe_reticolo_da_cartella(cartella: Path, bbox=None) -> tuple[list, dict]:
    from ..scaricatori import leggi_vettoriale
    out = []
    for nome, tipo in FILE_RETICOLO.items():
        shp = next((p for p in Path(cartella).rglob(f"{nome}.shp")), None)
        if shp is None:
            raise RuntimeError(f"reticolo delle Marche: manca {nome}.shp")
        for g, a in leggi_vettoriale(shp, colonne=["NOME_SCR", "BACINO", "COD", "FID_1"], bbox=bbox):
            if g.geom_type not in ("LineString", "MultiLineString"):
                continue
            attr = {"codice": a.get("COD"), "id": a.get("FID_1"), "bacino": a.get("BACINO")}
            out.append((g, nome_tratto(a, tipo), tipo, {k: v for k, v in attr.items() if v not in (None, "")}))
    if not out:
        raise RuntimeError("reticolo delle Marche: nessun tratto")
    return out, {"edizione": "Idrografia regionale 1:10.000 aggiornata con il DBGT 2019 (file del 2024)",
                 "sistema": "EPSG:7792"}


def righe_reticolo(tmp: Path, bbox=None) -> tuple[list, dict]:
    from ..scaricatori import estrai_zip, scarica_file
    tmp.mkdir(parents=True, exist_ok=True)
    z = tmp / "Idrografia-2019-Reticolo.zip"
    scarica_file(URL_RETICOLO, z)
    return righe_reticolo_da_cartella(estrai_zip(z, tmp / "reticolo"), bbox)


def scarica(dest: Path = DATI, solo: list[str] | None = None, tmp: Path | None = None) -> dict:
    tmp = Path(tmp or TEMPORANEI) / "marche"
    return costruisci_tutti(MODULO, {"mrc_reticolo": lambda **_k: righe_reticolo(tmp)}, Path(dest), solo)


costruisci = scarica

NOTE = {"mrc_reticolo": "Tracciato del reticolo idrografico regionale (CTR 1:10.000 aggiornata al 2019): la fascia di "
                        "10 m si misura dal ciglio della sponda o dal piede dell'argine e vale per le acque pubbliche; "
                        "decidono il Genio civile regionale e, per i canali, il Consorzio di bonifica delle Marche."}


def valuta(terreno, ctx: dict) -> list[dict]:
    out = valuta_regione(MODULO, terreno, ctx)
    for e in out:
        if e.get("esito") in ("interferenza", "fascia", "vicino") and NOTE.get(e.get("strato")):
            e["nota"] = ((e.get("nota") or "") + " " + NOTE[e["strato"]]).strip()
    return out


def main(argv=None) -> int:
    a = argparse.ArgumentParser(prog="fv_vincoli.regioni.marche")
    a.add_argument("comando", choices=("scarica", "costruisci"))
    a.add_argument("--dest", type=Path, default=DATI)
    a.add_argument("--tmp", type=Path, default=None)
    a.add_argument("--solo", nargs="*", default=None)
    x = a.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    print(json.dumps(scarica(x.dest, x.solo, x.tmp), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
