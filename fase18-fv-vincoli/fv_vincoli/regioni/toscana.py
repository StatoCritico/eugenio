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

Dal 18/12/2026 (agente `centro`) anche i beni paesaggistici del PIT con valenza di piano paesaggistico (CC BY-SA 4.0) e il
vincolo idrogeologico (CC BY 4.0), che dentro la Toscana prendono il posto degli strati nazionali (`sostituisce`):

  tos_pit_136                  art. 136 – immobili e aree di notevole interesse pubblico (vt_pae1a_polygon, D.C.R. 82/2022)
  tos_pit_142_acque            art. 142 c. 1 lett. a, b, c – costa, laghi (D.C.R. 9/2024), fiumi (fasce di 150 m del PIT)
  tos_pit_142_montagne         lett. d, e – montagne oltre 1.200 m e circhi glaciali
  tos_pit_142_boschi           lett. g – boschi (D.C.R. 93/2018)
  tos_pit_142_umide            lett. i – zone umide
  tos_pit_142_archeo           lett. m – zone di interesse archeologico
  tos_vincolo_idrogeologico    R.D.L. 3267/1923 (mosaico delle Province, Regione Toscana, 2007, corretto nel 2018)

Fonte del PIT: archivio unico `INTEGRAZIONE_DEL_PIT_CON_VALENZA_DI_PIANO_PAESAGGISTICO.7z` (236 MB, Geoscopio, licenza
nel file `licenza_ccbysa.pdf`: «Il dataset è rilasciato con licenza CC BY-SA 4.0»); si estraggono solo gli shapefile
vigenti (le cartelle dei dati storici restano fuori). Lettere f (parchi: strato nazionale `aree_protette`) e h (usi
civici: il PIT ha solo l'elenco dei Comuni) non si prendono. Il reticolo di gestione della L.R. 79/2012 (fascia di
polizia idraulica) è pubblicato solo come allegato delle delibere sul sito della Regione, che non risponde ai programmi
(403): voce `tos_reticolo_lr79` nell'Allegato 2.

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
URL_PIT = ("https://www502.regione.toscana.it/geoscopio/download/piano_paesaggistico/progetto_qgis/"
           "INTEGRAZIONE_DEL_PIT_CON_VALENZA_DI_PIANO_PAESAGGISTICO.7z")
URL_VINCOLO_IDROGEOLOGICO = "https://www502.regione.toscana.it/geoscopio/download/tematici/rd3267_1923/rd3267_1923.zip"
# (18/12/2026) shapefile vigenti del PIT per strato: (nome del file senza estensione, tipo leggibile). Le versioni storiche
# hanno lo stesso nome in sottocartelle («validi fino al 2024», «vt_pae_lett_g_dal_…», «vt_pae1a_polygon_dal_…»): si
# prendono solo i file nella cartella della lettera, non nelle sottocartelle.
PIT = {
    "tos_pit_136": [("vt_pae1a_polygon", "art. 136 – immobili e aree di notevole interesse pubblico")],
    "tos_pit_142_acque": [("vt_pae_lett_a", "art. 142 c. 1 lett. a – territori costieri (300 m)"),
                          ("vt_pae_lett_b", "art. 142 c. 1 lett. b – territori contermini ai laghi (300 m)"),
                          ("vt_pae_lett_c", "art. 142 c. 1 lett. c – fiumi, torrenti, corsi d'acqua (150 m)")],
    "tos_pit_142_montagne": [("vt_pae_lett_d", "art. 142 c. 1 lett. d – montagne oltre 1.200 m"),
                             ("vt_pae_lett_e", "art. 142 c. 1 lett. e – circhi glaciali")],
    "tos_pit_142_boschi": [("vt_pae_lett_g_2018", "art. 142 c. 1 lett. g – territori coperti da foreste e boschi")],
    "tos_pit_142_umide": [("vt_pae_lett_i", "art. 142 c. 1 lett. i – zone umide")],
    "tos_pit_142_archeo": [("vt_pae_lett_m", "art. 142 c. 1 lett. m – zone di interesse archeologico")],
}
# cartella della lettera di ogni file (per escludere le copie storiche nelle sottocartelle)
CARTELLE_PIT = {"vt_pae1a_polygon": "immobili_ed_aree_di_notevole_interesse_pubblico",
                "vt_pae_lett_a": "Lett_a_territori_costieri", "vt_pae_lett_b": "Lett_b_territori_contermini_ai_laghi",
                "vt_pae_lett_c": "Lett_c_fiumi_torrenti_corsi_acqua_RD_1775_1933",
                "vt_pae_lett_d": "Lett_d_montagne_oltre_1200_mslm", "vt_pae_lett_e": "Lett_e_circhi_glaciali",
                "vt_pae_lett_g_2018": "Lett_g_territori_coperti_da_foreste_e_da_boschi",
                "vt_pae_lett_i": "Lett_i_zone_umide", "vt_pae_lett_m": "Lett_m_zone_di_interesse_archeologico"}
