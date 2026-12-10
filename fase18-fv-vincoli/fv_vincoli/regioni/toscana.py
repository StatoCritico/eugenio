"""Toscana (10/12/2026): strati per le ulteriori aree idonee della L.R. Toscana 3/12/2026 n. 35.

Legge: L.R. 3 dicembre 2026, n. 35 «Disposizioni in materia di promozione e produzione di energia rinnovabile» (BURT
n. 69 del 09/12/2026, in vigore dal 10/12/2026; abroga la L.R. 11/2011). Le regole stanno in `../regole_idonee.toml`
(prefisso `tos_`); qui solo gli strati che servono a valutarle, tutti da fonti ufficiali della Regione in CC BY 4.0:

  tos_strade_regionali_doppie  art. 3 c. 1 lett. g: «rete stradale regionale a doppia carreggiata» → tratti delle strade
                               regionali (classe amministrativa «Strada Regionale», proprietà Regione) a «carreggiate
                               separate» del grafo stradale regionale (Geoscopio, archivio `iternet.zip`, elementi
                               stradali `elem_strad`), in esercizio, fuori dalle gallerie. In pratica la S.G.C.
                               FI-PI-LI (~196 km) e pochi tratti della Cassia, del raccordo di Drove e della variante di
                               Ponsacco. I tratti della FI-PI-LI che il grafo segna a carreggiata unica (rotatorie,
                               svincoli, ~49 km) restano fuori: scelta prudente, da confermare.
  tos_ferrovie                 art. 3 c. 1 lett. g: «rete ferroviaria» → grafo ferroviario regionale (stesso archivio,
                               `elem_ferr`), linee in esercizio (cod_sta 0200), fuori dalle gallerie (cod_sed 0700).
  tos_siti_bonifica            art. 3 c. 1 lett. j: «siti oggetto di bonifica» → SISBON (Regione Toscana, Geoscopio,
                               estrazione al 31/12/2024), solo i procedimenti ATTIVI (come la D14 per l'Emilia-Romagna).
                               Sono PUNTI (il perimetro del sito non è pubblicato): la fascia di 200 m si misura dal
                               punto, per questo la regola ha affidabilità «media» (idonea da confermare).

Gli esiti hanno `fasce` (quota del terreno entro le distanze delle regole, come gli strati delle infrastrutture), così la
regola sa se il terreno è INTERAMENTE entro 300 m (o 200 m). Il grafo stradale e ferroviario della Regione è del 2019
(ultimo `iternet.zip`: 10/10/2025): strade nuove o dismesse dopo non ci sono.

Sull'host (venv della fase 18, con pyogrio):
    python -m fv_vincoli scarica --modulo regioni.toscana              (scarica in FV_VINCOLI_TMP/toscana e costruisce)
    python -m fv_vincoli.regioni.toscana scarica [--dest DIR] [--tmp DIR] [--solo tos_ferrovie …]
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
import zipfile
from pathlib import Path

from .. import DATI, TEMPORANEI
from ..archivio import bbox_allargato, cerca, in_metri
from . import costruisci_tutti, strati_modulo, valuta as valuta_regione

log = logging.getLogger(__name__)
MODULO = "regioni.toscana"
REGIONE = "Toscana"
URL_GRAFO = "https://www502.regione.toscana.it/geoscopio/download/grafo_stradale/iternet.zip"
URL_BONIFICHE = "https://www502.regione.toscana.it/geoscopio/download/tematici/bonifiche/siti_bonifiche.zip"
# filtri sul grafo (codici dal documento ALL_1_ITN_ST_grafo_ferroviario v.1.5.6 contenuto nell'archivio). Le colonne
# del filtro vanno lette anche se non servono dopo: con pyogrio un `where` su colonne non lette non trova niente.
WHERE_STRADE = ("tipo_prop = 'Regione' AND comp_ele = 'carreggiate separate' "
                "AND stat_eserc NOT IN ('in disuso', 'in costruzione') AND sede_ele NOT LIKE '%galleria%'")
WHERE_FERROVIE = "cod_sta = '0200' AND cod_sed <> '0700'"


# ---------------------------------------------------------------------------------------------- scarico (solo host)
def _shp_dal_grafo(tmp: Path, nomi: tuple[str, ...]) -> dict[str, Path]:
    """Estrae gli shapefile `nomi` (senza estensione) dall'archivio del grafo: zip esterno → zip interno → iternet/shp/."""
    from ..scaricatori import scarica_file
    tmp.mkdir(parents=True, exist_ok=True)
    esterno = tmp / "iternet.zip"
    scarica_file(URL_GRAFO, esterno)
    cartella = tmp / "iternet_shp"
    cartella.mkdir(exist_ok=True)
    out = {}
    with zipfile.ZipFile(esterno) as z:
        interno = [n for n in z.namelist() if n.lower().endswith(".zip")]
        if not interno:
            raise RuntimeError("iternet.zip: manca l'archivio interno")
        with z.open(interno[0]) as f_int, zipfile.ZipFile(f_int) as zi:
            for nome in nomi:
                for est in ("shp", "shx", "dbf", "prj", "cpg"):
                    m = f"iternet/shp/{nome}.{est}"
                    if m in zi.namelist():
                        (cartella / f"{nome}.{est}").write_bytes(zi.read(m))
                out[nome] = cartella / f"{nome}.shp"
                if not out[nome].exists():
                    raise RuntimeError(f"iternet.zip: manca {nome}.shp")
    return out


