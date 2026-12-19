"""Relazione di fattibilità (PDF) della «Valutazione vincoli per fotovoltaico a terra» (fase 18, § 8 del contratto).

Dalla risposta dell'analisi (`fv_vincoli.esegui`) si compone un `report.Documento` e lo si stampa con fpdf2 (report.py):
  * copertina: terreno (dati catastali, comune, superficie), potenza di riferimento, CER sì/no, giudizio sintetico con i
    motivi e la **mappa statica** (ortofoto AGEA 2022-2024 dal proxy delle ortofoto, CC BY 4.0, con il contorno del
    terreno e la superficie utilizzabile; se le tessere non arrivano, uno schema senza ortofoto);
  * tre sezioni come le tre domande del webinar: «1. Si può fare?» (aree idonee e zona agricola, suolo, area utile nelle
    due letture «norma»/«prudente» e nei due scenari FV a terra/agrivoltaico, tabella per particella, potenza installabile),
    «2. Dove sono i vincoli?» (ambiente, paesaggio, beni culturali, rischi: esito, quota, distanza, norma), «3. Cosa c'è
    intorno?» (impianti esistenti per le fasce dell'utente, OSM e TZ-SAM sommati senza doppioni; cabina primaria più vicina
    con distanza, saturazione e area del GSE **solo come codice**; producibilità);
  * verifiche NON fatte (CDU, usi civici, linee MT/BT, gasdotti, acquedotti), fonti e licenze di tutto, avvertenza legale.
10/12/2026 (richiesta di Paolo): **scheda riassuntiva** in prima pagina (una riga per tema con la classe colorata e una
frase, `analisi.scheda_riassuntiva`: riassume il giudizio sintetico, non lo sostituisce), **pendenza per fasce** nella
sezione 1 (quota e pendenza media, superficie per fasce, parte oltre la soglia della lettura in evidenza), **producibilità
stimata** dallo storico meteo del comune nella sezione 3 e **Allegato 4 – Registro dei rischi** dopo i tre allegati D9.
Tappa 5 (01/12/2026): dopo la copertina l'**indice** (con i numeri di pagina) e **«In breve: le tre domande»**, una pagina
con la risposta a ciascuna domanda (`analisi.risposte_domande`); poi le **«Scelte dell'analista»** (effetti cambiati
dall'utente rispetto alla lettura, con la regola prudente), i dettagli delle tre domande e, se l'utente lo chiede,
l'appendice **«Confronto»** con le altre analisi della sessione (rifatte dal server).
La mappa disegna solo il terreno e l'area utile calcolata da EuGEnio, e l'area utile solo se nessuno strato con licenza
chiusa (`mostrabile = false`) la taglia: le geometrie di quegli strati non entrano mai nel PDF.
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
          "da_verificare": "da verificare (dati mancanti o norma incerta)",
          "idonea_da_confermare": "idonea, da confermare (fonte non ufficiale o dipendente dal piano comunale: effetti al condizionale)"}
# V4 (Paolo 30/11 ore 21:31): colori distinti delle cinque classi, gli stessi della pagina (stile.css, .classe-idonee-*)
COLORI_CLASSI = {"idonea": (46, 125, 50), "idonea_da_confermare": (0, 121, 107), "da_verificare": (163, 95, 0),
                 "non_idonea": (198, 40, 40), "ordinaria": (97, 97, 97)}
COLORI_GIUDIZI = {"fattibile": (46, 125, 50), "fattibile con condizioni": (191, 120, 0), "da verificare": (21, 101, 192),
                  "critico": (230, 81, 0), "non fattibile": (198, 40, 40)}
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
    if esito.get("esclusa"):                          # V2: retino unico cumulativo delle parti escluse
        maschera = Image.new("L", tela.size, 0)
        dm = ImageDraw.Draw(maschera)
        pol = shape(esito["esclusa"])
        for p_ in getattr(pol, "geoms", [pol]):
            if p_.geom_type != "Polygon":
                continue
            r = list(anelli(p_))
            dm.polygon(r[0], fill=255)
            for buco in r[1:]:
                dm.polygon(buco, fill=0)
        righe_ = Image.new("RGBA", tela.size, (0, 0, 0, 0))
        dr = ImageDraw.Draw(righe_)
        for k in range(-tela.height, tela.width, 10):
            dr.line([(k, tela.height), (k + tela.height, 0)], fill=(211, 47, 47, 230), width=2)
        sopra.paste(righe_, (0, 0), maschera)
        for a in anelli(pol):
            d.line(a + a[:1], fill=(211, 47, 47, 255), width=2)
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
    utile = "superficie utile (verde)" if esito.get("utilizzabile") else \
        "superficie utile non disegnata (la tagliano strati con licenza chiusa: se ne danno solo le superfici)"
    if esito.get("esclusa"):
        utile += ", parte esclusa dai vincoli (retino rosso unico, senza distinguere gli strati)"
    if ortofoto:
        cit = _citazione_ortofoto(anni)
        did = (f"Terreno (contorno giallo) e {utile} su ortofoto {cit}; particelle: Agenzia delle "
               "Entrate (CC BY 4.0).")
    else:
        cit = ""
        did = f"Schema del terreno (contorno giallo) e {utile}: ortofoto non disponibile ora."
    return {"png": buf.getvalue(), "didascalia": did[:300], "ortofoto": ortofoto, "citazione": cit}


def cartellini(esito: dict) -> bytes | None:
    """PNG con due cartellini colorati (giudizio sintetico e classe delle aree idonee), perché il PDF di report.py non ha
    blocchi colorati: colori e testi distinti per ogni classe (V4). None senza Pillow."""
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return None
    i = esito.get("idoneita") or {}
    voci = [("Giudizio sintetico", str(esito.get("giudizio") or "—"), COLORI_GIUDIZI.get(esito.get("giudizio"), (97, 97, 97))),
            ("Aree idonee", i.get("classe_testo") or CLASSI.get(i.get("classe"), i.get("classe") or "—"),
             COLORI_CLASSI.get(i.get("classe"), (97, 97, 97)))]
    w, h_ = 1600, 74
    im = Image.new("RGB", (w, h_ * len(voci) + 12 * (len(voci) - 1)), (255, 255, 255))
    d = ImageDraw.Draw(im)
    f1, f2 = _font(24), _font(30)
    for k, (titolo, testo, col) in enumerate(voci):
        y = k * (h_ + 12)
        d.rounded_rectangle([0, y, w - 1, y + h_], radius=10, fill=col)
        d.text((22, y + 22), titolo.upper(), fill=(255, 255, 255), font=f1)
        d.text((380, y + 18), testo[:70], fill=(255, 255, 255), font=f2)
    buf = io.BytesIO()
    im.save(buf, "PNG", optimize=True)
    return buf.getvalue()


# ---------------------------------------------------------------------------------------------- documento
def _terreno_testo(esito: dict) -> str:
    ps = esito.get("particelle") or []
    if not ps:
        return "terreno indicato sulla mappa"
    return "; ".join(f"{p['comune']}{' sez. ' + p['sezione'] if p.get('sezione') else ''} foglio {p['foglio']} "
                     f"particella {p['particella']}" for p in ps)


def nome_file(esito: dict, formato: str = "pdf") -> str:
    ps = esito.get("particelle") or []
    base = f"vincoli_fv_{ps[0]['riferimento']}" if ps else "vincoli_fv_terreno"
    d = R.Documento(titolo="x", nome_file=base[:100])
    return R.nome_file(d, formato)


def _kw(x) -> str:
    x = float(x or 0)
    return f"{numero(x / 1000, 2)} MWp" if x >= 1000 else f"{numero(x)} kWp"


def _m2(x) -> str:
    return f"{numero(x)} m² ({numero(float(x or 0) / 10000, 2)} ha)"


def _tabella_gruppi(esito: dict, gruppi_id, gruppi_sem: dict, nomi: dict) -> list:
    b = []
    for g in gruppi_id:
        es = [e for e in esito["esiti"] if e.get("gruppo") == g]
        if not es:
            continue
        righe = []
        for e in es:
            el = "; ".join(x.get("nome") or x.get("tipo") or "" for x in (e.get("elementi") or [])[:3])
            eff = EFFETTI.get(e.get("effetto"), e.get("effetto") or "")
            ep = e.get("effetto_prudente")
            if e.get("effetto_utente"):          # tappa 5: effetto scelto dall'analista
                o = e.get("effetti_originali") or {}
                eff = (f"{EFFETTI.get(e['effetto_utente'], e['effetto_utente'])} per scelta dell'analista; norma: "
                       f"{EFFETTI.get(o.get('norma'), o.get('norma') or '—')}, prudente: {EFFETTI.get(o.get('prudente'), o.get('prudente') or '—')}")
            elif ep and ep != e.get("effetto"):
                eff += f"; prudente: {EFFETTI.get(ep, ep)}"
            if e.get("origine_effetto") == "legge" and e.get("effetto_legge"):      # D17
                eff += "; effetto di legge"
            elif e.get("origine_effetto") == "decisione" and e.get("effetto") in ("esclude", "condiziona", "segnala"):
                eff += "; decisione di EuGEnio" + (f", per legge {EFFETTI.get(e['effetto_legge'], e['effetto_legge'])}"
                                                   if e.get("effetto_legge") else "")
            righe.append([e.get("nome") or e["strato"], f"{ESITI.get(e['esito'], e['esito'])} ({eff})",
                          None if e["esito"] == "non_disponibile" else round(100 * float(e.get("quota") or 0), 1),
                          None if e.get("distanza_m") is None else round(float(e["distanza_m"])),
                          e.get("norma") or "", (el + (f" – {e['nota']}" if e.get("nota") else ""))[:300]])
        sem = (gruppi_sem.get(g) or {}).get("semaforo", "grigio")
        b.append(R.Tabella(titolo=f"{nomi.get(g, g)} – semaforo {SEMAFORI[sem]}",
                           intestazioni=["Strato", "Esito (effetto)", "Quota %", "Distanza m", "Norma", "Elementi e note"],
                           righe=righe, decimali=[None, None, 1, 0, None, None]))
        nota = nota_gruppo(esito, g)
        if nota:
            b.append(R.Avvertenza(livello="info", testo=nota))
    return b


def nota_gruppo(esito: dict, gruppo: str) -> str:
    """Tappa 2: nota «cartografia ricognitiva, non certificativa» di paesaggio e beni culturali con i collegamenti al
    visualizzatore del MiC e al geoportale regionale (indirizzi interi: nel PDF si leggono e si copiano)."""
    n = (esito.get("note_gruppi") or {}).get(gruppo)
    if not n:
        return ""
    coll = "; ".join(f"{c.get('testo')}: {c.get('url')}" for c in n.get("collegamenti") or [] if c.get("url"))
    return (n.get("testo") or "") + (f" Dove verificarlo: {coll}." if coll else "")


def licenza_relazione(esito: dict) -> str:
    """Licenza del documento (report.Documento.licenza): CC BY-SA 4.0 solo se uno strato CC BY-SA (alluvioni ISPRA, IFFI)
    trova qualcosa sul terreno o vicino (decisione di Paolo, 02/12/2026, D16), altrimenti CC BY 4.0."""
    lic = (esito.get("licenze") or {}).get("relazione")
    return lic if lic in ("CC BY 4.0", "CC BY-SA 4.0") else "CC BY 4.0"




def _scelte(esito: dict, lettura: str) -> R.Sezione | None:
    """Sezione «Scelte dell'analista» (tappa 5): una riga per strato con l'effetto cambiato dall'utente, l'effetto
    applicato e il minimo di legge (D17, decisione di Paolo, 02/12/2026: gli effetti di legge non si allentano), con gli
    avvisi delle scelte ignorate o applicate solo fino alla legge."""
    righe = esito.get("scelte_analista") or []
    if not righe:
        return None
    def _app(r):
        a = r.get("applicato") or {}
        if not a:
            return EFFETTI.get(r.get("scelto"), r.get("scelto"))
        return (EFFETTI.get(a.get("norma"), a.get("norma")) if a.get("norma") == a.get("prudente") else
                f"norma: {EFFETTI.get(a.get('norma'), a.get('norma'))}; prudente: {EFFETTI.get(a.get('prudente'), a.get('prudente'))}")
    def _legge(r):
        lg = r.get("legge") or {}
        if not lg.get("effetto"):
            return "nessuno (decisione)" if lg.get("origine") == "decisione" else "—"
        return f"{EFFETTI.get(lg['effetto'], lg['effetto'])} ({lg.get('norma') or 'norma'})"[:200]
    tab = R.Tabella(titolo=f"Effetti scelti dall'analista e differenza rispetto alla lettura «{lettura}»",
                    intestazioni=["Strato", "Scelta per", "Lettura «norma»", "Lettura «prudente»", "Scelta dell'analista",
                                  "Applicata", "Minimo di legge", f"Rispetto a «{lettura}»", "Sul terreno"],
                    righe=[[r.get("nome") or r["strato"], "strato" if r.get("scelta_da") == "strato" else f"gruppo «{r.get('gruppo_nome') or r.get('gruppo')}»",
                            EFFETTI.get(r.get("norma"), r.get("norma") or "—"), EFFETTI.get(r.get("prudente"), r.get("prudente") or "—"),
                            EFFETTI.get(r.get("scelto"), r.get("scelto")), _app(r), _legge(r), r.get("differenza_lettura") or "—",
                            ESITI.get(r.get("esito"), r.get("esito") or "—")] for r in righe[:80]])
    b: list = [R.Paragrafo(testo="L'analista ha cambiato l'effetto di alcuni strati rispetto alla lettura scelta (riquadro "
                                 "«Personalizza» della pagina). Si possono cambiare le decisioni di EuGEnio (letture "
                                 "prudenti, Natura 2000 e parchi, soglie, criteri tecnici), non gli effetti imposti dalla "
                                 "legge: una scelta che scenderebbe sotto il minimo di legge vale solo fino a quello o è "
                                 "ignorata (decisione di Paolo, 02/12/2026). Area utile e giudizio di questa relazione "
                                 "tengono conto delle scelte; la classificazione delle aree idonee no: segue le regole di "
                                 "legge."), tab]
    avvisi = list(dict.fromkeys(r.get("avviso") or r.get("nota") for r in righe if r.get("avviso") or r.get("nota")))
    if avvisi:
        b.append(R.Avvertenza(livello="attenzione", testo="Effetti di legge: " + "; ".join(avvisi) + "."))
    # note degli strati abbassati dall'analista (decisione di Paolo, 02/12/2026, DA–DE: aree PAI, PS267 zona 2, fasce
    # stradali, parchi)
    note = list(dict.fromkeys(r.get("nota_scelta") for r in righe if r.get("nota_scelta")))
    if note:
        b.append(R.Avvertenza(livello="attenzione", testo="Effetti abbassati dall'analista: " + " ".join(note)))
    return R.Sezione(titolo="Scelte dell'analista", blocchi=b)


def _riassunto(esito: dict, lettura: str) -> R.Sezione:
    """«In breve: le tre domande» (tappa 5): una pagina con la risposta a ciascuna domanda, poi i dettagli."""
    from fv_vincoli.analisi import risposte_domande
    risposte = ((esito.get("risposte") or {}).get(lettura)) or risposte_domande(esito, lettura)
    b: list = [R.Paragrafo(testo=f"Giudizio sintetico (lettura «{lettura}»): {esito['giudizio']}. Le risposte qui sotto "
                                 "riassumono i dettagli delle sezioni 1, 2 e 3.")]
    for n, x in enumerate(risposte, 1):
        b.append(R.ChiaveValore(titolo=f"{n}. {x['titolo']}", voci=[
            R.Voce(chiave="Risposta", valore=x["risposta"]),
            R.Voce(chiave="Semaforo", valore=SEMAFORI.get(x.get("semaforo"), x.get("semaforo") or "—"))]))
        if x.get("punti"):
            b.append(R.Elenco(voci=[str(p)[:400] for p in x["punti"][:6]]))
    return R.Sezione(titolo="In breve: le tre domande", blocchi=b, nuova_pagina=True)


def _confronto(esito: dict, righe: list[dict], lettura: str) -> R.Sezione:
    """Appendice «Confronto» (tappa 5): le analisi della sessione rifatte dal server, nella lettura della relazione."""
    from fv_vincoli.analisi import NOMI_SCENARI  # noqa: F401 - stessi nomi degli scenari
    tab = []
    for r in righe:
        if r.get("errore"):
            tab.append([r.get("terreno") or "—", None, None, None, "—", f"analisi non riuscita: {r['errore']}", "—", None, None, None])
            continue
        imp = ("—" if r.get("impianti") is None else
               f"{numero(r['impianti'])} entro {numero(r['fascia_km'], 1 if float(r['fascia_km']) % 1 else 0)} km "
               f"({numero(r.get('impianti_mwp') or 0, 1)} MWp)")
        tab.append([f"{r['terreno']} ({_kw(r.get('potenza_kwp'))})", round(float(r.get("superficie_m2") or 0)),
                    None if r.get("utile_terra_m2") is None else round(float(r["utile_terra_m2"])),
                    None if r.get("utile_agrivoltaico_m2") is None else round(float(r["utile_agrivoltaico_m2"])),
                    CLASSI.get(r.get("classe"), r.get("classe") or "—").split(" (")[0], r.get("giudizio") or "—", imp,
                    None if r.get("cabina_m") is None else round(float(r["cabina_m"]) / 1000, 2),
                    None if r.get("linea_at_m") is None else round(float(r["linea_at_m"]) / 1000, 2),
                    None if r.get("stazione_rtn_m") is None else round(float(r["stazione_rtn_m"]) / 1000, 2)])
    b: list = [R.Paragrafo(testo=f"Terreni analizzati nella stessa sessione (al più cinque, il primo è quello di questa "
                                 f"relazione), ognuno con la sua analisi e i suoi parametri, nella lettura «{lettura}». Le "
                                 "analisi sono state rifatte dal server per questa relazione; più particelle della stessa "
                                 "analisi restano un terreno solo."),
               R.Tabella(titolo="Confronto tra i terreni", intestazioni=["Terreno (potenza)", "Superficie m²", "Utile FV a terra m²",
                                                                        "Utile agrivoltaico m²", "Aree idonee", "Giudizio",
                                                                        "Impianti FV nella fascia", "Cabina primaria km",
                                                                        "Linea AT/AAT km", "Stazione RTN km"],
                         righe=tab, decimali=[None, 0, 0, 0, None, None, None, 2, 2, 2])]
    if any(r.get("scelte_analista") for r in righe):
        b.append(R.Paragrafo(testo="Alcune analisi hanno effetti scelti dall'analista: i numeri ne tengono conto."))
    if any(r.get("linea_at_m") is not None or r.get("stazione_rtn_m") is not None for r in righe):
        b.append(R.Paragrafo(testo="Linea AT/AAT e stazione RTN: distanza in linea d'aria; posizioni da OpenStreetMap "
                                   "(ODbL), indicative; © contributori OpenStreetMap (ODbL 1.0). Capacità di connessione: "
                                   "non ancora pubblicata da Terna."))
    if any(r.get("nc") for r in righe):
        b.append(R.Paragrafo(testo="I numeri degli impianti includono dati TZ-SAM (TransitionZero), CC BY-NC 4.0, uso non commerciale."))
    return R.Sezione(titolo="Appendice – Confronto", blocchi=b, nuova_pagina=True)


def documento(esito: dict, mappa_: dict | None, confronto: list[dict] | None = None) -> R.Documento:
    from fv_vincoli import NOMI_GRUPPI
    from fv_vincoli.analisi import DOMANDE, LETTURE, MOTIVO_PAESAGGIO, NOMI_SCENARI, SCENARI, VERIFICHE_NON_FATTE, riassunto_gruppi
    sez: list[R.Sezione] = []
    c = esito.get("comune") or {}
    sup = esito["superficie_m2"]
    lettura = esito.get("lettura", "norma")
    voci = [R.Voce(chiave="Terreno", valore=_terreno_testo(esito)),
            R.Voce(chiave="Comune", valore=f"{c.get('nome') or '—'}" + (f" ({c['provincia']})" if c.get("provincia") else "")
                   + (f", {c['regione']}" if c.get("regione") else "") + (f" – ISTAT {c['istat']}" if c.get("istat") else "")),
            R.Voce(chiave="Superficie del terreno", valore=_m2(sup)),
            R.Voce(chiave="Potenza di riferimento", valore=_kw(esito["potenza_kwp"])),
            R.Voce(chiave="Tipo di impianto", valore="agrivoltaico" if esito.get("agrivoltaico") else "a terra"),
            R.Voce(chiave="Comunità energetica (CER)", valore="sì" if esito.get("cer") else "no"),
            R.Voce(chiave="Lettura dei vincoli", valore=LETTURE_TESTO.get(lettura, lettura))]
    if esito.get("cer") and esito.get("area_gse"):
        voci.append(R.Voce(chiave="Area convenzionale GSE (codice)", valore=f"{esito['area_gse']} – {esito.get('nota_area_gse', '')}"))
    if esito.get("cer") and esito.get("consumo"):
        c = esito["consumo"]
        voci.append(R.Voce(chiave="Punto di consumo", valore=f"{c.get('indirizzo') or '—'}: {c.get('testo') or '—'}"))
    voci.append(R.Voce(chiave="Giudizio sintetico", valore=esito["giudizio"].upper()))
    altra = next((l for l in LETTURE if l != lettura), None)
    gl = (esito.get("giudizi") or {}).get(altra) if altra else None
    if gl:
        voci.append(R.Voce(chiave=f"Giudizio con la lettura «{altra}»", valore=gl["giudizio"]))
    cart = cartellini(esito)
    blocchi: list = ([R.Immagine(formato="png", dati=base64.b64encode(cart).decode(), larghezza_cm=16,
                                 didascalia=f"Giudizio sintetico (lettura «{lettura}») e classe delle aree idonee.")] if cart else []) + \
        blocchi_scheda(esito, lettura) + [
                     R.ChiaveValore(voci=voci),
                     R.Avvertenza(testo=f"Giudizio sintetico: {esito['giudizio']}.",
                                  livello="attenzione" if esito["giudizio"] in ("critico", "non fattibile", "da verificare") else "info"),
                     R.Elenco(voci=[m[:1].upper() + m[1:] for m in esito.get("motivi") or []])]
    if mappa_:
        blocchi.append(R.Immagine(formato="png", dati=base64.b64encode(mappa_["png"]).decode(),
                                  didascalia=mappa_["didascalia"], larghezza_cm=16))
    blocchi.append(R.Paragrafo(testo="La relazione segue le tre domande dell'analisi vincolistica: 1. Si può fare? 2. Dove sono "
                                     "i vincoli? 3. Cosa c'è intorno? Dopo l'indice, una pagina riassume la risposta a "
                                     "ciascuna domanda; seguono i dettagli e, in fondo, quattro allegati: la nota sulla "
                                     "legislazione regionale, le verifiche non fatte automaticamente, la nota sulle licenze e "
                                     "il registro dei rischi."))
    sez.append(R.Sezione(titolo="Terreno e risultato", blocchi=blocchi))
    sez.append(R.Sezione(titolo="Indice", nuova_pagina=True, indice=True))
    sez.append(_riassunto(esito, lettura))
    sc = _scelte(esito, lettura)
    if sc:
        sez.append(sc)

    gruppi_sem = {g["gruppo"]: g for g in riassunto_gruppi(esito["esiti"], lettura)}
    dom = {d["id"]: d for d in (esito.get("domande") or DOMANDE)}

    # 1. Si può fare?
    i = esito.get("idoneita") or {}
    b: list = [R.Paragrafo(testo=f"Uso del suolo, aree idonee, divieto del FV a terra in area agricola e superficie utile nei "
                                 f"due scenari (FV a terra e agrivoltaico).")]
    cl_testo = i.get("classe_testo") or CLASSI.get(i.get("classe"), i.get("classe") or "—")
    if i.get("classe") == "idonea_da_confermare" or i.get("condizionale"):
        b.append(R.Avvertenza(livello="attenzione", testo=f"Classe «{cl_testo}»: il criterio è soddisfatto secondo i dati "
                              "disponibili, ma la fonte non è ufficiale (per esempio OpenStreetMap) o dipende dal piano "
                              "comunale: gli effetti dell'area idonea valgono solo se confermati."))
    v = [R.Voce(chiave="Regime", valore={"cer": "CER (potenza sotto 1 MWp)", "aree_idonee": "aree idonee",
                                         "ordinario": "ordinario"}.get(i.get("regime"), i.get("regime") or "—")),
         R.Voce(chiave="Classe", valore=cl_testo + (f" – {CLASSI[i['classe']]}" if i.get("classe_testo") and i.get("classe") in CLASSI else "")),
         R.Voce(chiave="Procedura indicativa", valore=i.get("procedura") or "—")]
    agr = i.get("agricolo") or {}
    if agr.get("nota"):
        v.append(R.Voce(chiave="Zona agricola", valore=agr["nota"]))
    b.append(R.ChiaveValore(voci=v))
    if i.get("motivi"):
        b.append(R.Elenco(voci=[str(m)[:1].upper() + str(m)[1:] for m in i["motivi"]]))
    if i.get("effetti"):
        b.append(R.Paragrafo(testo="Effetti: " + "; ".join(str(x) for x in i["effetti"][:10]) + "."))
    if i.get("dichiarazione"):
        b.append(R.Paragrafo(testo=str(i["dichiarazione"])[:1500]))
    if i.get("criteri"):
        b.append(R.Tabella(titolo="Criteri delle aree idonee", intestazioni=["Criterio", "Testo", "Soddisfatto", "Misura"],
                           righe=[[x.get("codice", ""), (x.get("testo") or "")[:300], x.get("soddisfatto"), x.get("misura") or ""]
                                  for x in i["criteri"][:60]]))
    if i.get("avvertenze"):
        b.append(R.Paragrafo(testo="Avvertenze sulle aree idonee: " + "; ".join(str(a) for a in i["avvertenze"][:10]) + "."))
    elif i.get("nota") and not i.get("motivi"):
        b.append(R.Paragrafo(testo=i["nota"]))
    if esito.get("cer"):
        b.append(R.Avvertenza(livello="info", testo="Con la CER (potenza sotto 1 MWp) la classificazione delle aree idonee è sempre "
                              "valutata e in evidenza; per la CER l'area idonea non serve per la deroga al divieto agricolo"
                              + (f"; area convenzionale del GSE del terreno: codice {esito['area_gse']} ({NOTA_GSE_TESTO})."
                                 if esito.get("area_gse") else ".")))
    b += _tabella_gruppi(esito, dom.get("si_puo_fare", {}).get("gruppi", ("suolo", "idonee")), gruppi_sem, NOMI_GRUPPI)
    # area utile: due letture x due scenari
    aree = esito.get("aree") or {}
    righe = []
    for l in LETTURE:
        for sc in SCENARI:
            x = (aree.get(l) or {}).get(sc)
            if not x:
                continue
            righe.append([f"{l}{' (scelta)' if l == lettura else ''}", NOMI_SCENARI[sc], round(x["vincoli_m2"]), round(x["margine_m2"]),
                          round(x["scartata_m2"]), round(x["utile_m2"]), round(x["condizionata_m2"]),
                          round(float(x["potenza_kwp"]) / 1000, 2)])
    if righe:
        b.append(R.Tabella(titolo="Area utile nelle due letture e nei due scenari",
                           intestazioni=["Lettura", "Scenario", "Esclusa dai vincoli m²", "Margine m²", "Pezzi scartati m²",
                                         "Utile m²", "di cui condizionata m²", "Potenza MWp"],
                           righe=righe, decimali=[None, None, 0, 0, 0, 0, 0, 2]))
    ha = {sc: float(((aree.get(lettura) or {}).get(sc) or {}).get("ha_mwp") or HA[sc]) for sc in HA}
    pm = " / ".join(f"{numero(((aree.get(lettura) or {}).get(sc) or {}).get('pezzo_min_m2', esito.get('pezzo_min_m2', 0)))} m² "
                    f"{NOMI_SCENARI[sc]}" for sc in SCENARI)
    regola = f" ({esito['pezzo_min_regola']})" if esito.get("pezzo_min_automatico") and esito.get("pezzo_min_regola") else ""
    b.append(R.Paragrafo(testo=f"Margine dai confini {numero(esito.get('margine_m', 5))} m; pezzo minimo utile {pm}{regola} "
                               f"(i pezzi più piccoli non si usano); la parte esclusa è disegnata come un unico retino, senza "
                               f"distinguere gli strati; superficie "
                               f"specifica {numero(ha['terra'], 1)} ha/MWp a terra, {numero(ha['agrivoltaico'], 1)} ha/MWp "
                               "agrivoltaico. Lettura «norma»: effetto dei vincoli secondo la legge; «prudente»: criterio "
                               "dell'analista (per esempio le aree dei vincoli paesaggistici escluse invece che condizionate). "
                               f"Nota: {esito.get('nota_superficie', '')}."))
    par = esito.get("parametri") or {}
    if par:
        b.append(R.Tabella(titolo="Parametri scelti (modificabili nella pagina)", intestazioni=["Parametro", "Valore"], righe=[
            ["Lettura dei vincoli", LETTURE_TESTO.get(lettura, lettura)],
            ["Margine dai confini", f"{numero(par.get('margine_m'))} m"],
            ["Pezzo minimo utile", f"{numero(par.get('pezzo_min_m2'))} m²" + (" (predefinito: " + str(esito.get("pezzo_min_regola") or "") + ")"
                                                                            if par.get("pezzo_min_automatico") else " (scelto dall'utente)")],
            ["Pendenza esclusa, lettura «norma»", f"oltre il {numero(par.get('pendenza_norma_pct'))} %"],
            ["Pendenza esclusa, lettura «prudente»", f"oltre il {numero(par.get('pendenza_prudente_pct'))} %"],
            ["SIN come aree idonee", "sì (art. 11-bis D.Lgs. 190/2024)" if par.get("sin_idonei", True)
             else "no: per scelta dell'utente un terreno in un SIN non è considerato area idonea"],
            ["Fascia delle strade senza classifica (DBTR)", f"{numero(par.get('fascia_strade_senza_classifica_m', 20))} m"
             + (" (predefinita, come le strade di tipo F)" if float(par.get("fascia_strade_senza_classifica_m", 20) or 0) == 20
                else " (scelta dell'utente)")],
            ["Fasce del cumulo", ", ".join(f"{numero(x, 1 if float(x) % 1 else 0)} km" for x in par.get("fasce_km") or [])],
            ["Scelte dell'analista", f"{len(esito.get('scelte_analista') or [])} strati con l'effetto cambiato (vedi «Scelte dell'analista»)"
             if esito.get("scelte_analista") else "nessuna: effetti della lettura scelta"]]))
    b += blocchi_pendenza(esito, lettura)
    tab = esito.get("particelle_tabella") or []
    if tab:
        b.append(R.Tabella(titolo=f"Per particella (lettura «{lettura}»)",
                           intestazioni=["Particella", "Superficie m²", "Esclusa m²", "Motivo dell'esclusione", "Condizionata m²",
                                         "Utile FV a terra m²", "Utile agrivoltaico m²"],
                           righe=[[_rif(p), round(p["superficie_m2"]), round(p["letture"][lettura]["esclusa_m2"]),
                                   "; ".join(p["letture"][lettura]["motivi"])[:300] or "—",
                                   round(p["letture"][lettura]["condizionata_m2"]), round(p["letture"][lettura]["utile_terra_m2"]),
                                   round(p["letture"][lettura]["utile_agrivoltaico_m2"])] for p in tab[:40]],
                           decimali=[None, 0, 0, None, 0, 0, 0]))
    ut = esito["utilizzabile_m2"]
    b.append(R.ChiaveValore(voci=[
        R.Voce(chiave=f"Superficie utile ({'agrivoltaico' if esito.get('agrivoltaico') else 'FV a terra'}, lettura «{lettura}»)",
               valore=f"{_m2(ut)}, {numero(100 * ut / sup if sup else 0)} % del terreno"),
        R.Voce(chiave="Potenza installabile", valore=_kw(esito["potenza_installabile_kwp"])),
        R.Voce(chiave="Superficie necessaria per la potenza di riferimento", valore=f"{numero(esito['superficie_necessaria_m2'])} m²"),
        R.Voce(chiave="Confronto", valore="la superficie utile basta" if esito.get("basta") else "la superficie utile non basta"),
        R.Voce(chiave="Area utile in GeoJSON", valore=_geojson_testo(esito, lettura))]))
    sez.append(R.Sezione(titolo="1. Si può fare?", blocchi=b, nuova_pagina=True))

    # 2. Dove sono i vincoli?
    b = [R.Paragrafo(testo="Per ogni strato: effetto sul progetto (esclude, condiziona, da verificare, informativo; tra parentesi "
                           "l'effetto nella lettura prudente, se diverso), esito sul terreno, quota del terreno coperta (con la "
                           "fascia di rispetto, se c'è), distanza minima e riferimento normativo. «Dato non ancora disponibile» "
                           "vuol dire che l'archivio non è ancora sul server: non va letto come «nessun vincolo». Le geometrie "
                           "degli strati con licenza chiusa non si mostrano: se ne danno solo le superfici e le distanze.")]
    b += _tabella_gruppi(esito, dom.get("vincoli", {}).get("gruppi", ("ambiente", "paesaggio", "beni_culturali", "rischi")),
                         gruppi_sem, NOMI_GRUPPI)
    if not esito.get("paesaggio_verificato", True):
        b.append(R.Avvertenza(livello="attenzione", testo=MOTIVO_PAESAGGIO[:1].upper() + MOTIVO_PAESAGGIO[1:] + "."))
    b += blocchi_misure(esito)
    if len(b) == 1:
        b.append(R.Paragrafo(testo="Nessuno strato di vincoli è ancora nel registro di questa installazione."))
    sez.append(R.Sezione(titolo="2. Dove sono i vincoli?", blocchi=b))

    # 3. Cosa c'è intorno?
    b = []
    cu = esito.get("cumulo") or {}
    if cu.get("fasce"):
        # D16: la tabella con dati TZ-SAM ha la sua nota di licenza sotto (l'asterisco del piè di pagina rimanda qui);
        # D18: MWp stimati dalla superficie
        nota_nc = (esito.get("licenze") or {}).get("nota_nc") or (
            "* I numeri degli impianti FV esistenti includono dati TZ-SAM di TransitionZero, con licenza CC BY-NC 4.0: "
            "quella parte si può riusare solo per scopi non commerciali." if cu.get("nota_nc") else "")
        b.append(R.Tabella(titolo="Impianti FV a terra già realizzati, per fascia di distanza dal terreno",
                           intestazioni=["Entro (km)", "Impianti", "di cui OSM", "di cui TZ-SAM", "Superficie (ha)",
                                         "MWp stimati dalla superficie"],
                           righe=[[f.get("km"), f.get("n"), f.get("n_osm"), f.get("n_tzsam"), f.get("ettari"), f.get("mwp")]
                                  for f in cu["fasce"]], decimali=[1, 0, 0, 0, 1, 2], nota=nota_nc or None))
    righe_a = [f"{a.get('sigla') or a.get('nome')}: {a.get('attribuzione') or ''}" + (f" – {a['nota']}" if a.get("nota") else "")
               + (f"; {a['modifiche']}" if a.get("modifiche") and a.get("disponibile") else "")
               + ("" if a.get("disponibile") else " (archivio non ancora sul server)") for a in cu.get("archivi") or []]
    if righe_a:
        b.append(R.Elenco(voci=righe_a))
    testo = (cu.get("metodo") or "Censimento degli impianti già realizzati attorno al terreno, per gli impatti cumulativi.") + \
        (" MWp degli impianti esistenti stimati dalla superficie (0,45, 0,65 o 0,50 MWp per ettaro secondo l'epoca).")
    if cu.get("doppioni"):
        testo += f" Impianti TZ-SAM già contati con OSM (doppioni tolti): {numero(cu['doppioni'])}."
    if cu.get("piu_vicino_m") is not None:
        testo += f" Impianto più vicino a {numero(cu['piu_vicino_m'] / 1000, 2)} km."
    if cu.get("nota"):
        testo += f" {cu['nota'][:1].upper() + cu['nota'][1:]}."
    b.append(R.Paragrafo(testo=testo))
    ipc = (cu.get("indici") or {}).get("ipc_puglia") or {}
    if ipc.get("applicabile") and ipc.get("valore") is not None:      # regola pugliese: solo per i terreni in Puglia
        b.append(R.Paragrafo(testo=(
            f"Indice di pressione cumulativa (IPC, Criterio A della D.G.R. Puglia 2122/2012 e D.D. 162/2014), indicativo: "
            f"{numero(ipc['valore'], 2)} senza l'impianto in progetto, {numero(ipc.get('valore_con_progetto'), 2)} con l'impianto "
            f"(soglia {numero(ipc.get('soglia'))}; raggio dell'area di valutazione {numero(float(ipc.get('r_ava_m') or 0) / 1000, 2)} km)"
            + (": oltre la soglia, possibile criticità" if ipc.get("supera") or ipc.get("supera_con_progetto") else "")
            + f". {ipc.get('nota') or ''}.")))
    b += blocchi_gem(esito.get("impianti_fer"))
    b += blocchi_concorrenza(esito.get("concorrenza"))
    re_ = esito.get("rete") or {}
    cp = re_.get("piu_vicina") or ((re_.get("cabine") or [None])[0])
    if cp:
        b.append(R.ChiaveValore(voci=[
            R.Voce(chiave="Cabina primaria più vicina", valore=f"{cp.get('nome') or cp.get('codice_cp') or '—'}"
                   + (f" ({cp['gestore']})" if cp.get("gestore") else "")),
            R.Voce(chiave="Distanza dal terreno", valore=f"{numero(float(cp.get('distanza_m') or 0) / 1000, 2)} km in linea d'aria"),
            R.Voce(chiave="Saturazione", valore=cp.get("livello") or "senza dato"),
            R.Voce(chiave="Area convenzionale GSE (solo codice)", valore=cp.get("area_gse") or "—")]))
        if len(re_.get("cabine") or []) > 1:
            b.append(R.Tabella(titolo="Altre cabine primarie vicine",
                               intestazioni=["Cabina", "Codice cabina", "Area GSE (codice)", "Gestore", "Distanza (km)", "Saturazione"],
                               righe=[[x.get("nome") or "—", x.get("codice_cp") or "—", x.get("area_gse") or "—", x.get("gestore") or "—",
                                       round(float(x.get("distanza_m") or 0) / 1000, 2), x.get("livello") or "senza dato"]
                                      for x in re_["cabine"][1:]], decimali=[None, None, None, None, 2, None]))
        cc = re_.get("criticita_comune")
        if cc:
            b.append(R.Paragrafo(testo=f"Criticità del comune (classificazione di EuGEnio sui dati di e-distribuzione): livello {cc.get('livello') or 'senza dato'}"
                                       + (f", dato del {cc['data']}" if cc.get("data") else "") + "."))
        b.append(R.Paragrafo(testo="Distanza in linea d'aria dal bordo del terreno alla cabina. L'area convenzionale del GSE è "
                                   f"riportata solo col suo codice ({NOTA_GSE_TESTO}); la connessione si verifica col preventivo "
                                   "del gestore di rete."))
    else:
        b.append(R.Paragrafo(testo=re_.get("nota") or "Dati della rete elettrica non disponibili."))
    b += blocchi_rete_rtn(esito.get("rete_rtn"))
    b += _tabella_gruppi(esito, [g for g in dom.get("intorno", {}).get("gruppi", ("cumulo", "rete", "sole"))], gruppi_sem, NOMI_GRUPPI)
    b += blocchi_producibilita(esito)
    sez.append(R.Sezione(titolo="3. Cosa c'è intorno?", blocchi=b))

    # avvertenza (le verifiche non fatte sono nell'Allegato 2, D9)
    sez.append(R.Sezione(titolo="Avvertenza", blocchi=[
        R.Avvertenza(testo=esito.get("avvertenza") or AVVERTENZA_TESTO)] + ([
        R.Avvertenza(livello="info", testo=(esito.get("licenze") or {}).get("nota_nc") or "* I numeri degli impianti FV "
                     "esistenti includono dati TZ-SAM di TransitionZero (CC BY-NC 4.0, uso non commerciale).")]
        if (esito.get("cumulo") or {}).get("nota_nc") else []) + ([
        R.Avvertenza(livello="attenzione", testo=(esito.get("licenze") or {}).get("testo") or "")]
        if licenza_relazione(esito) == "CC BY-SA 4.0" else []) + [
        R.Paragrafo(testo=f"Analisi EuGEnio versione {esito.get('versione', '')}; strati e regole come nel registro della fase 18 "
                          "(codice aperto su github.com/statocritico/eugenio).")]))
    if confronto:
        sez.append(_confronto(esito, confronto, lettura))
    # D9 (decisione di Paolo, 02/12/2026): la relazione termina sempre con i tre allegati
    sez += sezioni_allegati(esito)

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
    nc = bool((esito.get("cumulo") or {}).get("nota_nc"))
    lic = licenza_relazione(esito)
    sa = lic == "CC BY-SA 4.0"
    fonti.append(R.Fonte(testo="Elaborazione: EuGEnio – eugenio.statocritico.it (dati elaborati "
                               + (f"{lic}: strati CC BY-SA 4.0 trovano vincoli sul terreno o vicino" if sa else lic)
                               + ("; * i numeri degli impianti esistenti includono dati TZ-SAM, CC BY-NC 4.0, uso non "
                                  "commerciale" if nc else "") + ")",
                         url=R.SITO))
    ps = esito.get("particelle") or []
    return R.Documento(titolo="Valutazione vincoli per fotovoltaico a terra", licenza=lic, asterisco_licenza=nc,
                       sottotitolo=f"Relazione di fattibilità preliminare – {_terreno_testo(esito)}"[:300],
                       nome_file=(f"vincoli_fv_{ps[0]['riferimento']}" if ps else "vincoli_fv_terreno")[:100],
                       sezioni=sez, fonti=fonti[:100])


# ---------------------------------------------------------------------------------------------- 10/12/2026: scheda, pendenza,
# producibilità (richiesta di Paolo)
def _esadecimale(rgb: tuple) -> str:
    return "#%02x%02x%02x" % tuple(rgb)


def scheda(esito: dict, lettura: str) -> list[dict]:
    """Righe della scheda riassuntiva (dalla risposta dell'analisi o ricalcolate, per le risposte di versioni precedenti)."""
    sc = (esito.get("scheda") or {}).get(lettura)
    if sc:
        return sc
    try:
        from fv_vincoli.analisi import scheda_riassuntiva
        return scheda_riassuntiva(esito, lettura)
    except Exception:   # noqa: BLE001 - pacchetto della fase 18 più vecchio
        log.exception("fv_vincoli: scheda riassuntiva non composta")
        return []


def blocchi_scheda(esito: dict, lettura: str) -> list:
    """Scheda riassuntiva in prima pagina: una riga per tema con l'esito (classi e colori delle aree idonee, V4) e una frase
    breve. Riassume il giudizio sintetico, non lo sostituisce."""
    righe = scheda(esito, lettura)
    if not righe:
        return []
    return [R.Tabella(titolo=f"Scheda riassuntiva per tema (lettura «{lettura}»)", intestazioni=["Tema", "Esito", "In breve"],
                      righe=[[r["tema"], r["classe_testo"], r["frase"]] for r in righe],
                      colori=[_esadecimale(COLORI_CLASSI.get(r["classe"], (97, 97, 97))) for r in righe],
                      colonna_colore=1, larghezze=[27, 16, 57],
                      nota="Esiti: idonea (nessun elemento negli strati disponibili), idonea da confermare (dati in "
                           "parte mancanti), da verificare (condizioni, autorizzazioni o verifiche), non idonea (esclude "
                           "almeno metà del terreno o lo vieta), ordinaria (solo informazione). La scheda riassume gli "
                           "esiti e il giudizio sintetico qui sotto, non li sostituisce; i dettagli sono nelle sezioni 1–3 "
                           "e nell'Allegato 4 (registro dei rischi).")]


def blocchi_pendenza(esito: dict, lettura: str) -> list:
    """Quota, pendenza media e superficie per fasce di pendenza, con la parte oltre la soglia della lettura in evidenza."""
    p = esito.get("pendenza") or {}
    if not p:
        return []
    if not p.get("disponibile"):
        return [R.Paragrafo(testo=f"Pendenza del terreno: {p.get('nota') or 'quote del DTM non disponibili'}.")]
    sl = p.get("soglia_lettura_pct")
    righe, colori = [], []
    for f in p.get("fasce") or []:
        oltre = bool(f.get("oltre_lettura"))
        righe.append([f["etichetta"], round(100 * float(f.get("quota") or 0), 1), float(f.get("ettari") or 0),
                      round(float(f.get("area_m2") or 0)), "oltre la soglia: tolta dall'area utile" if oltre else ""])
        colori.append(_esadecimale(COLORI_CLASSI["non_idonea"]) if oltre else None)
    b: list = [R.ChiaveValore(titolo="Pendenza del terreno", voci=[
        R.Voce(chiave="Quota media", valore=f"{numero(p.get('quota_media_m'))} m (da {numero(p.get('quota_min_m'))} a "
                                            f"{numero(p.get('quota_max_m'))} m)"),
        R.Voce(chiave="Pendenza media", valore=f"{numero(p.get('pendenza_media_pct'), 1)} % (90° percentile "
                                               f"{numero(p.get('pendenza_p90_pct'), 1)} %)"),
        R.Voce(chiave=f"Oltre la soglia della lettura «{lettura}» ({numero(sl)} %)",
               valore=f"{numero(100 * float(p.get('oltre_lettura_quota') or 0), 1)} % del terreno, "
                      f"{numero(float(p.get('oltre_lettura_m2') or 0) / 10000, 2)} ha")]),
        R.Tabella(titolo="Superficie per fasce di pendenza", intestazioni=["Pendenza", "Quota del terreno %", "Ettari", "m²",
                                                                           f"Soglia «{lettura}» ({numero(sl)} %)"],
                  righe=righe, decimali=[None, 1, 2, 0, None], colori=colori, colonna_colore=0,
                  nota=f"In rosso le fasce oltre la soglia della lettura «{lettura}» (soglie modificabili nella pagina: "
                       f"«norma» {numero(p.get('soglia_norma_pct'))} %, «prudente» {numero(p.get('soglia_prudente_pct'))} %). "
                       f"{p.get('nota') or ''} Quote: {p.get('attribuzione') or ''}.")]
    return b


def blocchi_producibilita(esito: dict) -> list:
    """Producibilità stimata alla potenza di riferimento (MWh/anno e kWh/kWp), con ipotesi, fonte e la nota «stima
    indicativa». Solo energia: nessun prezzo né dato di mercato."""
    so = esito.get("sole") or {}
    voci = [R.Voce(chiave="Producibilità specifica", valore=f"{numero(so.get('kwh_kwp'))} kWh/kWp all'anno" if so.get("kwh_kwp") else "—")]
    if so.get("energia_mwh_riferimento") is not None:
        voci.append(R.Voce(chiave=f"Energia con la potenza di riferimento ({_kw(esito.get('potenza_kwp'))})",
                           valore=f"{numero(so['energia_mwh_riferimento'], 1)} MWh all'anno"))
        voci.append(R.Voce(chiave=f"Energia con la potenza installabile ({_kw(esito.get('potenza_installabile_kwp'))})",
                           valore=f"{numero(so['energia_mwh_installabile'], 1)} MWh all'anno"))
    if so.get("inclinazione") is not None:
        voci.append(R.Voce(chiave="Moduli", valore=f"fissi, inclinati di {numero(so['inclinazione'])}° "
                                                   + ("verso sud" if so.get("orientamento") in (None, 180, 180.0)
                                                      else f"con orientamento {numero(so['orientamento'])}° da nord")))
    if so.get("perdite_pct") is not None:
        voci.append(R.Voce(chiave="Perdite di sistema", valore=f"{numero(so['perdite_pct'])} %"))
    if so.get("anni") and all(so["anni"]):
        voci.append(R.Voce(chiave="Anni del clima", valore=f"{so['anni'][0]}–{so['anni'][1]}"
                                                           + (f" ({so['n_anni']} anni)" if so.get("n_anni") else "")))
    if so.get("ghi_kwh_m2"):
        voci.append(R.Voce(chiave="Radiazione globale orizzontale", valore=f"{numero(so['ghi_kwh_m2'])} kWh/m² all'anno"
                           + (f"; sul piano dei moduli {numero(so['irradiazione_piano_kwh_m2'])} kWh/m²"
                              if so.get("irradiazione_piano_kwh_m2") else "")))
    voci.append(R.Voce(chiave="Metodo", valore=so.get("metodo") or "—"))
    if so.get("fonte"):
        voci.append(R.Voce(chiave="Fonte", valore=so["fonte"]))
    return [R.ChiaveValore(titolo="Producibilità stimata", voci=voci),
            R.Avvertenza(livello="info", testo=so.get("nota") or "Stima indicativa, non sostituisce un calcolo di producibilità.")]


# ---------------------------------------------------------------------------------------------- allegati (D9)
def _allegati_esito(esito: dict) -> dict | None:
    a = esito.get("allegati")
    if isinstance(a, dict) and a.get("legislazione"):
        if not a.get("rischi"):                    # allegati di una versione precedente: registro dei rischi calcolato qui
            try:
                from fv_vincoli.allegati import registro_rischi
                a = {**a, "rischi": registro_rischi({**esito, "allegati": a})}
            except Exception:   # noqa: BLE001
                log.exception("fv_vincoli: registro dei rischi non composto")
        return a
    try:
        from fv_vincoli.allegati import allegati
        return allegati(esito)
    except Exception:   # noqa: BLE001 - pacchetto della fase 18 più vecchio
        log.exception("fv_vincoli: allegati della relazione non composti")
        return None


def _riga_norma(a: dict) -> list[str]:
    sc = a.get("scadenza") or {}
    scad = " – ".join(x for x in (sc.get("data"), sc.get("cosa")) if x) or "–"
    if sc.get("fonte") and scad != "–":
        scad += f" (fonte: {sc['fonte']})"
    ver = a.get("verificato") or "da confermare"
    link = a.get("url") or a.get("url_copia") or ""
    return [a.get("estremi", ""), a.get("stato", ""), scad, f"{link} (verificato: {ver})" if link else f"verificato: {ver}"]


def blocchi_norme(n: dict | None) -> list:
    """Allegato 1, dal 18/12/2026: estremi degli atti della regione e nazionali dal registro normativo (norme.toml),
    senza interpretazioni; nulla se il registro non c'è (allegati di una versione precedente)."""
    if not n:
        return []
    out = []
    righe = [_riga_norma(a) for a in n.get("atti") or []]
    if righe:
        out.append(R.Tabella(titolo=f"Atti regionali: estremi, stato e prossima scadenza (registro al {n.get('verificato') or '–'})",
                             intestazioni=["Atto", "Stato", "Prossima scadenza", "Testo ufficiale"], righe=righe))
    elif n.get("senza_atto"):
        s = n["senza_atto"]
        out.append(R.Paragrafo(testo=f"Registro degli atti: {s.get('nota', '')} (verificato il {s.get('verificato', '')})."))
    naz = [_riga_norma(a) for a in n.get("nazionali") or []]
    if naz:
        out.append(R.Tabella(titolo="Atti nazionali: estremi e stato", intestazioni=["Atto", "Stato", "Prossima scadenza", "Testo ufficiale"],
                             righe=naz))
    return out


def _collegamenti(cs: list) -> list[str]:
    return [f"{c.get('testo')}: {c.get('url')}" for c in cs or [] if str(c.get("url") or "").startswith("http")]


def sezioni_allegati(esito: dict) -> list[R.Sezione]:
    """Allegato 1 (legislazione regionale), 2 (verifiche non fatte automaticamente) e 3 (licenze), ognuno su una pagina
    nuova (decisione di Paolo, 02/12/2026, D9), e dal 10/12/2026 Allegato 4 (registro dei rischi). Testi da
    fv_vincoli/allegati.toml, voci dall'esito concreto."""
    a = _allegati_esito(esito)
    if not a:
        return []
    out = []
    # Allegato 1
    g = a["legislazione"]
    reg = g.get("regione") or "non riconosciuta"
    b: list = [R.Paragrafo(testo=f"Regione del terreno: {reg}. " + (
        f"Testi verificati il {g['verificata']}" if g.get("verificata") else "Testo generico") +
        (f"; fonti: {g['affidabilita']}." if g.get("affidabilita") else ".") +
        " È una sintesi in parole semplici, non un parere legale: le norme vanno lette nel testo ufficiale.")]
    if not g.get("specifica"):
        b.append(R.Avvertenza(livello="attenzione", testo="Per questa regione EuGEnio non ha ancora un testo specifico: "
                              "qui sotto il testo generico; legge regionale, piano paesaggistico e piani di bacino vanno "
                              "verificati presso la Regione."))
    elif not g.get("modulo"):
        # dal 02/12/2026 piano paesaggistico e Autorità di bacino sono verificati sulle fonti ufficiali
        # (ricerche/REGIONI_ALLEGATO1.md): l'avvertenza dice solo che cosa resta da confermare
        b.append(R.Avvertenza(livello="info", testo=f"EuGEnio non ha ancora strati regionali per {reg}: usa i dati nazionali. "
                              "Piano paesaggistico e piani di bacino sono descritti dalle fonti ufficiali lette alla data "
                              "indicata, ma EuGEnio non ne legge la cartografia e le prescrizioni."
                              + (f" Da verificare presso la Regione: {g['ancora_da_verificare']}."
                                 if g.get("ancora_da_verificare") else "")))
    if g.get("modulo") and g.get("ancora_da_verificare"):
        b.append(R.Avvertenza(livello="info", testo=f"Da verificare presso la Regione: {g['ancora_da_verificare']}."))
    b.append(R.ChiaveValore(titolo=f"{reg}: leggi e piani", voci=[R.Voce(chiave=v["tema"], valore=v["testo"]) for v in g["voci"]]))
    if g.get("note"):
        b.append(R.Elenco(voci=list(g["note"])))
    b.extend(blocchi_norme(g.get("norme")))
    if g.get("cartografie"):
        righe = []
        for c in g["cartografie"]:
            gruppi: dict[str, list] = {}
            for x in c["strati"]:                    # strati che trovano qualcosa, per dettaglio del registro
                if x.get("trovato", True):
                    gruppi.setdefault(x.get("dettaglio") or "", []).append(x["nome"])
            altri = sum(1 for x in c["strati"] if not x.get("trovato", True))
            nomi = " · ".join((f"{k}: " if k else "") + ", ".join(v) for k, v in gruppi.items())
            if altri:
                nomi += (" · " if nomi else "") + f"{altri} {'strato letto' if altri == 1 else 'strati letti'} senza trovare nulla"
            spieg = c["spiegazione"] + (f" Qui: {'; '.join(c['regole'])}." if c.get("regole") else "")
            righe.append([c["classe"], spieg, nomi])
        b.append(R.Tabella(titolo="Valore legale delle cartografie usate in questa analisi",
                           intestazioni=["Valore", "Che cosa vuol dire", "Strati che trovano qualcosa sul terreno o vicino"], righe=righe))
    coll = _collegamenti(g.get("collegamenti"))
    if coll:
        b.append(R.Paragrafo(testo="Dove leggere i testi:"))
        b.append(R.Elenco(voci=coll))
    n = g.get("nazionale") or {}
    if n.get("paragrafi"):
        b.append(R.Paragrafo(testo=f"{n.get('titolo') or 'Quadro nazionale'} – in breve"
                                   + (f" (verificato il {n['verificata']})" if n.get("verificata") else "") + "."))
        b.append(R.Elenco(voci=list(n["paragrafi"])))
        coll = _collegamenti(n.get("collegamenti"))
        if coll:
            b.append(R.Elenco(voci=coll))
    out.append(R.Sezione(titolo=g["titolo"], blocchi=b, nuova_pagina=True))
    # Allegato 2
    v = a["verifiche"]
    b = [R.Paragrafo(testo=v.get("introduzione") or "")]
    if v.get("uffici"):
        # per ufficio o ente da interpellare (decisione di Paolo, 02/12/2026, risposta B): circa metà dello spazio; il
        # dettaglio voce per voce resta nella pagina e nel CSV
        from fv_vincoli.allegati import righe_uffici
        n = len(v.get("voci") or [])
        b.append(R.Paragrafo(testo=f"Le {n} verifiche sono raggruppate per ufficio o ente da interpellare. Il dettaglio "
                                   "voce per voce (motivo completo, fonte e indirizzo del dato) è nella pagina e nel CSV "
                                   "«Allegato 2 – Verifiche non fatte automaticamente»."))
        b.append(R.Tabella(intestazioni=["A chi chiedere", "Che cosa e perché", "Cosa chiedere"], righe=righe_uffici(a),
                           larghezze=[22, 44, 34]))
    else:                                            # allegati di una versione precedente: per categoria
        for c in v.get("categorie") or []:
            righe = [[x["voce"], x["motivo"] + (f" (decisione {x['rif']})" if x.get("rif") and x["rif"] not in x["motivo"] else ""),
                      x["chi"]] for x in v["voci"] if x["categoria"] == c["id"]]
            b.append(R.Tabella(titolo=c["nome"], intestazioni=["Verifica", "Perché", "A chi chiedere"], righe=righe))
    if v.get("in_ogni_caso"):
        b.append(R.Paragrafo(testo="Restano da verificare in ogni caso:"))
        b.append(R.Elenco(voci=list(v["in_ogni_caso"])))
    out.append(R.Sezione(titolo=v["titolo"], blocchi=b, nuova_pagina=True))
    # Allegato 3
    l_ = a["licenze"]
    b = [R.Paragrafo(testo=l_.get("introduzione") or ""),
         R.Avvertenza(livello="attenzione" if l_.get("licenza") == "CC BY-SA 4.0" else "info",
                      testo=f"Licenza di questa relazione: {l_.get('licenza')}{'*' if l_.get('asterisco') else ''}. "
                            + (l_.get("testo_licenza") or ""))]
    t = l_.get("titoli") or {}
    if l_.get("mostrati"):
        b.append(R.Paragrafo(testo=(t.get("mostrati") or "Dati mostrati") + ":"))     # elenco: si spezza fra le pagine
        b.append(R.Elenco(voci=[f"{m['licenza']}: {f}" for m in l_["mostrati"] for f in m["fonti"]][:400]))
    if l_.get("aggregati"):
        b.append(R.Tabella(titolo=t.get("aggregati") or "Solo numeri aggregati", intestazioni=["Dato", "Licenza", "Perché solo numeri"],
                           righe=[[x["nome"], x["licenza"], x["motivo"]] for x in l_["aggregati"]]))
    else:
        b.append(R.Paragrafo(testo=(t.get("aggregati") or "Solo numeri aggregati") + ": nessuno in questa analisi."))
    if l_.get("non_mostrati"):
        b.append(R.Tabella(titolo=t.get("non_mostrati") or "Usati nei calcoli, mai mostrati",
                           intestazioni=["Strato", "Licenza", "Perché non si mostra", "Esito sul terreno"],
                           righe=[[x["nome"], x["licenza"], x["motivo"], ESITI.get(x.get("esito"), x.get("esito") or "—")]
                                  for x in l_["non_mostrati"]]))
    else:
        b.append(R.Paragrafo(testo=(t.get("non_mostrati") or "Usati nei calcoli, mai mostrati") + ": nessuno in questa analisi."))
    if l_.get("note"):
        b.append(R.Elenco(voci=list(l_["note"])))
    out.append(R.Sezione(titolo=l_["titolo"], blocchi=b, nuova_pagina=True))
    # Allegato 4 (10/12/2026, richiesta di Paolo): registro dei rischi, nella lettura della relazione
    rr = a.get("rischi")
    if rr:
        out.append(sezione_registro(rr, esito.get("lettura") or rr.get("lettura")))
    return out


def sezione_registro(rr: dict, lettura: str | None) -> R.Sezione:
    """Allegato 4 – Registro dei rischi: una riga per elemento che esclude, condiziona o è da verificare, con la condizione
    per procedere e l'ufficio da interpellare (gli stessi dell'Allegato 2)."""
    from fv_vincoli.allegati import righe_registro
    righe = righe_registro({"rischi": rr}, lettura)
    rs = ((rr.get("letture") or {}).get(lettura) if lettura else None) or rr.get("righe") or []
    b: list = [R.Paragrafo(testo=(rr.get("introduzione") or "") + (f" Lettura dei vincoli: «{lettura}»." if lettura else ""))]
    if not righe:
        b.append(R.Paragrafo(testo=rr.get("nessuno") or "Nessun elemento da registrare."))
        return R.Sezione(titolo=rr.get("titolo") or "Allegato 4 – Registro dei rischi", blocchi=b, nuova_pagina=True)
    conta = {}
    for r in rs:
        conta[r["effetto_testo"]] = conta.get(r["effetto_testo"], 0) + 1
    b.append(R.Paragrafo(testo=f"{len(righe)} {'elemento' if len(righe) == 1 else 'elementi'}: "
                               + ", ".join(f"{n} {k}" for k, n in conta.items()) + ". Righe ordinate per ufficio da "
                               "interpellare e, per ciascuno, dalla più grave."))
    colori = [_esadecimale(COLORI_CLASSI["non_idonea" if r["effetto"] == "esclude" else "da_verificare"]) for r in rs]
    b.append(R.Tabella(intestazioni=["Rischio", "Fonte (strato e licenza)", "Norma di riferimento", "Effetto",
                                     "Condizione per procedere", "Ufficio da interpellare"],
                       righe=righe, colori=colori if len(colori) == len(righe) else None, colonna_colore=3,
                       larghezze=[18, 15, 14, 12, 25, 16]))
    return R.Sezione(titolo=rr.get("titolo") or "Allegato 4 – Registro dei rischi", blocchi=b, nuova_pagina=True)


NOMI_VIA = {"in_corso": "in corso", "positivo": "favorevole (meno di 5 anni)", "preliminare": "solo fase preliminare",
            "scaduto": "favorevoli scadute (più di 5 anni)", "sconosciuto": "esito non noto"}


def _n_mw(x: dict | None) -> str:
    return f"{x.get('n', 0)} · {numero(x.get('mw') or 0, 1)}" if x else "—"


def blocchi_misure(esito: dict) -> list:
    """Misure da rispettare per gli strati che toccano il terreno e che nel registro hanno `misure` (04/12/2026, decisione
    di Paolo: le aree a pericolosità del PGRA III ciclo condizionano e la relazione elenca le misure temporanee di
    salvaguardia del Decreto SG AdBPo 4/2026). Un elenco per titolo, con gli strati a cui vale."""
    try:
        from fv_vincoli import registro
        reg = {s["id"]: s for s in registro()}
    except Exception:  # noqa: BLE001 - senza registro niente misure
        return []
    gruppi: dict[str, dict] = {}
    for e in esito.get("esiti") or []:
        s = reg.get(e.get("strato"))
        if not s or not s.get("misure") or e.get("esito") != "interferenza":
            continue
        g = gruppi.setdefault(s.get("misure_titolo") or "Misure da rispettare", {"voci": s["misure"], "strati": []})
        g["strati"].append(e.get("nome") or s["nome"])
    out = []
    for titolo, g in gruppi.items():
        out.append(R.Paragrafo(testo=f"{titolo}. Valgono per: " + "; ".join(f"«{x}»" for x in g["strati"]) + "."))
        out.append(R.Elenco(voci=list(g["voci"])))
    return out


def _nmw(x: dict | None) -> str:
    x = x or {}
    return f"{x['n']} · {numero(x.get('mw') or 0, 1)}" if x.get("n") else "—"


def blocchi_gem(g: dict | None) -> list:
    """Altri impianti da fonti rinnovabili di Global Energy Monitor (06/12/2026): eolico in esercizio e in progetto,
    idroelettrico, bioenergia e geotermia in esercizio, per fascia; i più vicini. Solo numeri e nomi (CC BY 4.0)."""
    if not g:
        return []
    b = [R.Paragrafo(testo="Altri impianti da fonti rinnovabili nei dintorni (Global Energy Monitor): parchi eolici, "
                           "centrali idroelettriche, a bioenergia e geotermiche, per gli impatti cumulativi tra fonti diverse.")]
    if not g.get("disponibile") or not g.get("fasce"):
        b.append(R.Paragrafo(testo=(g.get("nota") or "Archivio non ancora preparato sul server") + "."))
        return b
    righe = [[f.get("km"), _nmw(f["eolico"]["esercizio"]), _nmw(f["eolico"]["in_progetto"]),
              _nmw(f["idro"]["esercizio"]), _nmw(f["bio"]["esercizio"]), _nmw(f["geo"]["esercizio"])] for f in g["fasce"]]
    b.append(R.Tabella(titolo="Altri impianti da fonti rinnovabili per fascia di distanza dal terreno (numero · MW)",
                       intestazioni=["Entro (km)", "Eolico in esercizio", "Eolico in progetto", "Idroelettrico",
                                     "Bioenergia", "Geotermia"],
                       righe=righe, decimali=[1, None, None, None, None, None]))
    v = g.get("vicini") or []
    if v:
        b.append(R.Tabella(titolo="Impianti più vicini (Global Energy Monitor)",
                           intestazioni=["Impianto", "Fonte", "Stato", "MW", "Distanza (km)"],
                           righe=[[x.get("nome") or "—", x.get("fonte_nome") + (" in mare" if x.get("offshore") else ""),
                                   x.get("stato_nome") or "", x.get("mw"), float(x.get("distanza_m") or 0) / 1000]
                                  for x in v[:10]], decimali=[None, None, None, 1, 2]))
    testo = ("Metodo: " + (g.get("metodo") or "") + ". Potenze e stati come li pubblica GEM; «in progetto» = annunciato, "
             "in pre-costruzione o in costruzione.")
    if g.get("nota"):
        testo += f" {g['nota'][:1].upper() + g['nota'][1:]}."
    b.append(R.Paragrafo(testo=testo))
    b.append(R.Elenco(voci=[f"{f.get('testo')}" + (f" – licenza: {f['licenza']}" if f.get("licenza") and f["licenza"] not in
                                                    str(f.get("testo")) else "") for f in g.get("fonti") or []]))
    return b


def blocchi_concorrenza(c: dict | None) -> list:
    """«Concorrenza sulla rete» (tappa 4): progetti FV in iter nei comuni dentro le fasce, solo numeri aggregati. Totali
    lordi per stato, senza pesi (decisione di Paolo, 02/12/2026, D1); VIA favorevoli scadute ed esito non noto in colonne a
    parte, fuori dal totale (D2)."""
    b = [R.Paragrafo(testo="Concorrenza sulla rete: progetti FV in iter nei comuni vicini (chiedono la stessa rete nella "
                           "stessa zona).")]
    if not c or not c.get("disponibile") or not c.get("fasce"):
        b.append(R.Paragrafo(testo=(c or {}).get("nota") or "Progetti in iter non ancora disponibili su questo server."))
        return b
    pu = any(f.get("puglia") for f in c["fasce"])
    via = any(f.get("via") for f in c["fasce"])
    gm = any(f.get("gem") for f in c["fasce"])
    righe = []
    for f in c["fasce"]:
        v, e, p, g = f.get("via"), f.get("econnextion"), f.get("puglia"), f.get("gem")
        righe.append([f.get("km"), f.get("n_comuni"), f.get("stima_mw"), e["mw"] if e else None,
                      f"{v['n']} · {numero(v['mw'], 1)}" if v else "—"]
                     + ([f"{p['n']} · {numero(p['mw'], 1)}" if p else "—"] if pu else [])
                     + ([_nmw(g)] if gm else []))
    b.append(R.Tabella(titolo="Progetti FV in iter nei comuni dentro le fasce (MW, totali lordi)",
                       intestazioni=["Entro (km)", "Comuni", "MW in iter (massimo tra le fonti)", "Richieste a Terna (MW)",
                                     "Progetti in VIA (n · MW)"] + (["Puglia: autorizzati e in valutazione (n · MW)"] if pu else [])
                       + (["GEM: progetti da 20 MW in su (n · MW)"] if gm else []),
                       righe=righe, decimali=[1, 0, 1, 1, None] + ([None] if pu else []) + ([None] if gm else [])))
    if via:
        rv = []
        for f in c["fasce"]:
            v = f.get("via") or {}
            st = {x["stato"]: x for x in v.get("per_stato") or []}
            ap = {x["stato"]: x for x in v.get("a_parte") or []}
            rv.append([f.get("km")] + [_n_mw(st.get(k)) for k in ("preliminare", "in_corso", "positivo")]
                      + [_n_mw(ap.get(k)) for k in ("scaduto", "sconosciuto")])
        b.append(R.Tabella(titolo="Progetti in VIA per stato (numero · MW); le ultime due colonne sono fuori dal totale",
                           intestazioni=["Entro (km)", "Preliminare", "In corso", "Favorevole (meno di 5 anni)",
                                         "Favorevoli scadute (più di 5 anni)*", "Esito non noto*"],
                           righe=rv, decimali=[1, None, None, None, None, None]))
        b.append(R.Paragrafo(testo="* Fuori dal totale (decisione di Paolo, 02/12/2026): VIA favorevoli di più di 5 anni "
                                   "(art. 25 c. 5 D.Lgs. 152/2006: il provvedimento può essere scaduto o l'impianto già "
                                   "realizzato) e procedure concluse senza esito noto."))
    u = c["fasce"][-1]
    dett = []
    if u.get("via"):
        dett.append("VIA " + "; ".join(f"{NOMI_VIA.get(x['stato'], x['stato'])}: {x['n']} progetti, {numero(x['mw'], 1)} MW"
                                       for x in u["via"]["per_stato"]))
    if u.get("econnextion") and u["econnextion"].get("per_stato"):
        dett.append("richieste di connessione a Terna: " + ", ".join(f"{x['stato']} {numero(x['mw'], 1)} MW"
                                                                     for x in u["econnextion"]["per_stato"]))
    if u.get("puglia"):
        dett.append("anagrafe FER della Puglia: " + "; ".join(f"{x['nome']} {x['n']}, {numero(x['mw'], 1)} MW"
                                                             for x in u["puglia"]["per_categoria"]))
    if u.get("gem") and u["gem"].get("n"):
        dett.append("Global Energy Monitor (progetti da 20 MW in su, per distanza dal terreno): "
                    + "; ".join(f"{x['nome']} {x['n']}, {numero(x['mw'], 1)} MW" for x in u["gem"]["per_stato"] if x.get("n")))
    if dett:
        b.append(R.Paragrafo(testo=f"Entro {numero(u['km'], 1 if float(u['km']) % 1 else 0)} km, per stato dell'iter: "
                                   + " · ".join(dett) + "."))
    testo = "Metodo: " + (c.get("metodo") or "") + "."
    if c.get("doppioni_via"):
        testo += f" Progetti presenti in due portali VIA contati una volta: {c['doppioni_via']}."
    if c.get("nota"):
        testo += f" {c['nota'][:1].upper() + c['nota'][1:]}."
    testo += " Solo numeri elaborati: le licenze delle fonti non permettono di riportare i singoli progetti."
    b.append(R.Paragrafo(testo=testo))
    cp = c.get("cabina_primaria")
    if cp:
        b.append(R.Paragrafo(testo=f"Cabina primaria più vicina: {cp.get('nome') or cp.get('codice_cp') or '—'} a "
                                   f"{numero(float(cp.get('distanza_m') or 0) / 1000, 2)} km, saturazione "
                                   f"{cp.get('livello') or 'senza dato'}."))
    if c.get("archivi"):
        b.append(R.Elenco(voci=[f"{a.get('attribuzione') or a.get('nome')}"
                                + (f" ({a['edizione']})" if a.get("edizione") else "") + f" – licenza: {a.get('licenza') or 'non dichiarata'}"
                                for a in c["archivi"]]))
    return b


def _km(m) -> str:
    return "—" if m is None else f"{numero(float(m) / 1000, 2)} km"


def blocchi_rete_rtn(r: dict | None) -> list:
    """(18/12/2026, decisione di Paolo, opzione B) linea AT/AAT e stazione RTN più vicine, a qualunque distanza, con le
    due diciture fisse e l'attribuzione ODbL; niente cavidotto stimato. Solo informazione: gli effetti non cambiano."""
    r = r or {}
    if not r:
        return []
    if not r.get("disponibile"):
        return [R.Paragrafo(testo=f"Linea AT/AAT e stazione RTN più vicine: {r.get('nota') or 'dati non disponibili'}.")]
    b: list = [R.Paragrafo(testo="Rete di trasmissione nazionale (RTN): linea AT/AAT e stazione RTN più vicine al terreno.")]
    li, st = r.get("linea"), r.get("stazione")
    voci = [R.Voce(chiave="Linea AT/AAT più vicina",
                   valore=("non trovata" if not li else " ".join(x for x in (li.get("tipo_testo"), li.get("tensione")) if x)
                           + (f" «{li['nome']}»" if li.get("nome") else "") + f", gestore {li.get('gestore') or '—'}")),
            R.Voce(chiave="Distanza dalla linea", valore=f"{_km(li.get('distanza_m'))} in linea d'aria" if li else "—"),
            R.Voce(chiave="Stazione RTN più vicina",
                   valore=("non trovata" if not st else f"{st.get('nome') or '—'}"
                           + (f", {st['tensione']}" if st.get("tensione") else "") + f", gestore {st.get('gestore') or '—'}")),
            R.Voce(chiave="Distanza dalla stazione", valore=f"{_km(st.get('distanza_m'))} in linea d'aria" if st else "—")]
    b.append(R.ChiaveValore(voci=voci))
    testo = f"{r.get('nota_distanza')}. {r.get('nota_capacita')}."
    if r.get("nota"):
        testo += f" {r['nota'][:1].upper() + r['nota'][1:]}."
    testo += f" Posizioni: {r.get('attribuzione')}."
    b.append(R.Paragrafo(testo=testo))
    return b


def _geojson_testo(esito: dict, lettura: str) -> str:
    """Se e con che licenza l'area utile si scarica in GeoJSON dalla pagina (V3, tappa 5), per i due scenari."""
    from fv_vincoli.analisi import NOMI_SCENARI, SCENARI, licenza_area_utile
    parti = []
    for sc in SCENARI:
        a = ((esito.get("aree") or {}).get(lettura) or {}).get(sc) or {}
        parti.append(f"{NOMI_SCENARI[sc]}: " + (f"scaricabile dalla pagina ({licenza_area_utile(a, esito)})" if a.get("geometria")
                                                else f"non scaricabile ({a.get('motivo_non_scaricabile') or 'geometria non disponibile'})"))
    return "; ".join(parti)


def _rif(p: dict) -> str:
    if p.get("foglio"):
        return f"{p.get('comune') or ''}{' sez. ' + p['sezione'] if p.get('sezione') else ''} fg. {p['foglio']} part. {p.get('particella', '')}".strip()
    return p.get("riferimento") or "terreno"


HA = {"terra": 1.4, "agrivoltaico": 2.5}
LETTURE_TESTO = {"norma": "norma (effetto dei vincoli secondo la legge)",
                 "prudente": "prudente (criterio dell'analista: alcune aree condizionate sono escluse)"}


NOTA_GSE_TESTO = "area convenzionale proposta dalla mappa del GSE; verifica ufficiale: GSE"
AVVERTENZA_TESTO = ("Primo controllo indicativo, non sostituisce il certificato di destinazione urbanistica, la consultazione "
                    "degli strumenti di pianificazione e il parere degli enti.")


def pdf(esito: dict, mappa_: dict | None, confronto: list[dict] | None = None) -> bytes:
    return R.genera(documento(esito, mappa_, confronto), "pdf")


# (08/12/2026, Paolo: «permetti anche di scaricare la relazione in docx») solo per questa relazione, che il professionista
# completa e firma: stesso documento del PDF, renderer Word di report.py (spento per gli altri report dal 28/10/2026)
FORMATI = {f: R.FORMATI[f] for f in ("pdf", "docx")}


def file(esito: dict, mappa_: dict | None, confronto: list[dict] | None = None, formato: str = "pdf") -> bytes:
    return R.genera(documento(esito, mappa_, confronto), formato)
