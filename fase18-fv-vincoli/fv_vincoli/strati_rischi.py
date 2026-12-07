"""Gruppo «rischi» (agente B, 30/11/2026): pericolosità idrogeologica, vincolo idrogeologico, incendi, siti da bonificare.

Strati (registro.toml, gruppo «rischi»), tutti archivi `<id>.sqlite` del § 2 del contratto:

| id                        | fonte                                                    | licenza      | effetto (norma / prudente) |
|---------------------------|----------------------------------------------------------|--------------|----------------------------|
| frane_pai_p4, _p3         | ISPRA, mosaicatura nazionale frane PAI v5.0 (2024)       | CC BY 4.0    | esclude / esclude          |
| frane_pai_p2, _aa         | idem, classi P2 e aree di attenzione AA                  | CC BY 4.0    | condiziona / esclude       |
| frane_pai_p1              | idem, classe P1                                          | CC BY 4.0    | condiziona / condiziona    |
| alluvioni_p3              | ISPRA, mosaicatura pericolosità idraulica v5.0 (2020), HPH | CC BY-SA 4.0 | esclude / esclude        |
| alluvioni_p2              | idem, MPH (Tr 100–200 anni)                              | CC BY-SA 4.0 | condiziona / esclude       |
| alluvioni_p1              | idem, LPH (scarsa probabilità, eventi estremi)           | CC BY-SA 4.0 | condiziona / condiziona    |
| iffi_frane                | ISPRA e Regioni, Inventario dei fenomeni franosi IFFI    | CC BY-SA 4.0 | segnala / condiziona       |
| vincolo_idrogeologico     | Regioni (Piemonte, Puglia, Friuli-Venezia Giulia, Sardegna) | varie     | condiziona / condiziona    |
| incendi_regionali         | Regioni (Sardegna, Friuli-Venezia Giulia, Basilicata): boschi e pascoli bruciati | varie | esclude / esclude |
| incendi_effis             | Copernicus EMS – EFFIS, aree percorse (≥ ~30 ha)          | CC BY 4.0    | segnala / condiziona       |
| sin                       | perimetri dei Siti di interesse nazionale (MASE/ISPRA)   | da verificare| idonea (con `fasce`)       |
| siti_bonifica             | Puglia, SIT: siti potenzialmente inquinati               | non dichiarata | segnala; idoneità «da_verificare» (con `fasce`) |

Classi PAI (decisione V8 aperta): uno strato per classe, con le classi raccolte nel campo `classi` del registro; per
cambiare l'effetto di una classe basta cambiare `effetto` (lettura «norma») o `effetto_prudente` (lettura «prudente»,
decisione V1 aperta) del suo strato; per unire due classi si spostano in `classi` e si ricostruisce l'archivio. Le classi
P3 e P4 da frana e lo scenario P3 idraulico sono quelli che i PAI e i PGRA sottopongono ai divieti più severi (nuove
costruzioni ammesse solo in casi limitati e con studio di compatibilità): nella proposta «escludono» la parte coperta.
La mosaicatura ISPRA ha «valenza tecnico-scientifica»: per il valore legale si rimanda alle cartografie delle Autorità
di bacino (nota negli esiti).

Ogni esito ha anche `effetto_prudente` (dal registro) e, per SIN e siti contaminati, `fasce`: la quota del terreno entro
le distanze del registro (`fasce_m`) e delle regole delle aree idonee che usano lo strato (formato dell'agente C:
[{"m", "tipi", "quota", "distanza_m"}]).

Uso:
    python -m fv_vincoli scarica --gruppo rischi [--dest DIR]        (scarica(dest): scarica, costruisce, pulisce)
    python -m fv_vincoli.strati_rischi scarica [--solo alluvioni_p3 …] [--tieni] [--dest DIR]
    python -m fv_vincoli.strati_rischi costruisci [--solo …]         (dai file già nella cartella temporanea)

`valuta(terreno, ctx)` usa la valutazione generica `archivio.valuta_strato` e aggiunge le note (classi trovate, valore
legale, copertura regionale del vincolo idrogeologico e degli incendi, anni e scadenze dei vincoli degli incendi).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import logging
import re
import shutil
import sys
import tomllib
import unicodedata
from pathlib import Path

import shapely

from . import DATI, QUI, TEMPORANEI, registro
from .archivio import (NOTA_MANCA, bbox_allargato, cerca, esito_vuoto, in_metri, leggi_info, scrivi_archivio,
                       valuta_strato)

log = logging.getLogger(__name__)
MODULO = "strati_rischi"

IDROGEO = "https://idrogeo.isprambiente.it"
URL_FRANE_PAI = f"{IDROGEO}/opendata/wms/Mosaicatura_ISPRA_2024_pericolosita_frana_PAI.zip"
URL_ALLUVIONI = f"{IDROGEO}/opendata/wms/Mosaicatura_ISPRA_2020_aree_pericolosita_idraulica.zip"
URL_IFFI = f"{IDROGEO}/opendata/frane/frane_poly_ispra_opendata.zip"
EFFIS_WFS = "https://maps.effis.emergency.copernicus.eu/effis"
EFFIS_STRATO = "ms:modis.ba.poly"
ANNI_INCENDI = 15                         # L. 353/2000 art. 10 c. 1: vincolo di destinazione per 15 anni

NOTA_PAI = ("Mosaicatura ISPRA con valenza tecnico-scientifica: per il valore legale e le norme d'uso vigenti vale la "
            "cartografia dell'Autorità di bacino distrettuale (art. 65 D.Lgs. 152/2006).")

# classi della mosaicatura frane (campo per_fr_ita: «Molto elevata P4», «Elevata P3», …, «Aree di Attenzione AA»)
CLASSI_FRANE = {"P4": "Pericolosità da frana molto elevata (P4)", "P3": "Pericolosità da frana elevata (P3)",
                "P2": "Pericolosità da frana media (P2)", "P1": "Pericolosità da frana moderata (P1)",
                "AA": "Area di attenzione (AA)"}
# file e nomi della mosaicatura idraulica (uno shapefile per scenario: HPH_, MPH_, LPH_)
FILE_SCENARIO = {"P3": "HPH_", "P2": "MPH_", "P1": "LPH_"}
NOMI_SCENARIO = {"P3": "Pericolosità idraulica elevata (P3, Tr 20–50 anni)",
                 "P2": "Pericolosità idraulica media (P2, Tr 100–200 anni)",
                 "P1": "Pericolosità idraulica bassa (P1, eventi estremi)"}

# Vincolo idrogeologico (R.D.L. 3267/1923): censimento delle fonti regionali al 30/11/2026 (ricerche/B_rischi_suolo_sole.md).
# «tipo»: zip (shapefile), wfs (GeoJSON WFS 1.0.0), arcgis (strati ArcGIS REST, GeoJSON a pagine).
VINCOLO_REGIONI = {
    "Piemonte": {"tipo": "zip", "url": "https://www.datigeo-piem-download.it/direct/Geoportale/RegionePiemonte/"
                                         "Vincolo_idrogeologico/Vinc_idro_10k_2016.zip",
                 "licenza": "CC BY 4.0", "edizione": "2016 (1:10.000)",
                 "attribuzione": "Regione Piemonte – Vincolo idrogeologico 1:10.000, edizione 2016 (CC BY 4.0)"},
    "Puglia": {"tipo": "arcgis", "url": "https://webapps.sit.puglia.it/arcgis/rest/services/Operationals2/"
                                        "AreeVincoloIdrogeologico/MapServer",
               "strati": {2: "Bari", 3: "Brindisi", 6: "Foggia", 9: "Lecce", 10: "Taranto"},
               "licenza": "non dichiarata (SIT Puglia)", "edizione": "SIT Puglia",
               "attribuzione": "Regione Puglia – SIT, Aree sottoposte a vincolo idrogeologico (zone)"},
    "Friuli-Venezia Giulia": {"tipo": "wfs", "url": "https://serviziogc.regione.fvg.it/geoserver/ZONE_VINC/wfs",
                              "typename": "ZONE_VINC:VINCOLO_IDROGEOLOGICO",
                              "licenza": "citazione della fonte (metadati RNDT)", "edizione": "2010",
                              "attribuzione": "Regione Autonoma Friuli Venezia Giulia – Vincolo idrogeologico"},
    # geoserver del Geoportale della Sardegna (CFVA): 798 perimetri, campi comune, normativa (art. 17 e 47 R.D.L.
    # 3267/1923), determinaz, vigente_da; trovato il 30/11/2026 (gli indirizzi dei vecchi metadati davano 404)
    "Sardegna": {"tipo": "wfs", "url": "https://webgis2.regione.sardegna.it/geoserver/dbu/ows",
                 "typename": "dbu:vincolo_idrogeologico_sardegna_rdl_3267_1923",
                 "licenza": "IODL 2.0 (condizioni d'uso del Geoportale Sardegna, da confermare)", "edizione": "CFVA",
                 "attribuzione": "Regione Autonoma della Sardegna – Corpo forestale e di vigilanza ambientale, "
                                 "Vincolo idrogeologico R.D.L. 3267/1923"},
}
# regioni censite senza un servizio aperto scaricabile dal workspace (da riprovare dal server: vedi ricerche)
VINCOLO_SENZA = {
    "Emilia-Romagna": "nessun dataset regionale aperto nel catalogo della Regione (30/11/2026): perimetri presso Comuni "
                      "e Unioni (L.R. 3/1999 e DGR 1117/2000)",
    "Toscana": "dataset regionale «Vincolo Idrogeologico (RD 3267/1923)» nel geoportale Geoscopio: servizio non "
               "raggiungibile dal workspace, da collegare dal server",
    "Basilicata": "webGIS RSDI del vincolo idrogeologico (digitalizzazione 2023–2024): servizio non raggiungibile dal "
                  "workspace, da collegare dal server",
    "Lombardia": "«Carta delle aree soggette a vincolo idrogeologico» nel Geoportale (download a pacchetti con "
                 "richiesta): non automatizzato",
    "Veneto": "PTRC 1992 tavola 10 (WFS idt2-geoserver non raggiungibile dal workspace): da collegare dal server",
}

# Aree percorse dal fuoco (L. 353/2000 art. 10, testo in vigore dal 9/11/2021, verificato su Normattiva il 30/11/2026):
# vincoli solo su «zone boscate» e «pascoli» (15 anni destinazione, 10 anni edifici e strutture per attività produttive).
# Si tengono solo boschi e pascoli degli ultimi ANNI_INCENDI anni. Censimento delle fonti regionali al 30/11/2026.
SARDEGNA_WFS = "https://webgis2.regione.sardegna.it/geoserver/dbu/ows"
FVG_WFS = "https://serviziogc.regione.fvg.it/geoserver/ZONE_RISC/wfs"
BASILICATA_WFS = "https://rsdi.regione.basilicata.it/rbgeoserver2016/aree_percorse_dal_fuoco/ows"
INCENDI_REGIONI = {
    "Sardegna": {"licenza": "IODL 2.0 (condizioni d'uso del Geoportale Sardegna, da confermare)",
                 "attribuzione": "Regione Autonoma della Sardegna – CFVA, Tipologie dei soprassuoli percorsi dal fuoco",
                 "periodo": "2005–2025", "url": SARDEGNA_WFS},
    "Friuli-Venezia Giulia": {"licenza": "non indicata (metadati RNDT)",
                              "attribuzione": "Regione Autonoma Friuli Venezia Giulia – Corpo forestale regionale, "
                                              "superfici boscate e pascoli bruciati",
                              "periodo": "2010–2026", "url": FVG_WFS},
    "Basilicata": {"licenza": "IODL 2.0",
                   "attribuzione": "Regione Basilicata – RSDI, Aree percorse dal fuoco (IODL 2.0)",
                   "periodo": "2004–2025", "url": BASILICATA_WFS},
}
INCENDI_SENZA = {
    "Puglia": "nessun servizio aperto delle aree percorse dal fuoco nel SIT regionale (30/11/2026): i perimetri dei "
              "Carabinieri forestali sono forniti dalla Protezione civile regionale su richiesta",
    "Sicilia": "Sistema informativo forestale (SIF) del Corpo forestale: webGIS e WMS del catasto incendi, mappe "
               "accessibili previa convenzione; nessun download aperto",
    "Calabria": "nessun dataset regionale aperto trovato (30/11/2026): catasti comunali",
    "Toscana": "nessun dataset regionale aperto: dal febbraio 2025 i rilievi dei Carabinieri forestali si consultano "
               "nel SIAN (catasto incendi, accesso dei Comuni)",
    "Liguria": "WFS annuali del geoportale (es. M2563:L9976, incendi 2020) raggiungibili: adattatore da fare",
    "Piemonte": "solo WMS delle aree percorse di almeno 10 ha: non scaricabile",
}

# Siti contaminati regionali (anagrafi dei siti da bonificare, D.Lgs. 152/2006 art. 251)
BONIFICHE_REGIONI = {
    "Puglia": {"url": "https://webapps.sit.puglia.it/arcgis/rest/services/Operationals/SitiContaminati/MapServer/0",
               "licenza": "non dichiarata (SIT Puglia)",
               "attribuzione": "Regione Puglia – SIT, Siti potenzialmente inquinati"},
}
BONIFICHE_SENZA = {}

SIN_NOTA = ("perimetri dei SIN: servizio WFS di ISPRA/MASE da individuare sul server (`python -m fv_vincoli.strati_rischi "
            "scarica --solo sin` cerca i layer «SIN» nel geoserver di ISPRA) oppure file messo a mano in "
            "<temporanei>/sin/ (shapefile, GeoPackage o GeoJSON)")
SIN_GEOSERVER = "https://sdi.isprambiente.it/geoserver/wfs"


# ---------------------------------------------------------------------------------------------- utilità
def norm(t: str) -> str:
    t = unicodedata.normalize("NFKD", str(t or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z]", "", t)


def classe_frana(testo: str) -> str | None:
    """«Molto elevata P4» → «P4»; «Aree di Attenzione AA» → «AA»; None se non si riconosce."""
    m = re.search(r"\b(P[1-4]|AA)\b", str(testo or "").upper())
    return m.group(1) if m else None


def miei_strati(strati: list[dict] | None = None) -> list[dict]:
    return [s for s in (strati if strati is not None else registro()) if s["modulo"] == MODULO]


def _info(s: dict, **extra) -> dict:
    return {"id": s["id"], "nome": s["nome"], "fonte": s.get("fonte", ""), "url": s.get("url", ""),
            "licenza": s.get("licenza", ""), "attribuzione": s.get("attribuzione", ""),
            "copertura": s.get("copertura", ""), **{k: v for k, v in extra.items() if v is not None}}


def _strato(sid: str) -> dict:
    for s in miei_strati():
        if s["id"] == sid:
            return s
    raise KeyError(f"strato {sid} non nel registro")


def strati_per_classe(prefisso: str, strati: list[dict] | None = None) -> dict[str, list[str]]:
    """{id dello strato: [classi]} degli strati del registro con l'id che comincia per `prefisso` («frane_pai_»,
    «alluvioni_»), dal campo `classi` (decisione V8: le classi si spostano tra gli strati nel registro). ValueError se
    una classe è in due strati: la stessa area verrebbe contata due volte con effetti diversi."""
    out, viste = {}, {}
    for s in miei_strati(strati):
        if not s["id"].startswith(prefisso):
            continue
        cl = [str(c).upper() for c in (s.get("classi") or [])]
        for c in cl:
            if c in viste:
                raise ValueError(f"registro: classe {c} sia in {viste[c]} sia in {s['id']}")
            viste[c] = s["id"]
        out[s["id"]] = cl
    return out


def nome_classi(classi: list[str]) -> str:
    return ", ".join(classi)


# ---------------------------------------------------------------------------------------------- costruzione
def costruisci_frane_pai(gdb: Path, dest: Path, bbox=None, strati: list[dict] | None = None) -> dict:
    """Dal FileGDB della mosaicatura frane: un archivio per strato del registro (frane_pai_p4, _p3, _p2, _p1, _aa, con
    le classi del campo `classi`), semplificati a 1 m e spezzati su griglia. Una lettura filtrata per archivio (where sul
    campo della classe), così in memoria resta un blocco alla volta."""
    from .scaricatori import elementi_spezzati, leggi_vettoriale
    from pyogrio import list_layers, read_info
    layers = [l for l, t in list_layers(gdb) if t and "Polygon" in str(t)] or [list_layers(gdb)[0][0]]
    per_strato = strati_per_classe("frane_pai_", strati)
    mancano = set(CLASSI_FRANE) - {c for cl in per_strato.values() for c in cl}
    if mancano:
        log.warning("frane PAI: classi %s in nessuno strato del registro (non archiviate)", sorted(mancano))
    out, conta = {}, {}
    for sid, classi in per_strato.items():
        def righe(classi=tuple(classi)):
            for layer in layers:
                campo = next((f for f in read_info(gdb, layer=layer)["fields"] if f.lower().startswith("per_fr")), None)
                where = " OR ".join(f"{campo} LIKE '%{c}'" for c in classi) if campo else None
                for g, a in leggi_vettoriale(gdb, layer=layer, semplifica_m=1.0, bbox=bbox, where=where):
                    testo = a.get(campo, "") if campo else ""
                    c = classe_frana(testo)
                    if c not in classi:
                        continue
                    conta[c] = conta.get(c, 0) + 1
                    yield g, CLASSI_FRANE[c], c, {"classe": c, "testo": testo}
        s_ = next(s for s in miei_strati(strati) if s["id"] == sid)
        info = _info(s_, anno="2024", edizione="v5.0 – 2024", classi=nome_classi(classi))
        out[sid] = scrivi_archivio(Path(dest) / f"{sid}.sqlite", info, elementi_spezzati(righe(), semplifica_gradi=1e-5))
    log.info("frane PAI: elementi per classe %s", conta)
    return out


def costruisci_alluvioni(cartella: Path, dest: Path, bbox=None, solo: set | None = None,
                         strati: list[dict] | None = None) -> dict:
    """Dagli shapefile HPH/MPH/LPH della mosaicatura idraulica (EPSG:3035): un archivio per strato del registro
    (alluvioni_p3, _p2, _p1), con gli scenari del campo `classi`."""
    from .scaricatori import elementi_spezzati, leggi_vettoriale
    out = {}
    for sid, classi in strati_per_classe("alluvioni_", strati).items():
        if solo and sid not in solo:
            continue
        file = []
        for cl in classi:
            shp = next(iter(sorted(Path(cartella).rglob(f"{FILE_SCENARIO.get(cl, '?')}*.shp"))), None)
            if shp is None:
                log.warning("%s: manca %s*.shp in %s", sid, FILE_SCENARIO.get(cl, cl), cartella)
            else:
                file.append((cl, shp))
        if not file:
            continue
        s = next(x for x in miei_strati(strati) if x["id"] == sid)
        el = ((g, NOMI_SCENARIO[cl], cl, {"scenario": a.get("scenario", "")})
              for cl, shp in file for g, a in leggi_vettoriale(shp, semplifica_m=1.0, bbox=bbox))
        out[sid] = scrivi_archivio(Path(dest) / f"{sid}.sqlite",
                                   _info(s, anno="2020", edizione="v5.0 – 2020", classi=nome_classi(classi)),
                                   elementi_spezzati(el, semplifica_gradi=1e-5))
    return out


def costruisci_iffi(shp: Path, dest: Path, bbox=None) -> int:
    from .scaricatori import elementi_spezzati, leggi_vettoriale
    s = _strato("iffi_frane")
    el = ((g, f"Frana IFFI {a.get('id_frana', '')}".strip(), a.get("nome_tipo") or "frana",
           {"id_frana": a.get("id_frana"), "tipo": a.get("nome_tipo"), "comune": a.get("nome_com")})
          for g, a in leggi_vettoriale(shp, colonne=["id_frana", "nome_tipo", "nome_com"], bbox=bbox))
    return scrivi_archivio(Path(dest) / "iffi_frane.sqlite", _info(s, anno=str(dt.date.today().year)),
                           elementi_spezzati(el))


def righe_vincolo(regione: str, fonte: dict, tmp: Path, c=None) -> list[tuple]:
    """(geom, nome, tipo, attributi) del vincolo idrogeologico di una regione, dalla sua fonte."""
    from .scaricatori import estrai_zip, feature_in_geometrie, geojson_arcgis, geojson_wfs, leggi_vettoriale, scarica_file
    attr = {"regione": regione, "licenza": fonte["licenza"], "edizione": fonte.get("edizione", "")}
    nome = f"Vincolo idrogeologico R.D. 3267/1923 – {regione}"
    out = []
    if fonte["tipo"] == "zip":
        z = Path(tmp) / f"vincolo_{norm(regione)}.zip"
        scarica_file(fonte["url"], z, c)
        cart = estrai_zip(z, Path(tmp) / f"vincolo_{norm(regione)}")
        for shp in sorted(cart.rglob("*.shp")):
            out += [(g, nome, "vincolo", attr) for g, _a in leggi_vettoriale(shp, semplifica_m=0.5)]
    elif fonte["tipo"] == "wfs":
        d = geojson_wfs(fonte["url"], fonte["typename"], c)
        out += [(g, nome, "vincolo", {**attr, "comune": a.get("comune") or a.get("COMUNE"),
                                      "normativa": a.get("normativa")})
                for g, a in feature_in_geometrie(d.get("features") or [])]
    elif fonte["tipo"] == "arcgis":
        for n, prov in fonte["strati"].items():
            f = geojson_arcgis(f"{fonte['url']}/{n}", c)
            out += [(g, f"{nome} ({prov})", "vincolo", {**attr, "comune": a.get("NOME_COMUNE")})
                    for g, a in feature_in_geometrie(f)]
    return out


def costruisci_regionale(sid: str, dest: Path, fonti: dict, senza: dict, righe_per_regione: dict | None = None,
                         raccogli=None, **extra) -> int:
    """Archivio unico `<sid>.sqlite` da fonti regionali: `raccogli(regione, fonte)` → righe (geom, nome, tipo, attributi);
    una regione che non risponde non ferma le altre. In info: `regioni` (coperte, con elementi, licenza e attribuzione),
    `regioni_senza` (censite senza un servizio aperto, con il motivo) ed `errori` (quelle che non hanno risposto)."""
    from .scaricatori import elementi_spezzati
    s = _strato(sid)
    tutte, fatte, errori = [], {}, {}
    if righe_per_regione is None:
        righe_per_regione = {}
        for reg, fonte in fonti.items():
            try:
                righe_per_regione[reg] = list(raccogli(reg, fonte))
            except Exception as e:    # noqa: BLE001 - una regione che non risponde non ferma le altre
                log.warning("%s %s non scaricato: %s", sid, reg, e)
                errori[reg] = f"{e.__class__.__name__}: {e}"[:200]
    for reg, r in righe_per_regione.items():
        if r:
            fatte[reg] = {"elementi": len(r), "licenza": fonti.get(reg, {}).get("licenza", ""),
                          "attribuzione": fonti.get(reg, {}).get("attribuzione", "")}
            tutte += r
    if not tutte:
        raise RuntimeError(f"{sid}: nessuna regione scaricata ({errori})")
    return scrivi_archivio(Path(dest) / f"{sid}.sqlite",
                           _info(s, regioni=json.dumps(fatte, ensure_ascii=False),
                                 regioni_senza=json.dumps({**senza, **{r: f"servizio non raggiungibile ({e})"
                                                                       for r, e in errori.items()}}, ensure_ascii=False),
                                 errori=json.dumps(errori, ensure_ascii=False) if errori else None,
                                 anno=str(dt.date.today().year), **extra),
                           elementi_spezzati(tutte))


def costruisci_vincolo(dest: Path, tmp: Path, c=None, righe_per_regione: dict | None = None) -> int:
    """Un archivio unico con le regioni disponibili; in info le regioni e le licenze (mostrabile = false nel registro:
    la licenza della Puglia non è dichiarata)."""
    return costruisci_regionale("vincolo_idrogeologico", dest, VINCOLO_REGIONI, VINCOLO_SENZA, righe_per_regione,
                                lambda reg, fonte: righe_vincolo(reg, fonte, tmp, c))


# ---------------------------------------------------------------------------------------------- incendi regionali
def data_iso(v) -> str:
    """«23/04/2025», «2012-03-17Z», «2011-08-27T00:00:00», 20200318 → «AAAA-MM-GG» ("" se non si riconosce)."""
    s = str(v or "").strip()
    m = re.match(r"(\d{4})-?(\d{2})-?(\d{2})", s)
    if m:
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
    m = re.match(r"(\d{1,2})/(\d{1,2})/(\d{4})", s)
    if m:
        return f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}"
    return ""


def riga_incendio(g, regione: str, anno: int, soprassuolo: str, data: str = "", **attr) -> tuple:
    """Riga dell'archivio incendi_regionali: tipo = anno (per le note), soprassuolo nel nome e negli attributi."""
    quando = f"il {data}" if data else f"nel {anno}"
    nome = f"{soprassuolo.capitalize()} percorso dal fuoco {quando} ({regione})"
    return (g, nome, str(anno), {"regione": regione, "anno": anno, "data": data, "soprassuolo": soprassuolo,
                                 "destinazione_fino_al": anno + ANNI_INCENDI, "edificazione_fino_al": anno + 10,
                                 **{k: v for k, v in attr.items() if v not in (None, "")}})


