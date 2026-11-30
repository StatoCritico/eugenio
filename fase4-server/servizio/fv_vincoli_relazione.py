"""Relazione di fattibilità (PDF) della «Valutazione vincoli per fotovoltaico a terra» (fase 18, § 8 del contratto).

Dalla risposta dell'analisi (`fv_vincoli.esegui`) si compone un `report.Documento` e lo si stampa con fpdf2 (report.py):
  * copertina: terreno (dati catastali, comune, superficie), potenza di riferimento, CER sì/no, giudizio sintetico con i
    motivi e la **mappa statica** (ortofoto AGEA 2022-2024 dal proxy delle ortofoto, CC BY 4.0, con il contorno del
    terreno e la superficie utilizzabile; se le tessere non arrivano, uno schema senza ortofoto);
  * vincoli per gruppo (esito, quota, distanza, norma), aree idonee, superficie utilizzabile e potenza installabile,
    producibilità, cumulo (tabella per fascia e impianti più vicini), rete (cabina primaria più vicina, area del GSE **solo
    come codice**, saturazione), fonti e licenze di tutto, avvertenza legale.
Numeri col punto delle migliaia (report.numero). Le aree convenzionali del GSE non entrano mai nella mappa.
"""
from __future__ import annotations

import asyncio
import base64
import io
import logging
import math
from pathlib import Path

from . import config as C, report as R

log = logging.getLogger(__name__)

PIXEL_MAX = 900               # lato massimo della mappa
TESSERE_MAX = 16
ATTESA_TESSERE_S = 25
FONTE_ORTOFOTO = "agea"
ESITI = {"interferenza": "interferisce", "fascia": "nella fascia di rispetto", "vicino": "vicino",
         "nessuna": "nessuna interferenza", "non_disponibile": "dato non ancora disponibile"}
EFFETTI = {"esclude": "esclude", "condiziona": "condiziona", "segnala": "da verificare", "idonea": "area idonea",
           "informa": "informativo"}
SEMAFORI = {"rosso": "rosso", "giallo": "giallo", "verde": "verde", "grigio": "grigio (dati non disponibili)"}
CLASSI = {"idonea": "idonea", "non_idonea": "non idonea", "ordinaria": "ordinaria (né idonea né non idonea)",
          "da_verificare": "da verificare"}
DA_VERIFICARE = (
    "certificato di destinazione urbanistica (CDU) del Comune e norme del piano urbanistico comunale;",
    "piano paesaggistico regionale e piani territoriali (provinciali, dei parchi, di bacino);",
    "vincolo idrogeologico, fasce fluviali e pericolosità (PAI/PGRA), usi civici;",
    "parere degli enti competenti (Soprintendenza, Regione, Provincia, Comune, gestore di rete) e procedura autorizzativa;",
    "connessione: preventivo del gestore di rete (STMG) e, per le CER, area convenzionale con la ricerca per POD del GSE.",
)


def numero(x, d: int = 0) -> str:
    return "—" if x is None else R.numero(float(x), d)


# ---------------------------------------------------------------------------------------------- mappa statica
def _pixel(lon: float, lat: float, z: int) -> tuple[float, float]:
    n = 256 * 2 ** z
    s = math.sin(math.radians(max(-85.0, min(85.0, lat))))
    return (lon + 180) / 360 * n, (0.5 - math.log((1 + s) / (1 - s)) / (4 * math.pi)) * n


def _zoom(o: float, s: float, e: float, n: float) -> int:
    for z in range(18, 9, -1):
        x0, y0 = _pixel(o, n, z)
        x1, y1 = _pixel(e, s, z)
        nt = (math.floor(x1 / 256) - math.floor(x0 / 256) + 1) * (math.floor(y1 / 256) - math.floor(y0 / 256) + 1)
        if max(x1 - x0, y1 - y0) <= PIXEL_MAX and nt <= TESSERE_MAX:
            return z
    return 10