def _nome_strada(a: dict) -> str:
    return " ".join(str(a.get("den_estesa") or a.get("den_breve") or "strada regionale").split())


def righe_strade(shp: Path) -> tuple[list, dict]:
    from ..scaricatori import leggi_vettoriale
    out = []
    for g, a in leggi_vettoriale(shp, colonne=["den_estesa", "den_breve", "comp_ele", "tipo_ele", "cod_reg", "tipo_prop", "stat_eserc", "sede_ele"],
                                 where=WHERE_STRADE):
        out.append((g, _nome_strada(a), "strada_regionale_doppia_carreggiata",
                    {k: a[k] for k in ("comp_ele", "tipo_ele", "cod_reg") if a.get(k)}))
    if not out:
        raise RuntimeError("grafo stradale: nessun tratto di strada regionale a carreggiate separate")
    return out, {"filtro": WHERE_STRADE, "edizione": "grafo stradale regionale (iternet), dati 2019"}


def righe_ferrovie(shp: Path) -> tuple[list, dict]:
    from ..scaricatori import leggi_vettoriale
    out = []
    for g, a in leggi_vettoriale(shp, colonne=["den_uff", "den_cnv", "num_bin", "tip_ele", "cod_sta", "cod_sed"], where=WHERE_FERROVIE):
        nome = " ".join(str(a.get("den_uff") or a.get("den_cnv") or "linea ferroviaria").split())
        out.append((g, nome, "ferrovia_in_esercizio",
                    {k: a[k] for k in ("num_bin", "tip_ele") if a.get(k) not in (None, "")}))
    if not out:
        raise RuntimeError("grafo ferroviario: nessuna linea in esercizio")
    return out, {"filtro": WHERE_FERROVIE, "edizione": "grafo ferroviario regionale (iternet), dati 2019"}


def _attivo(a: dict) -> bool:
    """Procedimento attivo nel SISBON (colonna «ATTIVO/ CHIUSO»; il nome cambia di spazi tra le estrazioni)."""
    for k, v in a.items():
        if "attivo" in k.lower().replace(" ", "") and "chiuso" in k.lower():
            return str(v or "").strip().upper() == "ATTIVO"
    return False


def righe_bonifiche(tmp: Path) -> tuple[list, dict]:
    from ..scaricatori import leggi_vettoriale, scarica_file
    tmp.mkdir(parents=True, exist_ok=True)
    z = tmp / "siti_bonifiche.zip"
    scarica_file(URL_BONIFICHE, z)
    cartella = tmp / "siti_bonifiche"
    with zipfile.ZipFile(z) as zz:
        zz.extractall(cartella)
    gpkg = next(cartella.rglob("*.gpkg"), None)
    if gpkg is None:
        raise RuntimeError("siti_bonifiche.zip: manca il GeoPackage")
    from pyogrio import list_layers
    strato = next((n for n, tipo in list_layers(gpkg) if tipo and "point" in str(tipo).lower()), None)
    out, tutti = [], 0
    for g, a in leggi_vettoriale(gpkg, layer=strato):
        tutti += 1
        if not _attivo(a):
            continue
        cod = next((str(v) for k, v in a.items() if k.lower().startswith("codice regionale")), "")
        stato = next((str(v) for k, v in a.items() if k.lower().startswith("stato corrente")), "")
        motivo = next((str(v) for k, v in a.items() if k.lower().startswith("motivo")), "")
        comune = str(a.get("Comune") or "")
        out.append((g, f"{cod} {comune}".strip() or "sito in bonifica", "sito_bonifica_attivo",
                    {"codice": cod, "comune": comune, "stato": stato[:160], "motivo": motivo}))
    if not out:
        raise RuntimeError("SISBON: nessun procedimento attivo")
    return out, {"edizione": "SISBON, estrazione al 31/12/2024", "punti_totali": tutti, "punti_attivi": len(out),
                 "nota_geometria": "punti (coordinate Gauss-Boaga del procedimento), non perimetri"}