def righe_incendi_sardegna(c=None, oggi: dt.date | None = None) -> list[tuple]:
    """Geoserver del Geoportale Sardegna, strati dbu:areeincendiatetipol<anno> (CFVA, tipologie dei soprassuoli: BOSCO,
    PASCOLO, ALTRO; campo «tipologia» dal 2024, «tipozona» prima). Si tengono boschi e pascoli."""
    from .scaricatori import feature_in_geometrie, geojson_wfs
    oggi = oggi or dt.date.today()
    out = []
    for anno in range(oggi.year - ANNI_INCENDI, oggi.year + 1):
        try:
            d = geojson_wfs(SARDEGNA_WFS, f"dbu:areeincendiatetipol{anno}", c)
        except Exception as e:      # noqa: BLE001 - anno non ancora pubblicato
            log.info("incendi Sardegna %d non letti: %s", anno, e)
            continue
        for g, p in feature_in_geometrie(d.get("features") or []):
            p = {str(k).lower(): v for k, v in p.items()}
            tipo = str(p.get("tipologia") or p.get("tipozona") or "").strip().lower()
            if tipo not in ("bosco", "pascolo"):
                continue
            out.append(riga_incendio(g, "Sardegna", anno, tipo, data_iso(p.get("data")),
                                     codice=p.get("cod_incend") or p.get("idincendio"), comune=p.get("comune")))
    return out