async def prendi_tessera(z: int, x: int, y: int) -> tuple[bytes, str] | None:
    """(byte, anni) della tessera AGEA dalla copia del proxy delle ortofoto o dalla fonte; None se non c'è."""
    from . import ortofoto as O
    f = O.fonti().get(FONTE_ORTOFOTO)
    if f is None or not f.accesa() or not f.nei_report or not O.dentro(f, z, x, y):
        return None
    p = O.file_copia(f, z, x, y)
    d = O.leggi_copia(p) if f.cache else None
    if d is not None:
        try:
            return d, O.file_anno(p).read_text(encoding="ascii").strip()
        except OSError:
            pass
    if (await asyncio.to_thread(O.guasti.ferma_per, f.id)) > 0:
        return None
    r = await O.tessera_anni(f, z, x, y)
    if not isinstance(r, tuple):
        return None
    dati, _tipo, usati = r
    return dati, ",".join(map(str, usati))


def _citazione_ortofoto(anni: set[int]) -> str:
    try:
        from . import ortofoto as O
        f = O.fonti().get(FONTE_ORTOFOTO)
        if f is None:
            return ""
        return f.citazione.replace("{anni}", O.testo_anni(anni) if anni else O.testo_anni(f.anni, intervallo=True))
    except Exception:   # noqa: BLE001
        return "AGEA – Agenzia per le Erogazioni in Agricoltura, ortofoto RGB (CC BY 4.0)"


async def mappa(esito: dict) -> dict | None:
    """{"png": byte, "didascalia": testo, "ortofoto": bool} con il terreno; None se Pillow manca."""
    try:
        from PIL import Image  # noqa: F401
        from shapely.geometry import shape
    except ImportError:
        return None
    t = shape(esito["terreno"])
    o, s, e, n = t.bounds
    mx, my = max((e - o) * 0.35, 0.0015), max((n - s) * 0.35, 0.0011)
    o, s, e, n = o - mx, s - my, e + mx, n + my
    z = _zoom(o, s, e, n)
    x0, y0 = _pixel(o, n, z)
    x1, y1 = _pixel(e, s, z)
    tx = range(math.floor(x0 / 256), math.floor(x1 / 256) + 1)
    ty = range(math.floor(y0 / 256), math.floor(y1 / 256) + 1)
    chiavi = [(z, i, j) for i in tx for j in ty]
    try:
        tessere = await asyncio.wait_for(asyncio.gather(*(prendi_tessera(*k) for k in chiavi), return_exceptions=True),
                                         ATTESA_TESSERE_S)
    except (asyncio.TimeoutError, Exception) as ex:   # noqa: BLE001
        log.info("fv_vincoli: tessere della mappa non arrivate (%s)", ex)
        tessere = [None] * len(chiavi)
    pezzi = {k: v for k, v in zip(chiavi, tessere) if isinstance(v, tuple)}
    return await asyncio.to_thread(_disegna, esito, z, (x0, y0, x1, y1), tx, ty, pezzi)


