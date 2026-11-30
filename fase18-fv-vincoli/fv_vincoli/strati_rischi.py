"""Gruppo «rischi» (agente B, 30/11/2026): pericolosità idrogeologica, vincolo idrogeologico, incendi, siti da bonificare.

Strati (registro.toml, gruppo «rischi»), tutti archivi `<id>.sqlite` del § 2 del contratto:

| id                        | fonte                                                    | licenza      | effetto     |
|---------------------------|----------------------------------------------------------|--------------|-------------|
| frane_pai_p3p4            | ISPRA, mosaicatura nazionale frane PAI v5.0 (2024)       | CC BY 4.0    | esclude     |
| frane_pai_p1p2            | idem, classi P2, P1 e aree di attenzione AA              | CC BY 4.0    | condiziona  |
| alluvioni_p3              | ISPRA, mosaicatura pericolosità idraulica v5.0 (2020), HPH | CC BY-SA 4.0 | esclude   |
| alluvioni_p2              | idem, MPH (Tr 100–200 anni)                              | CC BY-SA 4.0 | condiziona  |
| alluvioni_p1              | idem, LPH (scarsa probabilità, eventi estremi)           | CC BY-SA 4.0 | condiziona  |
| iffi_frane                | ISPRA e Regioni, Inventario dei fenomeni franosi IFFI    | CC BY-SA 4.0 | segnala     |
| vincolo_idrogeologico     | Regioni (Piemonte, Puglia, Friuli-Venezia Giulia)        | varie        | condiziona  |
| incendi_effis             | Copernicus EMS – EFFIS, aree percorse (≥ ~30 ha)          | CC BY 4.0    | segnala     |
| sin                       | perimetri dei Siti di interesse nazionale (MASE/ISPRA)   | da verificare| idonea      |

Le classi P3 e P4 da frana e lo scenario P3 idraulico sono quelli che i PAI e i PGRA sottopongono ai divieti più severi
(nuove costruzioni ammesse solo in casi limitati e con studio di compatibilità): qui «esclude» la parte coperta, scelta
prudente da confermare con le norme dell'Autorità di bacino distrettuale del terreno. P1, P2, AA e gli scenari P2/P1
idraulici «condizionano» (studio di compatibilità idraulica/geologica). La mosaicatura ISPRA ha «valenza
tecnico-scientifica»: per il valore legale si rimanda alle cartografie delle Autorità di bacino (nota negli esiti).

Uso:
    python -m fv_vincoli scarica --gruppo rischi [--dest DIR]        (scarica(dest): scarica, costruisce, pulisce)
    python -m fv_vincoli.strati_rischi scarica [--solo alluvioni_p3 …] [--tieni] [--dest DIR]
    python -m fv_vincoli.strati_rischi costruisci [--solo …]         (dai file già nella cartella temporanea)

`valuta(terreno, ctx)` usa la valutazione generica `archivio.valuta_strato` e aggiunge le note (classi trovate, valore
legale, copertura regionale del vincolo idrogeologico, anni degli incendi).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import logging
import re
import shutil
import sys
import unicodedata
from pathlib import Path

from . import DATI, TEMPORANEI, registro
from .archivio import NOTA_MANCA, esito_vuoto, leggi_info, scrivi_archivio, valuta_strato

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
STRATO_FRANE = {"P4": "frane_pai_p3p4", "P3": "frane_pai_p3p4", "P2": "frane_pai_p1p2", "P1": "frane_pai_p1p2",
                "AA": "frane_pai_p1p2"}
# file della mosaicatura idraulica (uno per scenario)
SCENARI = {"alluvioni_p3": ("HPH_", "P3", "Pericolosità idraulica elevata (P3, Tr 20–50 anni)"),
           "alluvioni_p2": ("MPH_", "P2", "Pericolosità idraulica media (P2, Tr 100–200 anni)"),
           "alluvioni_p1": ("LPH_", "P1", "Pericolosità idraulica bassa (P1, eventi estremi)")}

# Vincolo idrogeologico (R.D. 3267/1923): censimento delle fonti regionali al 30/11/2026 (ricerche/B_rischi_suolo_sole.md).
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
    "Sardegna": "art. 17 e 53 R.D.L. 3267/1923 nel geoportale regionale: indirizzi dei metadati non più validi",
}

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


# ---------------------------------------------------------------------------------------------- costruzione
def costruisci_frane_pai(gdb: Path, dest: Path, bbox=None) -> dict:
    """Dal FileGDB della mosaicatura frane: frane_pai_p3p4 e frane_pai_p1p2 (semplificati a 1 m, spezzati su griglia).
    Una lettura filtrata per archivio (where sul campo della classe), così in memoria resta un blocco alla volta."""
    from .scaricatori import elementi_spezzati, leggi_vettoriale
    from pyogrio import list_layers, read_info
    strati = [l for l, t in list_layers(gdb) if t and "Polygon" in str(t)] or [list_layers(gdb)[0][0]]
    out, conta = {}, {}
    for sid, classi in (("frane_pai_p3p4", ("P4", "P3")), ("frane_pai_p1p2", ("P2", "P1", "AA"))):
        def righe():
            for layer in strati:
                campo = next((f for f in read_info(gdb, layer=layer)["fields"] if f.lower().startswith("per_fr")), None)
                where = " OR ".join(f"{campo} LIKE '%{c}'" for c in classi) if campo else None
                for g, a in leggi_vettoriale(gdb, layer=layer, semplifica_m=1.0, bbox=bbox, where=where):
                    testo = a.get(campo, "") if campo else ""
                    c = classe_frana(testo)
                    if c not in classi:
                        continue
                    conta[c] = conta.get(c, 0) + 1
                    yield g, CLASSI_FRANE[c], c, {"classe": c, "testo": testo}
        s_ = _strato(sid)
        out[sid] = scrivi_archivio(Path(dest) / f"{sid}.sqlite", _info(s_, anno="2024", edizione="v5.0 – 2024"),
                                   elementi_spezzati(righe(), semplifica_gradi=1e-5))
    log.info("frane PAI: elementi per classe %s", conta)
    return out


def costruisci_alluvioni(cartella: Path, dest: Path, bbox=None, solo: set | None = None) -> dict:
    """Dagli shapefile HPH/MPH/LPH della mosaicatura idraulica (EPSG:3035): alluvioni_p3, _p2, _p1."""
    from .scaricatori import elementi_spezzati, leggi_vettoriale
    out = {}
    for sid, (prefisso, cl, nome) in SCENARI.items():
        if solo and sid not in solo:
            continue
        shp = next(iter(sorted(Path(cartella).rglob(f"{prefisso}*.shp"))), None)
        if shp is None:
            log.warning("%s: manca %s*.shp in %s", sid, prefisso, cartella)
            continue
        s = _strato(sid)
        el = ((g, nome, cl, {"scenario": a.get("scenario", "")})
              for g, a in leggi_vettoriale(shp, semplifica_m=1.0, bbox=bbox))
        out[sid] = scrivi_archivio(Path(dest) / f"{sid}.sqlite", _info(s, anno="2020", edizione="v5.0 – 2020"),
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
        out += [(g, nome, "vincolo", attr) for g, _a in feature_in_geometrie(d.get("features") or [])]
    elif fonte["tipo"] == "arcgis":
        for n, prov in fonte["strati"].items():
            f = geojson_arcgis(f"{fonte['url']}/{n}", c)
            out += [(g, f"{nome} ({prov})", "vincolo", {**attr, "comune": a.get("NOME_COMUNE")})
                    for g, a in feature_in_geometrie(f)]
    return out


def costruisci_vincolo(dest: Path, tmp: Path, c=None, righe_per_regione: dict | None = None) -> int:
    """Un archivio unico con le regioni disponibili; in info le regioni e le licenze (mostrabile = false nel registro:
    la licenza della Puglia non è dichiarata)."""
    from .scaricatori import elementi_spezzati
    s = _strato("vincolo_idrogeologico")
    tutte, fatte, errori = [], {}, {}
    if righe_per_regione is None:
        righe_per_regione = {}
        for reg, fonte in VINCOLO_REGIONI.items():
            try:
                righe_per_regione[reg] = righe_vincolo(reg, fonte, tmp, c)
            except Exception as e:    # noqa: BLE001 - una regione che non risponde non ferma le altre
                log.warning("vincolo idrogeologico %s non scaricato: %s", reg, e)
                errori[reg] = f"{e.__class__.__name__}: {e}"[:200]
    for reg, r in righe_per_regione.items():
        if r:
            fatte[reg] = {"elementi": len(r), "licenza": VINCOLO_REGIONI.get(reg, {}).get("licenza", ""),
                          "attribuzione": VINCOLO_REGIONI.get(reg, {}).get("attribuzione", "")}
            tutte += r
    if not tutte:
        raise RuntimeError(f"vincolo idrogeologico: nessuna regione scaricata ({errori})")
    return scrivi_archivio(Path(dest) / "vincolo_idrogeologico.sqlite",
                           _info(s, regioni=json.dumps(fatte, ensure_ascii=False),
                                 regioni_senza=json.dumps(VINCOLO_SENZA, ensure_ascii=False),
                                 errori=json.dumps(errori, ensure_ascii=False) if errori else None,
                                 anno=str(dt.date.today().year)),
                           elementi_spezzati(tutte))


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
GRUPPI_SCARICO = ("frane", "alluvioni", "iffi", "vincolo", "incendi", "sin")
STRATI_DI = {"frane": {"frane_pai_p3p4", "frane_pai_p1p2"}, "alluvioni": set(SCENARI), "iffi": {"iffi_frane"},
             "vincolo": {"vincolo_idrogeologico"}, "incendi": {"incendi_effis"}, "sin": {"sin"}}


def _scelti(solo) -> list[str]:
    if not solo:
        return list(GRUPPI_SCARICO)
    solo = set(solo)
    return [k for k in GRUPPI_SCARICO if k in solo or STRATI_DI[k] & solo]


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
                esito[k] = costruisci_alluvioni(estrai_zip(z, tmp / "alluvioni"), dest,
                                                solo=set(solo) & set(SCENARI) if solo and set(solo) & set(SCENARI) else None)
            elif k == "iffi":
                z = tmp / "iffi.zip"
                scarica_file(URL_IFFI, z, c)
                esito[k] = costruisci_iffi(next(estrai_zip(z, tmp / "iffi").rglob("*.shp")), dest)
            elif k == "vincolo":
                esito[k] = costruisci_vincolo(dest, tmp, c)
            elif k == "incendi":
                esito[k] = costruisci_effis(scarica_effis(c), dest)
            elif k == "sin":
                esito[k] = costruisci_sin(dest, tmp, c)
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
def _regione_ctx(ctx: dict) -> str | None:
    r = norm(ctx.get("regione") or "")
    if not r:
        return None
    for reg in [*VINCOLO_REGIONI, *VINCOLO_SENZA]:
        if norm(reg) == r or norm(reg).startswith(r) or r.startswith(norm(reg)):
            return reg
    return ctx.get("regione")


def _nota_vincolo(e: dict, ctx: dict, dati: Path) -> dict:
    """Il vincolo idrogeologico c'è solo per alcune regioni: fuori da quelle l'esito è «non_disponibile» con il motivo,
    mai «nessuna» (che vorrebbe dire «non vincolato»)."""
    info = leggi_info(Path(dati) / "vincolo_idrogeologico.sqlite")
    try:
        coperte = list(json.loads(info.get("regioni") or "{}"))
    except ValueError:
        coperte = []
    reg = _regione_ctx(ctx)
    if e["esito"] == "non_disponibile":
        return e
    if reg and reg not in coperte:
        motivo = VINCOLO_SENZA.get(reg, "la Regione non pubblica un servizio aperto con i perimetri")
        return {**esito_vuoto({**_strato("vincolo_idrogeologico"), "id": e["strato"]}, "non_disponibile",
                              f"{reg}: {motivo}. Verificare presso il Comune o la Regione."), "gruppo": e["gruppo"]}
    if not reg and e["esito"] == "nessuna":
        e = {**e, "esito": "non_disponibile",
             "nota": ("regione del terreno non indicata e nessun perimetro nei dintorni: il vincolo è disponibile solo per "
                      + ", ".join(coperte) + "; verificare presso il Comune.")}
    elif e["esito"] != "nessuna":
        e = {**e, "nota": "Il vincolo non vieta l'impianto: serve l'autorizzazione per i movimenti di terreno "
                          "(R.D. 3267/1923 art. 7 e leggi regionali). " + (e.get("nota") or "")}
    return e


def valuta(terreno, ctx: dict) -> list[dict]:
    """Esiti degli strati del gruppo «rischi» (§ 4), dagli archivi in ctx["dati"]."""
    dati = Path(ctx.get("dati") or DATI)
    ctx = {**ctx, "dati": dati}
    out = []
    for s in miei_strati():
        try:
            e = valuta_strato(s, terreno, ctx)
        except Exception as ex:      # noqa: BLE001 - un archivio guasto non ferma gli altri
            log.exception("rischi: %s non valutato", s["id"])
            e = esito_vuoto(s, "non_disponibile", f"valutazione non riuscita ({ex.__class__.__name__})")
        if s["id"].startswith(("frane_pai", "alluvioni")) and e["esito"] in ("interferenza", "fascia", "vicino"):
            classi = sorted({x.get("tipo") for x in e.get("elementi", []) if x.get("tipo")})
            e["nota"] = (f"Classi trovate: {', '.join(classi)}. " if classi else "") + NOTA_PAI
        elif s["id"] == "vincolo_idrogeologico":
            e = _nota_vincolo(e, ctx, dati)
        elif s["id"] == "incendi_effis" and e["esito"] in ("interferenza", "vicino"):
            anni = sorted({x.get("tipo") for x in e.get("elementi", []) if x.get("tipo")})
            e["nota"] = (f"Incendi del {', '.join(anni)} (EFFIS, solo aree di almeno ~30 ha). L. 353/2000 art. 10: "
                         "per 15 anni la destinazione non può cambiare e per 10 anni vi sono vietati edifici e "
                         "strutture per attività produttive: verificare il catasto comunale delle aree percorse dal "
                         "fuoco, che è la fonte ufficiale.")
        elif s["id"] == "incendi_effis" and e["esito"] == "nessuna":
            per = leggi_info(dati / "incendi_effis.sqlite").get("periodo", "")
            e["nota"] = (f"Nessuna area percorsa nell'archivio EFFIS{' (' + per + ')' if per else ''}, che ha solo gli "
                         "incendi di almeno ~30 ha: il catasto comunale delle aree percorse dal fuoco (L. 353/2000, "
                         "15 anni) resta da verificare.")
        elif s["id"] == "sin" and e["esito"] == "interferenza":
            e["nota"] = ("Area di un Sito di interesse nazionale da bonificare: area idonea (D.Lgs. 190/2024 art. 11-bis "
                         "c. 1 lett. b), compatibilmente con le attività di bonifica.")
        if e["esito"] == "non_disponibile" and not e.get("nota"):
            e["nota"] = NOTA_MANCA
        out.append(e)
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