def righe_incendi_fvg(c=None, oggi: dt.date | None = None) -> list[tuple]:
    """WFS ZONE_RISC del Friuli-Venezia Giulia: superfici boscate e pascoli bruciati (campo ANNO_FNIB)."""
    from .scaricatori import feature_in_geometrie, geojson_wfs
    oggi = oggi or dt.date.today()
    da = oggi.year - ANNI_INCENDI
    out = []
    for strato, sopr in (("ZONE_RISC:SUPERFICIE_BOSCATA_BRUCIATA", "bosco"),
                         ("ZONE_RISC:SUPERFICIE_BRUCIATA_PASCOLO", "pascolo")):
        d = geojson_wfs(FVG_WFS, strato, c, extra={"CQL_FILTER": f"ANNO_FNIB>={da}"})
        for g, p in feature_in_geometrie(d.get("features") or []):
            try:
                anno = int(p.get("ANNO_FNIB"))
            except (TypeError, ValueError):
                continue
            if anno >= da:
                out.append(riga_incendio(g, "Friuli-Venezia Giulia", anno, sopr, codice=p.get("CODICE")))
    return out


def righe_incendi_basilicata(c=None, oggi: dt.date | None = None) -> list[tuple]:
    """RSDI della Basilicata, uno strato WFS per anno (aree_percorse_dal_fuoco:incendi_<anno>): solo aree boscate e
    pascoli (perimetrazione ex art. 10 L. 353/2000). Il server non risponde dal workspace (30/11/2026): da provare dal
    server; gli anni che mancano si saltano."""
    from .scaricatori import feature_in_geometrie, geojson_wfs
    oggi = oggi or dt.date.today()
    out, letti = [], 0
    for anno in range(oggi.year - ANNI_INCENDI, oggi.year + 1):
        try:
            d = geojson_wfs(BASILICATA_WFS, f"aree_percorse_dal_fuoco:incendi_{anno}", c)
            letti += 1
        except Exception as e:      # noqa: BLE001
            log.info("incendi Basilicata %d non letti: %s", anno, e)
            continue
        for g, p in feature_in_geometrie(d.get("features") or []):
            data = next((data_iso(v) for k, v in p.items() if "data" in str(k).lower() and data_iso(v)), "")
            out.append(riga_incendio(g, "Basilicata", anno, "bosco o pascolo", data))
    if not letti:
        raise RuntimeError("RSDI Basilicata non raggiungibile")
    return out