SEMPLIFICA_BOSCHI_M = 1.0     # i boschi sono 135 MB di vertici: 1 m nel sistema d'origine, sotto la scala 1:10.000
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


# ---------------------------------------------------------------------------------------------- PIT e vincolo (18/12/2026)
def file_pit_da_estrarre(nomi_archivio: list[str]) -> list[str]:
    """Membri dell'archivio del PIT da estrarre: i file (shp, shx, dbf, prj, cpg) degli shapefile vigenti di `PIT`, solo
    quelli nella cartella della lettera (le copie storiche con lo stesso nome stanno nelle sottocartelle)."""
    out = []
    for m in nomi_archivio:
        p = m.replace("\\", "/").split("/")
        if len(p) < 2 or ".." in p:
            continue
        base, _, est = p[-1].rpartition(".")
        if est.lower() in ("shp", "shx", "dbf", "prj", "cpg") and base in CARTELLE_PIT and p[-2] == CARTELLE_PIT[base]:
            out.append(m)
    return out


def _estrai_pit(tmp: Path) -> Path:
    """Scarica l'archivio 7z del PIT ed estrae gli shapefile vigenti in `tmp/pit` (py7zr o, se manca, il comando 7z)."""
    from ..scaricatori import scarica_file
    tmp.mkdir(parents=True, exist_ok=True)
    arch = tmp / "pit.7z"
    scarica_file(URL_PIT, arch)
    cartella = tmp / "pit"
    if cartella.exists():
        import shutil
        shutil.rmtree(cartella)
    cartella.mkdir(parents=True)
    try:
        import py7zr
        with py7zr.SevenZipFile(arch) as z:
            scelti = file_pit_da_estrarre(z.getnames())
        with py7zr.SevenZipFile(arch) as z:
            z.extract(path=cartella, targets=scelti)
    except ImportError:
        import subprocess
        elenco = subprocess.run(["7z", "l", "-slt", str(arch)], check=True, capture_output=True, text=True).stdout
        nomi = [r[7:] for r in elenco.splitlines() if r.startswith("Path = ")]
        scelti = file_pit_da_estrarre(nomi)
        subprocess.run(["7z", "x", "-y", f"-o{cartella}", str(arch), *scelti], check=True, capture_output=True)
    if not scelti:
        raise RuntimeError("archivio del PIT: nessuno shapefile atteso (struttura cambiata?)")
    return cartella


def trova_shp(cartella: Path, nome: str) -> Path:
    """Lo shapefile vigente `nome` dentro la cartella estratta (nella cartella della sua lettera)."""
    for p in Path(cartella).rglob(f"{nome}.shp"):
        if p.parent.name == CARTELLE_PIT.get(nome, p.parent.name):
            return p
    raise RuntimeError(f"PIT: manca {nome}.shp")


def _nome_pit(nome_file: str, tipo: str, a: dict) -> str:
    al = {str(k).lower(): v for k, v in a.items()}
    if nome_file == "vt_pae1a_polygon":
        cod = al.get("vin_cod") or ""
        return f"{tipo}: vincolo {cod}".strip() if cod else tipo
    for k in ("nome", "nome_siste", "desc", "comune", "loc"):
        v = al.get(k)
        if v not in (None, "", " "):
            return f"{tipo}: {str(v).strip()[:120]}"
    return tipo


ATTRIBUTI_PIT = ("vin_cod", "id_bene", "prov", "data_rev", "val_mibac", "codice", "nome", "comune", "nome_siste", "tipo")


