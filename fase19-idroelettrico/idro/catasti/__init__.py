"""Catasti regionali delle derivazioni idroelettriche (20/12/2026, richiesta di Paolo: «tutti insieme in un'unica pull»).

Un modulo per fonte in questa cartella, con lo stesso contratto, letto da `impianti.costruisci(catasti=…)` e dalla riga
di comando `python -m idro impianti --catasti tutti` (o `--catasti bolzano,liguria`, o `--catasti bolzano=file.json`).
Ricerca delle fonti: `documenti/DERIVAZIONI_REGIONALI_2026-12-19.md`.

Contratto di ogni modulo `idro/catasti/<nome>.py`:

* `FONTE`        identificativo della fonte negli archivi, `"cat_<nome>"` (entra in `priorita` di `regole.toml`);
* `NOME`         nome leggibile («Provincia autonoma di Bolzano – Derivazioni d'acqua»);
* `ATTRIBUZIONE` testo dell'attribuzione con la licenza;
* `LICENZA`      `"CC0 1.0"`, `"CC BY 4.0"`, `"IODL 2.0"`… (solo licenze che permettono di mostrare e ridistribuire);
* `URL`          servizio da cui si scarica (o scheda dei metadati);
* `scarica(dest: Path) -> Path`  scarica i dati grezzi (solo i campi che servono, filtrati all'uso idroelettrico quando il
  servizio lo permette) in un file JSON e lo restituisce; usa `impianti._apri` (verifica dei certificati sempre accesa);
* `leggi(file: Path) -> list[dict]`  elementi costruiti con `impianti._elemento(FONTE, id, tipo, lon, lat, nome, …)`.

Regole degli elementi:

* solo l'uso **idroelettrico** (forza motrice, produzione di energia);
* per ogni pratica (concessione) una **centrale** — alla restituzione se c'è, altrimenti al punto della derivazione,
  con `posizione` "esatta" / "restituzione" / "baricentro" secondo il caso — con `potenza_mw` se la fonte la dà
  (anche la potenza nominale di concessione, in `potenza_concessione_kw`), `pratica`, `stato` / `stato_concessione`,
  `fiume` o `corpo_idrico`, `comune`, `q_media_m3s`/`qmax_m3s`, `salto_m`, `scadenza` quando ci sono; e una **presa** per
  ogni punto di presa con `collegato_a=[{"verso": "valle", "id": <id_fonte della centrale>}]` (serve ai tratti sottesi);
  le restituzioni in più come elementi `restituzione` collegati alla centrale;
* **mai** titolari, concessionari, codici fiscali, riferimenti catastali, indirizzi di persone: quei campi non si leggono
  nemmeno nei campioni delle prove (svuotati);
* `licenza` e `tabella` (strato di origine) in ogni elemento, come gli altri lettori.

Ogni modulo ha la sua prova `tests/test_catasto_<nome>.py` con un **campione vero** della risposta del servizio
(`tests/dati/catasto_<nome>_campione.json`, titolari svuotati).
"""
from __future__ import annotations

import importlib
import logging
from pathlib import Path
from types import ModuleType

log = logging.getLogger(__name__)

# ordine = ordine di lettura; il modulo che manca si salta
NOMI = ("bolzano", "trento", "veneto", "fvg", "vda", "liguria", "piemonte", "milano", "toscana", "calabria", "basilicata")


def moduli() -> dict[str, ModuleType]:
    out = {}
    for n in NOMI:
        try:
            out[n] = importlib.import_module(f"{__name__}.{n}")
        except ModuleNotFoundError as e:
            if e.name != f"{__name__}.{n}":
                raise
    return out


def confermata(m: ModuleType) -> bool:
    return "confermare" not in str(getattr(m, "LICENZA", "")).lower()


def scelta(testo: str | None) -> dict[str, str]:
    """«tutti» → tutti i moduli da scaricare; «bolzano,liguria» → quelli; «bolzano=file.json» → dal file."""
    if not testo:
        return {}
    disponibili = moduli()
    if testo.strip() == "tutti":
        # (20/12/2026) «tutti» = solo i catasti con una licenza confermata; quelli «da confermare» (FVG) solo se
        # nominati uno per uno, dopo la decisione di Paolo
        return {n: "scarica" for n, m in disponibili.items() if confermata(m)}
    out = {}
    for pezzo in testo.split(","):
        nome, _, file = pezzo.strip().partition("=")
        if nome not in disponibili:
            raise SystemExit(f"catasto sconosciuto: {nome} (disponibili: {', '.join(disponibili)})")
        out[nome] = file or "scarica"
    return out


def leggi_tutti(scelti: dict[str, str], lavoro: Path) -> tuple[list[dict], dict, dict]:
    """Elementi, fonti usate e attribuzioni dei catasti scelti. Un catasto che non risponde si salta con un avviso:
    gli altri vanno avanti."""
    disponibili = moduli()
    elementi, usate, attribuzioni = [], {}, {}
    for nome, sorgente in scelti.items():
        m = disponibili[nome]
        try:
            f = Path(sorgente) if sorgente != "scarica" else m.scarica(Path(lavoro) / f"catasto_{nome}.json")
            e = m.leggi(f)
        except Exception as err:                       # noqa: BLE001 (un catasto giù non ferma gli altri)
            log.warning("catasto %s non letto: %s", nome, err)
            continue
        elementi += e
        usate[m.FONTE] = {"righe": len(e), "file": str(f), "url": m.URL, "licenza": m.LICENZA}
        attribuzioni[m.FONTE] = m.ATTRIBUZIONE
        log.info("catasto %s: %d elementi", nome, len(e))
    return elementi, usate, attribuzioni