RACCOGLI_INCENDI = {"Sardegna": righe_incendi_sardegna, "Friuli-Venezia Giulia": righe_incendi_fvg,
                    "Basilicata": righe_incendi_basilicata}


def costruisci_incendi_regionali(dest: Path, c=None, righe_per_regione: dict | None = None,
                                 oggi: dt.date | None = None) -> int:
    oggi = oggi or dt.date.today()
    return costruisci_regionale("incendi_regionali", dest, INCENDI_REGIONI, INCENDI_SENZA, righe_per_regione,
                                lambda reg, _f: RACCOGLI_INCENDI[reg](c, oggi),
                                periodo_norma=f"{oggi.year - ANNI_INCENDI}–{oggi.year}")


# ---------------------------------------------------------------------------------------------- siti contaminati
def righe_bonifiche(regione: str, fonte: dict, c=None) -> list[tuple]:
    from .scaricatori import feature_in_geometrie, geojson_arcgis
    out = []
    for g, a in feature_in_geometrie(geojson_arcgis(fonte["url"], c)):
        tipo = str(a.get("TIPO") or "sito").strip().lower()
        nome = " ".join(str(a.get("NOME") or "").split())
        out.append((g, f"{tipo.capitalize()}{' – ' + nome if nome else ''} ({a.get('COMUNE') or regione})", tipo,
                    {"regione": regione, "comune": a.get("COMUNE"), "archivio_regionale": a.get("N_ARCH_REG"),
                     "nota": (a.get("NOTE") or "").strip() or None}))
    return out