def righe_pit(sid: str, cartella: Path, bbox=None) -> tuple[list, dict]:
    """Righe di uno strato del PIT dagli shapefile estratti (Gauss-Boaga fuso Ovest, EPSG:3003 nei .prj)."""
    from ..scaricatori import leggi_vettoriale
    out = []
    for nome, tipo in PIT[sid]:
        shp = trova_shp(cartella, nome)
        semplifica = SEMPLIFICA_BOSCHI_M if sid == "tos_pit_142_boschi" else 0.0
        for g, a in leggi_vettoriale(shp, semplifica_m=semplifica, bbox=bbox):
            al = {str(k).lower(): v for k, v in a.items()}
            out.append((g, _nome_pit(nome, tipo, a), nome,
                        {k: al[k] for k in ATTRIBUTI_PIT if al.get(k) not in (None, "")}))
    if not out:
        raise RuntimeError(f"{sid}: nessun elemento")
    return out, {"edizione": "PIT-PPR (D.C.R. 37/2015) con gli aggiornamenti D.C.R. 93/2018 (boschi), 82/2022 (art. 136), "
                             "9/2024 (laghi)", "file": [n for n, _t in PIT[sid]]}


def _prj_3003() -> str:
    from pyproj import CRS
    return CRS.from_epsg(3003).to_wkt("WKT1_ESRI")


def righe_vincolo_idrogeologico(tmp: Path, bbox=None) -> tuple[list, dict]:
    """Vincolo idrogeologico (R.D.L. 3267/1923) dal Geoscopio: zip con dentro un altro zip; lo shapefile non ha il .prj
    (il «_leggimi.txt» dice Gauss-Boaga fuso Ovest, EPSG:3003): si scrive il .prj prima di leggerlo."""
    from ..scaricatori import estrai_zip, scarica_file
    tmp.mkdir(parents=True, exist_ok=True)
    z = tmp / "rd3267_1923.zip"
    scarica_file(URL_VINCOLO_IDROGEOLOGICO, z)
    esterna = estrai_zip(z, tmp / "rd3267_1923")
    interno = next(esterna.rglob("*.zip"), None)
    cartella = estrai_zip(interno, tmp / "rd3267_1923_shp") if interno else esterna
    return righe_vincolo_da_cartella(cartella, bbox)


def righe_vincolo_da_cartella(cartella: Path, bbox=None) -> tuple[list, dict]:
    from ..scaricatori import leggi_vettoriale
    shp = next(Path(cartella).rglob("*.shp"), None)
    if shp is None:
        raise RuntimeError("rd3267_1923.zip: manca lo shapefile")
    prj = shp.with_suffix(".prj")
    if not prj.exists():
        prj.write_text(_prj_3003())
    out = []
    for g, a in leggi_vettoriale(shp, bbox=bbox):
        out.append((g, "vincolo idrogeologico (R.D.L. 3267/1923)", "vincolo_idrogeologico",
                    {k.lower(): a[k] for k in ("ID_IDR", "ATTO") if a.get(k) not in (None, "")}))
    if not out:
        raise RuntimeError("vincolo idrogeologico: nessun elemento")
    return out, {"edizione": "mosaico delle perimetrazioni provinciali (2007), correzione Giannutri 2018",
                 "nota_geometria": "Gauss-Boaga fuso Ovest (EPSG:3003) dichiarato nel _leggimi.txt, .prj assente"}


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
    pit: dict[str, Path] = {}

    def cartella_pit():
        if "c" not in pit:
            pit["c"] = _estrai_pit(tmp)
        return pit["c"]

    for sid in PIT:
        racc[sid] = (lambda sid=sid, **_k: righe_pit(sid, cartella_pit()))
    racc["tos_vincolo_idrogeologico"] = lambda **_k: righe_vincolo_idrogeologico(tmp)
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
    "tos_pit_142_boschi": "Perimetro ricognitivo del PIT (D.C.R. 93/2018): il bosco vale per lo stato dei luoghi "
                          "(L.R. 39/2000 art. 3), da verificare sul posto.",
    "tos_pit_142_acque": "Fasce del PIT (Elaborato 7B): fanno fede le esclusioni dell'art. 142 c. 2 e l'Allegato L "
                         "(elenco dei corsi d'acqua riconosciuti).",
    "tos_vincolo_idrogeologico": "Mosaico regionale delle perimetrazioni provinciali (2007): la Regione non ne garantisce "
                                 "correttezza ed esaustività; fa fede l'ente competente (Unione di Comuni, Città "
                                 "metropolitana, Comune).",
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