def _font(dim: int):
    from PIL import ImageFont
    for f in (Path(C.REPORT_FONT_DIR) / "DejaVuSans.ttf", Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")):
        try:
            return ImageFont.truetype(str(f), dim)
        except OSError:
            continue
    return ImageFont.load_default()


def _disegna(esito: dict, z: int, px: tuple, tx, ty, pezzi: dict) -> dict:
    from PIL import Image, ImageDraw
    from shapely.geometry import shape
    x0, y0, x1, y1 = px
    ox, oy = tx[0] * 256, ty[0] * 256
    tela = Image.new("RGB", (len(tx) * 256, len(ty) * 256), (246, 246, 242))
    anni: set[int] = set()
    for (zz, i, j), (dati, a) in pezzi.items():
        try:
            im = Image.open(io.BytesIO(dati)).convert("RGBA")
            tela.paste(im, ((i - tx[0]) * 256, (j - ty[0]) * 256), im)
            anni |= {int(x) for x in str(a).split(",") if x.strip().isdigit()}
        except Exception:   # noqa: BLE001 - tessera rotta: resta il fondo
            continue
    ortofoto = bool(pezzi)
    if not ortofoto:                                  # schema: griglia leggera ogni 100 m circa
        d = ImageDraw.Draw(tela)
        for k in range(0, tela.width, 64):
            d.line([(k, 0), (k, tela.height)], fill=(225, 225, 220))
        for k in range(0, tela.height, 64):
            d.line([(0, k), (tela.width, k)], fill=(225, 225, 220))
    sopra = Image.new("RGBA", tela.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(sopra)

    def anelli(g):
        for p in getattr(g, "geoms", [g]):
            if p.geom_type != "Polygon":
                continue
            yield [(_pixel(lon, lat, z)[0] - ox, _pixel(lon, lat, z)[1] - oy) for lon, lat in p.exterior.coords]
            for b in p.interiors:
                yield [(_pixel(lon, lat, z)[0] - ox, _pixel(lon, lat, z)[1] - oy) for lon, lat in b.coords]
    if esito.get("utilizzabile"):
        for a in anelli(shape(esito["utilizzabile"])):
            d.polygon(a, fill=(46, 157, 79, 90))
    for a in anelli(shape(esito["terreno"])):
        d.line(a + a[:1], fill=(20, 20, 20, 255), width=6)
        d.line(a + a[:1], fill=(255, 212, 0, 255), width=3)
    tela = Image.alpha_composite(tela.convert("RGBA"), sopra)
    tela = tela.crop((int(x0 - ox), int(y0 - oy), int(x1 - ox), int(y1 - oy))).convert("RGB")
    # barra della scala (metri per pixel a quella latitudine)
    lat = esito["centroide"][1]
    mpp = 156543.03392 * math.cos(math.radians(lat)) / 2 ** z
    obiettivo = tela.width * mpp / 4
    passo = max(10, 10 ** math.floor(math.log10(obiettivo)))
    lung = next(v for v in (passo * 5, passo * 2, passo) if v <= obiettivo) if obiettivo >= passo else passo
    w = lung / mpp
    d = ImageDraw.Draw(tela)
    xb, yb = 12, tela.height - 16
    d.rectangle([xb - 4, yb - 20, xb + w + 60, yb + 8], fill=(255, 255, 255))
    d.line([(xb, yb), (xb + w, yb)], fill=(0, 0, 0), width=3)
    d.text((xb + w + 6, yb - 12), f"{numero(lung)} m" if lung < 1000 else f"{numero(lung / 1000, 1 if lung % 1000 else 0)} km",
           fill=(0, 0, 0), font=_font(13))
    d.text((tela.width - 22, 8), "N", fill=(0, 0, 0) if not ortofoto else (255, 255, 255), font=_font(16))
    buf = io.BytesIO()
    tela.save(buf, "PNG", optimize=True)
    if ortofoto:
        cit = _citazione_ortofoto(anni)
        did = (f"Terreno (contorno giallo) e superficie utilizzabile (verde) su ortofoto {cit}; particelle: Agenzia delle "
               "Entrate (CC BY 4.0).")
    else:
        cit = ""
        did = "Schema del terreno (contorno giallo) e della superficie utilizzabile (verde): ortofoto non disponibile ora."
    return {"png": buf.getvalue(), "didascalia": did[:300], "ortofoto": ortofoto, "citazione": cit}


# ---------------------------------------------------------------------------------------------- documento
def _terreno_testo(esito: dict) -> str:
    ps = esito.get("particelle") or []
    if not ps:
        return "terreno indicato sulla mappa"
    return "; ".join(f"{p['comune']}{' sez. ' + p['sezione'] if p.get('sezione') else ''} foglio {p['foglio']} "
                     f"particella {p['particella']}" for p in ps)


def nome_file(esito: dict) -> str:
    ps = esito.get("particelle") or []
    base = f"vincoli_fv_{ps[0]['riferimento']}" if ps else "vincoli_fv_terreno"
    d = R.Documento(titolo="x", nome_file=base[:100])
    return R.nome_file(d, "pdf")


def _kw(x) -> str:
    x = float(x or 0)
    return f"{numero(x / 1000, 2)} MWp" if x >= 1000 else f"{numero(x)} kWp"


def documento(esito: dict, mappa_: dict | None) -> R.Documento:
    sez: list[R.Sezione] = []
    c = esito.get("comune") or {}
    sup = esito["superficie_m2"]
    voci = [R.Voce(chiave="Terreno", valore=_terreno_testo(esito)),
            R.Voce(chiave="Comune", valore=f"{c.get('nome') or '—'}" + (f" ({c['provincia']})" if c.get("provincia") else "")
                   + (f", {c['regione']}" if c.get("regione") else "") + (f" – ISTAT {c['istat']}" if c.get("istat") else "")),
            R.Voce(chiave="Superficie del terreno", valore=f"{numero(sup)} m² ({numero(sup / 10000, 2)} ha)"),
            R.Voce(chiave="Potenza di riferimento", valore=_kw(esito["potenza_kwp"])),
            R.Voce(chiave="Tipo di impianto", valore="agrivoltaico" if esito.get("agrivoltaico") else "a terra"),
            R.Voce(chiave="Comunità energetica (CER)", valore="sì" if esito.get("cer") else "no")]
    if esito.get("cer") and esito.get("area_gse"):
        voci.append(R.Voce(chiave="Area convenzionale GSE (codice)", valore=f"{esito['area_gse']} – {esito.get('nota_area_gse', '')}"))
    voci.append(R.Voce(chiave="Giudizio sintetico", valore=esito["giudizio"].upper()))
    blocchi: list = [R.ChiaveValore(voci=voci),
                     R.Avvertenza(testo=f"Giudizio sintetico: {esito['giudizio']}.",
                                  livello="attenzione" if esito["giudizio"] in ("critico", "non fattibile") else "info"),
                     R.Elenco(voci=[m[:1].upper() + m[1:] for m in esito.get("motivi") or []])]
    if mappa_:
        blocchi.append(R.Immagine(formato="png", dati=base64.b64encode(mappa_["png"]).decode(),
                                  didascalia=mappa_["didascalia"], larghezza_cm=16))
    sez.append(R.Sezione(titolo="Terreno e risultato", blocchi=blocchi))

    # vincoli per gruppo
    from fv_vincoli import NOMI_GRUPPI
    from fv_vincoli.analisi import riassunto_gruppi
    gruppi = {g["gruppo"]: g for g in riassunto_gruppi(esito["esiti"])}
    b: list = [R.Paragrafo(testo="Per ogni strato: effetto sul progetto (esclude, condiziona, da verificare, informativo), esito "
                                  "sul terreno, quota del terreno coperta (con la fascia di rispetto, se c'è), distanza minima e "
                                  "riferimento normativo. «Dato non ancora disponibile» vuol dire che l'archivio non è ancora "
                                  "sul server: non va letto come «nessun vincolo».")]
    for g, nome in NOMI_GRUPPI.items():
        es = [e for e in esito["esiti"] if e.get("gruppo") == g]
        if not es:
            continue
        righe = []
        for e in es:
            el = "; ".join(x.get("nome") or x.get("tipo") or "" for x in (e.get("elementi") or [])[:3])
            righe.append([e.get("nome") or e["strato"],
                          f"{ESITI.get(e['esito'], e['esito'])} ({EFFETTI.get(e.get('effetto'), e.get('effetto') or '')})",
                          None if e["esito"] == "non_disponibile" else round(100 * float(e.get("quota") or 0), 1),
                          None if e.get("distanza_m") is None else round(float(e["distanza_m"])),
                          e.get("norma") or "", (el + (f" – {e['nota']}" if e.get("nota") else ""))[:300]])
        b.append(R.Tabella(titolo=f"{nome} – semaforo {SEMAFORI[gruppi[g]['semaforo']]}",
                           intestazioni=["Strato", "Esito (effetto)", "Quota %", "Distanza m", "Norma", "Elementi e note"],
                           righe=righe, decimali=[None, None, 1, 0, None, None]))
    if len(b) == 1:
        b.append(R.Paragrafo(testo="Nessuno strato di vincoli è ancora nel registro di questa installazione."))
    sez.append(R.Sezione(titolo="Vincoli per gruppo", blocchi=b))

    # aree idonee
    i = esito.get("idoneita") or {}
    b = [R.ChiaveValore(voci=[R.Voce(chiave="Regime", valore={"cer": "CER (potenza sotto 1 MWp)", "aree_idonee": "aree idonee",
                                                               "ordinario": "ordinario"}.get(i.get("regime"), i.get("regime") or "—")),
                              R.Voce(chiave="Classe", valore=CLASSI.get(i.get("classe"), i.get("classe") or "—")),
                              R.Voce(chiave="Procedura indicativa", valore=i.get("procedura") or "—")])]
    if i.get("criteri"):
        b.append(R.Tabella(intestazioni=["Criterio", "Testo", "Soddisfatto", "Misura"],
                           righe=[[x.get("codice", ""), (x.get("testo") or "")[:300], x.get("soddisfatto"), x.get("misura") or ""]
                                  for x in i["criteri"][:60]]))
    if i.get("nota"):
        b.append(R.Paragrafo(testo=i["nota"]))
    if esito.get("cer"):
        b.append(R.Avvertenza(livello="info", testo="Con la CER (potenza sotto 1 MWp) la classificazione delle aree idonee è sempre "
                              "valutata" + (f"; area convenzionale del GSE del terreno: codice {esito['area_gse']} ({NOTA_GSE_TESTO})."
                                            if esito.get("area_gse") else ".")))
    sez.append(R.Sezione(titolo="Aree idonee", blocchi=b))

    # superficie e potenza
    ut = esito["utilizzabile_m2"]
    voci = [R.Voce(chiave="Superficie del terreno", valore=f"{numero(sup)} m²"),
            R.Voce(chiave="Margine perimetrale", valore=f"{numero(esito.get('margine_m', 5))} m"),
            R.Voce(chiave="Superficie esclusa (vincoli e margine)", valore=f"{numero(max(0.0, sup - ut))} m²"),
            R.Voce(chiave="Superficie utilizzabile", valore=f"{numero(ut)} m² ({numero(ut / 10000, 2)} ha, {numero(100 * ut / sup if sup else 0)} %)"),
            R.Voce(chiave="Superficie specifica", valore=f"{numero(esito['ha_mwp'], 1)} ha per MWp ({'agrivoltaico' if esito.get('agrivoltaico') else 'a terra'})"),
            R.Voce(chiave="Potenza installabile", valore=_kw(esito["potenza_installabile_kwp"])),
            R.Voce(chiave="Potenza di riferimento", valore=_kw(esito["potenza_kwp"])),
            R.Voce(chiave="Superficie necessaria per la potenza di riferimento", valore=f"{numero(esito['superficie_necessaria_m2'])} m²"),
            R.Voce(chiave="Confronto", valore="la superficie utilizzabile basta" if esito.get("basta") else "la superficie utilizzabile non basta")]
    sez.append(R.Sezione(titolo="Superficie utilizzabile e potenza installabile",
                         blocchi=[R.ChiaveValore(voci=voci), R.Paragrafo(testo=f"Nota: {esito.get('nota_superficie', '')}. "
                                  "Le superfici specifiche sono valori indicativi (accessi, cabine, distanze tra le file).")]))

    # producibilità
    so = esito.get("sole") or {}
    voci = [R.Voce(chiave="Producibilità specifica", valore=f"{numero(so.get('kwh_kwp'))} kWh/kWp all'anno" if so.get("kwh_kwp") else "—")]
    if so.get("energia_mwh_riferimento") is not None:
        voci.append(R.Voce(chiave="Energia con la potenza di riferimento", valore=f"{numero(so['energia_mwh_riferimento'])} MWh all'anno"))
        voci.append(R.Voce(chiave="Energia con la potenza installabile", valore=f"{numero(so['energia_mwh_installabile'])} MWh all'anno"))
    voci.append(R.Voce(chiave="Metodo", valore=so.get("metodo") or so.get("nota") or "—"))
    sez.append(R.Sezione(titolo="Producibilità", blocchi=[R.ChiaveValore(voci=voci)]))

    # cumulo
    cu = esito.get("cumulo") or {}
    b = []
    if cu.get("fasce"):
        b.append(R.Tabella(titolo=f"Impianti FV a terra già realizzati entro {numero(cu.get('raggio_km', 30))} km",
                           intestazioni=["Entro (km)", "Impianti", "Superficie (ha)", "Potenza stimata (MWp)"],
                           righe=[[f.get("km"), f.get("n"), round(float(f.get("area_m2") or 0) / 10000, 1),
                                   round(float(f.get("potenza_kwp") or 0) / 1000, 2)] for f in cu["fasce"]],
                           decimali=[0, 0, 1, 2]))
    if cu.get("impianti"):
        b.append(R.Tabella(titolo="Impianti più vicini", intestazioni=["Impianto", "Distanza (km)", "Superficie (ha)", "Potenza stimata (kWp)", "Fonte"],
                           righe=[[x.get("nome") or "—", round(float(x.get("distanza_m") or 0) / 1000, 2),
                                   round(float(x.get("area_m2") or 0) / 10000, 2), round(float(x.get("potenza_kwp") or 0)),
                                   x.get("fonte") or ""] for x in cu["impianti"][:15]],
                           decimali=[None, 2, 2, 0, None]))
    if cu.get("progetti"):
        b.append(R.Paragrafo(testo=f"Progetti in iter nel comune (elaborazione, senza i dati di origine): {cu['progetti'] if isinstance(cu['progetti'], str) else len(cu['progetti'])}."))
    b.append(R.Paragrafo(testo=cu.get("nota") or ("Censimento degli impianti già realizzati attorno al terreno, per gli impatti "
                                                  "cumulativi; potenza stimata dalla superficie.")))
    sez.append(R.Sezione(titolo="Impianti esistenti e cumulo", blocchi=b))

    # rete
    re_ = esito.get("rete") or {}
    b = []
    if re_.get("cabine"):
        b.append(R.Tabella(titolo="Cabine primarie più vicine",
                           intestazioni=["Cabina", "Codice cabina", "Area GSE (codice)", "Gestore", "Distanza (km)", "Saturazione"],
                           righe=[[x.get("nome") or "—", x.get("codice_cp") or "—", x.get("area_gse") or "—", x.get("gestore") or "—",
                                   round(float(x.get("distanza_m") or 0) / 1000, 2), x.get("livello") or "senza dato"] for x in re_["cabine"]],
                           decimali=[None, None, None, None, 2, None]))
        cc = re_.get("criticita_comune")
        if cc:
            b.append(R.Paragrafo(testo=f"Criticità del comune (classificazione di EuGEnio sui dati di e-distribuzione): livello {cc.get('livello') or 'senza dato'}"
                                       + (f", dato del {cc['data']}" if cc.get("data") else "") + "."))
        b.append(R.Paragrafo(testo="Distanza in linea d'aria dal centro del terreno. L'area convenzionale del GSE è riportata solo "
                                   f"col suo codice ({NOTA_GSE_TESTO}); la connessione si verifica col preventivo del gestore di rete."))
    else:
        b.append(R.Paragrafo(testo=re_.get("nota") or "Dati della rete elettrica non disponibili."))
    sez.append(R.Sezione(titolo="Rete elettrica", blocchi=b))

    # avvertenza legale
    sez.append(R.Sezione(titolo="Avvertenza", blocchi=[
        R.Avvertenza(testo=esito.get("avvertenza") or AVVERTENZA_TESTO),
        R.Paragrafo(testo="Restano da verificare in ogni caso:"), R.Elenco(voci=list(DA_VERIFICARE)),
        R.Paragrafo(testo=f"Analisi EuGEnio versione {esito.get('versione', '')}; strati e regole come nel registro della fase 18 "
                          "(codice aperto su github.com/statocritico/eugenio).")]))

    fonti, visti = [], set()
    for f in esito.get("fonti") or []:
        t = (f.get("testo") or "").strip()
        if t and t not in visti:
            visti.add(t)
            u = f.get("url") or None
            fonti.append(R.Fonte(testo=t[:1000], url=u if u and u.startswith("http") and " " not in u else None))
    if mappa_ and mappa_.get("citazione"):
        fonti.append(R.Fonte(testo=f"Ortofoto della mappa: {mappa_['citazione']}", url="https://geoportale.agea.gov.it/legal-notes"))
    for f in (esito.get("rete") or {}).get("fonti") or []:
        if f not in visti:
            visti.add(f)
            fonti.append(R.Fonte(testo=f[:1000]))
    fonti.append(R.Fonte(testo="Elaborazione: EuGEnio – eugenio.statocritico.it (dati elaborati CC BY 4.0)", url=R.SITO))
    ps = esito.get("particelle") or []
    return R.Documento(titolo="Valutazione vincoli per fotovoltaico a terra",
                       sottotitolo=f"Relazione di fattibilità preliminare – {_terreno_testo(esito)}"[:300],
                       nome_file=(f"vincoli_fv_{ps[0]['riferimento']}" if ps else "vincoli_fv_terreno")[:100],
                       sezioni=sez, fonti=fonti[:100])


NOTA_GSE_TESTO = "area convenzionale proposta dalla mappa del GSE; verifica ufficiale: GSE"
AVVERTENZA_TESTO = ("Primo controllo indicativo, non sostituisce il certificato di destinazione urbanistica, la consultazione "
                    "degli strumenti di pianificazione e il parere degli enti.")


def pdf(esito: dict, mappa_: dict | None) -> bytes:
    return R.genera(documento(esito, mappa_), "pdf")