def costruisci_bonifiche(dest: Path, c=None, righe_per_regione: dict | None = None) -> int:
    return costruisci_regionale("siti_bonifica", dest, BONIFICHE_REGIONI, BONIFICHE_SENZA, righe_per_regione,
                                lambda reg, fonte: righe_bonifiche(reg, fonte, c))


def scarica_effis(c=None, riquadri: list | None = None, oggi: dt.date | None = None) -> list[dict]:
    """Aree percorse dal fuoco EFFIS in Italia (COUNTRY = IT) degli ultimi ANNI_INCENDI anni, a riquadri di 2°."""
    from .scaricatori import ITALIA, geojson_wfs
    oggi = oggi or dt.date.today()
    da = oggi.year - ANNI_INCENDI
    if riquadri is None:
        riquadri = [(x, y, x + 2, y + 2) for x in range(int(ITALIA[0]), int(ITALIA[2]), 2)
                    for y in range(int(ITALIA[1]), int(ITALIA[3]) + 1, 2)]
    visti, out = set(), []
    for o, s, e, n in riquadri:
        # WFS 1.1.0 con EPSG:4326: riquadro in ordine lat, lon; il GeoJSON esce in lon, lat
        d = geojson_wfs(EFFIS_WFS, EFFIS_STRATO, c, versione="1.1.0",
                        extra={"bbox": f"{s},{o},{n},{e},EPSG:4326",
                               "outputFormat": "application/json; subtype=geojson"}, srs="EPSG:4326")
        for f in d.get("features") or []:
            p = f.get("properties") or {}
            k = p.get("id") or json.dumps(p, sort_keys=True)
            if k in visti or p.get("COUNTRY") != "IT":
                continue
            try:
                anno = int(str(p.get("FIREDATE", ""))[:4])
            except ValueError:
                continue
            if anno < da:
                continue
            visti.add(k)
            out.append(f)
    return out


def costruisci_effis(features: list[dict], dest: Path, oggi: dt.date | None = None) -> int:
    from .scaricatori import elementi_spezzati, feature_in_geometrie
    s = _strato("incendi_effis")
    oggi = oggi or dt.date.today()
    righe = []
    for g, p in feature_in_geometrie(features):
        data = str(p.get("FIREDATE", ""))[:10]
        ha = p.get("AREA_HA")
        righe.append((g, f"Area percorsa dal fuoco del {data}" + (f" ({ha} ha)" if ha else ""), data[:4],
                      {"data": data, "area_ha": ha, "comune": p.get("COMMUNE"), "agricola_pct": p.get("AGRIAREAS"),
                       "fino_al": str(int(data[:4]) + ANNI_INCENDI) if data[:4].isdigit() else None}))
    anni = sorted({r[2] for r in righe if r[2].isdigit()})
    # il WFS di EFFIS serve le aree percorse solo dal 2016: il periodo dichiarato è quello dei dati, non i 15 anni
    return scrivi_archivio(Path(dest) / "incendi_effis.sqlite",
                           _info(s, anno=str(oggi.year), periodo=f"{anni[0]}–{anni[-1]}" if anni else "",
                                 periodo_norma=f"{oggi.year - ANNI_INCENDI}–{oggi.year}"),
                           elementi_spezzati(righe))