def scarica(dest: Path = DATI, solo: list[str] | None = None, tmp: Path | None = None) -> dict:
    tmp = Path(tmp or TEMPORANEI) / "toscana"
    shp: dict[str, Path] = {}

    def grafo(nome):
        if not shp:
            shp.update(_shp_dal_grafo(tmp, ("elem_strad", "elem_ferr")))
        return shp[nome]

    racc = {"tos_strade_regionali_doppie": lambda **_k: righe_strade(grafo("elem_strad")),
            "tos_ferrovie": lambda **_k: righe_ferrovie(grafo("elem_ferr")),
            "tos_siti_bonifica": lambda **_k: righe_bonifiche(tmp)}
    return costruisci_tutti(MODULO, racc, Path(dest), solo)


costruisci = scarica


# ---------------------------------------------------------------------------------------------- valutazione
def distanze_regole(sid: str) -> list[float]:
    """Distanze (m) che le regole delle aree idonee chiedono per lo strato (entro_m, oltre_m; 0 per «dentro»)."""
    from ..idonee import carica_regole
    out = set()
    for r in carica_regole().get("regola", []):
        c = r.get("condizione") or {}
        if c.get("strato") != sid:
            continue
        out.add(0.0 if c.get("dentro") else float(c.get("entro_m") or 0))
        if c.get("oltre_m"):
            out.add(float(c["oltre_m"]))
    return sorted(out)


def fasce(terreno, elementi: list[tuple], distanze: list[float]) -> list[dict]:
    """Quota del terreno entro ogni distanza dagli elementi e distanza minima (formato degli strati delle
    infrastrutture: [{m, tipi: None, quota, distanza_m}])."""
    import shapely
    t_m = in_metri(terreno)
    sup = t_m.area or 1.0
    geo = [in_metri(g) for g, _n, _t, _a in elementi if g is not None and not g.is_empty]
    out = []
    for m in distanze:
        if not geo:
            out.append({"m": m, "tipi": None, "quota": 0.0, "distanza_m": None})
            continue
        u = shapely.union_all(geo)
        zona = u.buffer(m, quad_segs=16) if m > 0 else u
        q = float(t_m.intersection(zona).area) / sup if zona.intersects(t_m) else 0.0
        out.append({"m": m, "tipi": None, "quota": round(min(1.0, q), 4), "distanza_m": round(float(t_m.distance(u)), 1)})
    return out


NOTE = {
    "tos_strade_regionali_doppie": "Tratti a carreggiate separate delle strade regionali dal grafo stradale della Regione "
                                   "Toscana (dati 2019): la qualifica di «rete stradale regionale a doppia carreggiata» "
                                   "(L.R. 35/2026 art. 3 c. 1 lett. g) va confermata con l'ente gestore.",
    "tos_ferrovie": "Linee in esercizio del grafo ferroviario della Regione Toscana (dati 2019), distanza dall'asse.",
    "tos_siti_bonifica": "Procedimenti attivi del SISBON (estrazione al 31/12/2024) come PUNTI: la distanza di 200 m va "
                         "misurata dal perimetro del sito, da chiedere al Comune o alla Regione.",
}


def valuta(terreno, ctx: dict) -> list[dict]:
    dati = Path(ctx.get("dati") or DATI)
    out = valuta_regione(MODULO, terreno, ctx)
    per_id = {s["id"]: s for s in strati_modulo(MODULO)}
    for e in out:
        s = per_id.get(e.get("strato"))
        if not s or e.get("pertinente") is False or e.get("esito") == "non_disponibile":
            continue
        dist = distanze_regole(s["id"])
        if dist:
            try:
                el = cerca(dati / f"{s['id']}.sqlite", bbox_allargato(terreno, max(dist) + 10))
                e["fasce"] = fasce(terreno, el, dist)
            except Exception:   # noqa: BLE001 - senza fasce la regola ripiega sulla distanza minima
                log.exception("%s: fasce non calcolate", s["id"])
        if e.get("esito") in ("interferenza", "fascia", "vicino") and NOTE.get(s["id"]):
            e["nota"] = ((e.get("nota") or "") + " " + NOTE[s["id"]]).strip()
    return out


def main(argv=None) -> int:
    a = argparse.ArgumentParser(prog="fv_vincoli.regioni.toscana")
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