def cerca_sin_geoserver(c=None) -> list[tuple[str, str]]:
    """Layer del geoserver di ISPRA che sembrano i perimetri dei SIN: [(url WFS, typename)]."""
    import xml.etree.ElementTree as ET
    c = c or __import__("fv_vincoli.scaricatori", fromlist=["client"]).client(120)
    r = c.get(SIN_GEOSERVER, params={"service": "WFS", "version": "1.1.0", "request": "GetCapabilities"})
    r.raise_for_status()
    out = []
    for ft in ET.fromstring(r.content).iter():
        if ft.tag.endswith("FeatureType"):
            nome = next((x.text for x in ft if x.tag.endswith("Name")), "") or ""
            tit = next((x.text for x in ft if x.tag.endswith("Title")), "") or ""
            if re.search(r"(^|[:_ ])sin([_ ]|$)|interesse nazionale", f"{nome} {tit}".lower()):
                out.append((SIN_GEOSERVER, nome))
    return out


def costruisci_sin(dest: Path, tmp: Path, c=None, features: list[dict] | None = None) -> int:
    """Perimetri dei SIN da: `features` (prove), file in <tmp>/sin/, o layer «SIN» del geoserver di ISPRA."""
    from .scaricatori import feature_in_geometrie, geojson_wfs, leggi_vettoriale
    s = _strato("sin")
    righe, origine = [], ""
    if features is not None:
        righe = [(g, str(p.get("nome") or p.get("NOME") or "SIN"), "SIN", p) for g, p in feature_in_geometrie(features)]
        origine = "prove"
    else:
        cart = Path(tmp) / "sin"
        file = sorted([*cart.glob("*.shp"), *cart.glob("*.gpkg"), *cart.glob("*.geojson")]) if cart.exists() else []
        for f in file:
            for g, a in leggi_vettoriale(f):
                nome = next((v for k, v in a.items() if str(k).lower() in ("nome", "denominaz", "nome_sin", "sito")), "")
                righe.append((g, f"SIN {nome}".strip(), "SIN", a))
            origine = f"file {f.name}"
        if not righe:
            for url, tn in cerca_sin_geoserver(c):
                d = geojson_wfs(url, tn, c)
                righe += [(g, f"SIN {p.get('nome') or p.get('NOME') or ''}".strip(), "SIN", p)
                          for g, p in feature_in_geometrie(d.get("features") or [])]
                origine = f"WFS {tn}"
    if not righe:
        raise RuntimeError("SIN: " + SIN_NOTA)
    return scrivi_archivio(Path(dest) / "sin.sqlite", _info(s, origine=origine, anno=str(dt.date.today().year)), righe)


# ---------------------------------------------------------------------------------------------- scarica / costruisci
GRUPPI_SCARICO = ("frane", "alluvioni", "iffi", "vincolo", "incendi", "incendi_regionali", "sin", "bonifiche")


def strati_di(k: str) -> set[str]:
    """Id degli strati costruiti da una fonte (per --solo con gli id)."""
    fissi = {"iffi": {"iffi_frane"}, "vincolo": {"vincolo_idrogeologico"}, "incendi": {"incendi_effis"},
             "incendi_regionali": {"incendi_regionali"}, "sin": {"sin"}, "bonifiche": {"siti_bonifica"}}
    if k == "frane":
        return set(strati_per_classe("frane_pai_"))
    if k == "alluvioni":
        return set(strati_per_classe("alluvioni_"))
    return fissi.get(k, set())


def _scelti(solo) -> list[str]:
    if not solo:
        return list(GRUPPI_SCARICO)
    solo = set(solo)
    return [k for k in GRUPPI_SCARICO if k in solo or strati_di(k) & solo]


def scarica(dest: Path = DATI, solo: list[str] | None = None, tieni: bool = False, tmp: Path | None = None) -> dict:
    """Scarica le fonti nella cartella temporanea, costruisce gli archivi in `dest` e cancella i temporanei (salvo `tieni`).
    Spazio temporaneo: ~0,8 GB (frane) + 0,75 GB (alluvioni) + 0,6 GB (IFFI), più i file estratti (~3 GB al massimo);
    si estrae e si cancella una fonte alla volta."""
    from .scaricatori import client, estrai_zip, scarica_file
    dest, tmp = Path(dest), Path(tmp or TEMPORANEI) / "rischi"
    tmp.mkdir(parents=True, exist_ok=True)
    c = client(1800)
    esito: dict = {}
    for k in _scelti(solo):
        try:
            if k == "frane":
                z = tmp / "frane_pai.zip"
                scarica_file(URL_FRANE_PAI, z, c)
                cart = estrai_zip(z, tmp / "frane_pai")
                gdb = next(cart.rglob("*.gdb"))
                esito[k] = costruisci_frane_pai(gdb, dest)
            elif k == "alluvioni":
                z = tmp / "alluvioni.zip"
                scarica_file(URL_ALLUVIONI, z, c)
                scelti = set(solo or ()) & strati_di("alluvioni")
                esito[k] = costruisci_alluvioni(estrai_zip(z, tmp / "alluvioni"), dest, solo=scelti or None)
            elif k == "iffi":
                z = tmp / "iffi.zip"
                scarica_file(URL_IFFI, z, c)
                esito[k] = costruisci_iffi(next(estrai_zip(z, tmp / "iffi").rglob("*.shp")), dest)
            elif k == "vincolo":
                esito[k] = costruisci_vincolo(dest, tmp, c)
            elif k == "incendi":
                esito[k] = costruisci_effis(scarica_effis(c), dest)
            elif k == "incendi_regionali":
                esito[k] = costruisci_incendi_regionali(dest, c)
            elif k == "sin":
                esito[k] = costruisci_sin(dest, tmp, c)
            elif k == "bonifiche":
                esito[k] = costruisci_bonifiche(dest, c)
        except Exception as e:      # noqa: BLE001 - una fonte che non risponde non ferma le altre
            log.exception("rischi: %s non costruito", k)
            esito[k] = f"errore: {e.__class__.__name__}: {e}"[:300]
        finally:
            if not tieni:
                for p in tmp.glob("*"):
                    if p.name != "sin":                    # i file messi a mano restano
                        shutil.rmtree(p) if p.is_dir() else p.unlink(missing_ok=True)
    return esito


def costruisci(dest: Path = DATI, solo: list[str] | None = None, tmp: Path | None = None) -> dict:
    """Ricostruisce gli archivi dai file già estratti nella cartella temporanea (dopo `scarica --tieni`)."""
    dest, tmp = Path(dest), Path(tmp or TEMPORANEI) / "rischi"
    esito: dict = {}
    for k in _scelti(solo):
        try:
            if k == "frane" and (tmp / "frane_pai").exists():
                esito[k] = costruisci_frane_pai(next((tmp / "frane_pai").rglob("*.gdb")), dest)
            elif k == "alluvioni" and (tmp / "alluvioni").exists():
                esito[k] = costruisci_alluvioni(tmp / "alluvioni", dest)
            elif k == "iffi" and (tmp / "iffi").exists():
                esito[k] = costruisci_iffi(next((tmp / "iffi").rglob("*.shp")), dest)
            elif k == "sin" and (tmp / "sin").exists():
                esito[k] = costruisci_sin(dest, tmp)
            else:
                esito[k] = "nessun file nella cartella temporanea: usare scarica"
        except Exception as e:      # noqa: BLE001
            log.exception("rischi: %s non costruito", k)
            esito[k] = f"errore: {e.__class__.__name__}: {e}"[:300]
    return esito


# ---------------------------------------------------------------------------------------------- valutazione
REGIONI_ITALIA = ("Abruzzo", "Basilicata", "Calabria", "Campania", "Emilia-Romagna", "Friuli-Venezia Giulia", "Lazio",
                  "Liguria", "Lombardia", "Marche", "Molise", "Piemonte", "Puglia", "Sardegna", "Sicilia", "Toscana",
                  "Trentino-Alto Adige", "Umbria", "Valle d'Aosta", "Veneto")


def _regione_ctx(ctx: dict) -> str | None:
    r = norm(ctx.get("regione") or "")
    if not r:
        return None
    for reg in REGIONI_ITALIA:
        if norm(reg) == r or norm(reg).startswith(r) or r.startswith(norm(reg)):
            return reg
    return ctx.get("regione")


def copertura_regionale(e: dict, s: dict, ctx: dict, dati: Path, senza: dict, verifica: str) -> dict:
    """Strati con fonti solo regionali (vincolo idrogeologico, incendi regionali, siti contaminati): fuori dalle regioni
    coperte l'esito è «non_disponibile» con il motivo, mai «nessuna» (che vorrebbe dire «non vincolato»); idem se la
    regione non è nel contesto e non c'è nessun perimetro nei dintorni."""
    if e["esito"] == "non_disponibile":
        return e
    info = leggi_info(Path(dati) / f"{s['id']}.sqlite")
    try:
        coperte = list(json.loads(info.get("regioni") or "{}"))
        senza = {**senza, **json.loads(info.get("regioni_senza") or "{}")}
    except ValueError:
        coperte = []
    reg = _regione_ctx(ctx)
    if reg and reg not in coperte:
        motivo = senza.get(reg, "la Regione non pubblica un servizio aperto con i perimetri")
        return esito_vuoto(s, "non_disponibile", f"{reg}: {motivo}. {verifica}", info)
    if not reg and e["esito"] == "nessuna":
        return {**e, "esito": "non_disponibile",
                "nota": (f"regione del terreno non indicata e nessun perimetro nei dintorni: lo strato copre solo "
                         f"{', '.join(coperte) or 'alcune regioni'}. {verifica}")}
    return e


def letture(e: dict, s: dict) -> dict:
    """Aggiunge all'esito l'effetto nella lettura «prudente» (decisione V1 del 30/11: l'utente sceglie, predefinita
    «prudente»; `effetto` è la lettura «norma»), `letture` nel formato dell'agente A ({"norma": {"effetto",
    "esclusa_m2", "quota_esclusa"}, "prudente": {…}}; se il modulo le ha già calcolate, es. la pendenza con due soglie,
    restano), le classi raccolte nello strato, `idoneita` per le aree idonee e il collegamento al testo della norma."""
    e["effetto_prudente"] = s.get("effetto_prudente") or s.get("effetto")
    if not isinstance(e.get("letture"), dict):
        tocca = e.get("esito") in ("interferenza", "fascia")
        e["letture"] = {k: {"effetto": eff,
                            "esclusa_m2": round(float(e.get("area_m2") or 0), 1) if eff == "esclude" and tocca else 0.0,
                            "quota_esclusa": round(float(e.get("quota") or 0), 4) if eff == "esclude" and tocca else 0.0}
                        for k, eff in (("norma", s.get("effetto")), ("prudente", e["effetto_prudente"]))}
    if s.get("classi"):
        e["classi"] = list(s["classi"])
    if s.get("idoneita"):
        e["idoneita"] = s["idoneita"]
    if s.get("norma_url"):
        e["norma_url"] = s["norma_url"]
    return e


def distanze_regole(sid: str, percorso: Path | None = None) -> set[float]:
    """Distanze (m) che le regole delle aree idonee (regole_idonee.toml dell'agente C, se c'è) chiedono per lo strato,
    direttamente (`strato`) o tramite un ruolo (`[ruoli]`)."""
    p = Path(percorso or QUI / "regole_idonee.toml")
    try:
        d = tomllib.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    except (OSError, tomllib.TOMLDecodeError):
        return set()
    ruoli = {r for r, ids in (d.get("ruoli") or {}).items()
             if any(sid == x or (str(x).endswith("*") and sid.startswith(str(x)[:-1])) for x in ids or [])}
    out = set()
    for r in d.get("regola") or []:
        c = r.get("condizione") or {}
        if c.get("strato") == sid or c.get("ruolo") in ruoli:
            for k in ("entro_m", "oltre_m"):
                if c.get(k):
                    out.add(float(c[k]))
    return out


def distanze_fasce(s: dict, regole: Path | None = None) -> list[float]:
    """0 (dentro), le distanze `fasce_m` del registro e quelle delle regole delle aree idonee."""
    return sorted({0.0} | {float(x) for x in s.get("fasce_m") or []} | distanze_regole(s["id"], regole))


def fasce(terreno, geometrie, distanze) -> list[dict]:
    """Quota del terreno entro ogni distanza dagli elementi (shapely EPSG:4326) e distanza minima, nel formato
    dell'agente C: [{"m", "tipi": None, "quota", "distanza_m"}]. Aree in EPSG:3035."""
    t_m = in_metri(terreno)
    sup = t_m.area or 1.0
    geo = [in_metri(g) for g in geometrie if g is not None and not g.is_empty]
    if not geo:
        return [{"m": m, "tipi": None, "quota": 0.0, "distanza_m": None} for m in distanze]
    u = shapely.union_all(geo)
    dist = round(float(t_m.distance(u)), 1)
    out = []
    for m in distanze:
        zona = u.buffer(m, quad_segs=16) if m > 0 else u
        q = float(t_m.intersection(zona).area) / sup if zona.intersects(t_m) else 0.0
        out.append({"m": m, "tipi": None, "quota": round(min(1.0, q), 4), "distanza_m": dist})
    return out


def fasce_archivio(s: dict, terreno, dati: Path, filtro=None) -> list[dict]:
    """`fasce` di uno strato vettoriale dal suo archivio (elementi entro la distanza più grande; `filtro(nome, tipo,
    attributi)` come in `archivio.valuta_strato`)."""
    dist = distanze_fasce(s)
    el = cerca(Path(dati) / f"{s['id']}.sqlite", bbox_allargato(terreno, max(dist) + 10))
    return fasce(terreno, [g for g, n, t, a in el if filtro is None or filtro(n, t, a)], dist)


def _nota_incendi_regionali(e: dict, oggi: dt.date | None = None) -> dict:
    """Anni degli incendi trovati e scadenze dei vincoli (L. 353/2000 art. 10 c. 1); aree con i vincoli già scaduti
    (archivio non ricostruito) → «nessuna» con la nota."""
    oggi = oggi or dt.date.today()
    if e["esito"] not in ("interferenza", "fascia", "vicino"):
        return e
    anni = sorted({int(x["tipo"]) for x in e.get("elementi", []) if str(x.get("tipo", "")).isdigit()})
    if anni and anni[-1] + ANNI_INCENDI < oggi.year:
        return {**e, "esito": "nessuna", "area_m2": 0.0, "quota": 0.0, "elementi": [],
                "nota": f"Incendi del {', '.join(map(str, anni))}: vincoli di 15 anni già scaduti."}
    ultimo = anni[-1] if anni else None
    testo = f"Boschi o pascoli percorsi dal fuoco nel {', '.join(map(str, anni))} (rilievi regionali). " if anni else ""
    if ultimo:
        testo += (f"L. 353/2000 art. 10 c. 1: destinazione invariata fino al {ultimo + ANNI_INCENDI}; divieto di edifici, "
                  "strutture e infrastrutture per attività produttive " +
                  (f"fino al {ultimo + 10}" if ultimo + 10 >= oggi.year else f"scaduto nel {ultimo + 10}") +
                  " (salvo previsioni urbanistiche anteriori all'incendio). ")
    return {**e, "nota": testo + "Fonte ufficiale: il catasto comunale delle aree percorse dal fuoco (art. 10 c. 2)."}


def valuta(terreno, ctx: dict) -> list[dict]:
    """Esiti degli strati del gruppo «rischi» (§ 4), dagli archivi in ctx["dati"], con `effetto_prudente` e, per SIN e
    siti contaminati, `fasce`."""
    dati = Path(ctx.get("dati") or DATI)
    ctx = {**ctx, "dati": dati}
    out = []
    for s in miei_strati():
        try:
            e = valuta_strato(s, terreno, ctx)
        except Exception as ex:      # noqa: BLE001 - un archivio guasto non ferma gli altri
            log.exception("rischi: %s non valutato", s["id"])
            e = esito_vuoto(s, "non_disponibile", f"valutazione non riuscita ({ex.__class__.__name__})")
        sid = s["id"]
        if sid.startswith(("frane_pai", "alluvioni")) and e["esito"] in ("interferenza", "fascia", "vicino"):
            classi = sorted({x.get("tipo") for x in e.get("elementi", []) if x.get("tipo")})
            e["nota"] = (f"Classi trovate: {', '.join(classi)}. " if classi else "") + NOTA_PAI
        elif sid == "vincolo_idrogeologico":
            e = copertura_regionale(e, s, ctx, dati, VINCOLO_SENZA, "Verificare presso il Comune o la Regione.")
            if e["esito"] not in ("nessuna", "non_disponibile"):
                e["nota"] = ("Il vincolo non vieta l'impianto: serve l'autorizzazione per i movimenti di terreno "
                             "(R.D.L. 3267/1923 art. 7 e leggi regionali). " + (e.get("nota") or "")).strip()
        elif sid == "incendi_regionali":
            e = copertura_regionale(e, s, ctx, dati, INCENDI_SENZA,
                                    "Verificare il catasto comunale delle aree percorse dal fuoco; ripiego: EFFIS.")
            e = _nota_incendi_regionali(e)
            if e["esito"] == "nessuna" and not e.get("nota"):
                per = leggi_info(dati / f"{sid}.sqlite").get("periodo_norma", "")
                e["nota"] = (f"Nessun bosco o pascolo percorso dal fuoco nei rilievi regionali{' (' + per + ')' if per else ''}"
                             ": resta da verificare il catasto comunale (L. 353/2000 art. 10 c. 2).")
        elif sid == "incendi_effis" and e["esito"] in ("interferenza", "vicino"):
            anni = sorted({x.get("tipo") for x in e.get("elementi", []) if x.get("tipo")})
            e["nota"] = (f"Incendi del {', '.join(anni)} (EFFIS, solo aree di almeno ~30 ha, senza distinguere il "
                         "soprassuolo). L. 353/2000 art. 10 c. 1: solo se erano boschi o pascoli, per 15 anni la "
                         "destinazione non può cambiare e per 10 anni vi sono vietati edifici e strutture per attività "
                         "produttive; i seminativi non sono vincolati. Fonte ufficiale: il catasto comunale.")
        elif sid == "incendi_effis" and e["esito"] == "nessuna":
            per = leggi_info(dati / "incendi_effis.sqlite").get("periodo", "")
            e["nota"] = (f"Nessuna area percorsa nell'archivio EFFIS{' (' + per + ')' if per else ''}, che ha solo gli "
                         "incendi di almeno ~30 ha: il catasto comunale delle aree percorse dal fuoco (L. 353/2000, "
                         "15 anni) resta da verificare.")
        elif sid in ("sin", "siti_bonifica"):
            if sid == "siti_bonifica":
                e = copertura_regionale(e, s, ctx, dati, BONIFICHE_SENZA,
                                        "Verificare l'anagrafe dei siti da bonificare della Regione o dell'ARPA.")
            if e["esito"] != "non_disponibile":
                try:
                    e["fasce"] = fasce_archivio(s, terreno, dati)
                except Exception as ex:   # noqa: BLE001
                    log.exception("rischi: fasce di %s non calcolate", sid)
                    e["nota"] = (e.get("nota") or "") + f" Fasce non calcolate ({ex.__class__.__name__})."
            if e["esito"] == "interferenza" and sid == "sin":
                e["nota"] = ("Area di un Sito di interesse nazionale da bonificare: area idonea (D.Lgs. 190/2024 art. "
                             "11-bis c. 1 lett. b), compatibilmente con le attività di bonifica; in zona agricola non "
                             "basta per il FV con moduli a terra (c. 2).")
            elif e["esito"] in ("interferenza", "fascia", "vicino") and sid == "siti_bonifica":
                e["nota"] = ("Sito potenzialmente inquinato dell'anagrafe regionale: per le aree idonee «da verificare». "
                             "Un sito potenzialmente inquinato non è necessariamente un'area da bonificare: verificare "
                             "con l'anagrafe regionale (D.Lgs. 190/2024 art. 11-bis c. 1 lett. b vale per i siti oggetto "
                             "di bonifica).")
        if e["esito"] == "non_disponibile" and not e.get("nota"):
            e["nota"] = NOTA_MANCA
        out.append(letture(e, s))
    return out


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="fv_vincoli.strati_rischi", description="Strati del gruppo «rischi» (agente B)")
    p.add_argument("comando", choices=("scarica", "costruisci"))
    p.add_argument("--dest", type=Path, default=DATI)
    p.add_argument("--solo", nargs="*", default=None, help=f"fonti ({', '.join(GRUPPI_SCARICO)}) o id degli strati")
    p.add_argument("--tieni", action="store_true", help="non cancellare i file scaricati (per rifare costruisci)")
    a = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    r = scarica(a.dest, a.solo, a.tieni) if a.comando == "scarica" else costruisci(a.dest, a.solo)
    print(json.dumps(r, ensure_ascii=False, indent=1, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
