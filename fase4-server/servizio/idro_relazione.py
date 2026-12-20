"""Relazione (PDF e Word) delle «Opportunità idroelettriche» (fase 19, 18/12/2026; modello: fv_vincoli_relazione.py).

Dalla risposta dello scouting (`idro.esegui`, rifatto sul server) e, se l'utente ne ha scelta una, dall'approfondimento
dell'alternativa (`idro.esegui_approfondimento`) si compone un `report.Documento`:
  * prima pagina: **scheda riassuntiva** (area, alternative per classe, migliore alternativa, sfruttamento, rete, economia se
    inserita) e avvertenza;
  * indice; area e parametri; tabella delle alternative con classe e motivi; indice di sfruttamento con la copertura;
  * per l'alternativa approfondita: profilo longitudinale (immagine), portate e curva di durata, deflusso ecologico mese per
    mese, energia e producibilità mensile, turbina, regime e iter, controlli;
  * registro dei rischi; economia (solo se inserita: «valori inseriti dall'utente» o «tariffa di riferimento FER X (DM
    18/06/2026), da verificare con il GSE»; mai prezzi GME);
  * Allegato A «Verifiche non fatte» per ufficio (Regione/Provincia, Autorità di distretto, Soprintendenza, Ente parco,
    Comune, gestore di rete) e Allegato B «Licenze e fonti».
Dell'area di una cabina primaria c'è solo il codice COD_AC (© GSE S.p.A. – CC BY-NC-SA 3.0 IT): il poligono non entra mai.
Numeri col punto delle migliaia (report.numero).
"""
from __future__ import annotations

import base64
import io
import logging
import re

from . import report as R

log = logging.getLogger(__name__)
FORMATI = {f: R.FORMATI[f] for f in ("pdf", "docx")}
MESI = ["gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"]
CLASSI_COLORI = {"idonea speditiva": "#2e7d32", "da verificare": "#a35f00", "non idonea": "#c62828"}
ESITI = {"ok": "ok", "segnala": "da verificare", "condiziona": "condiziona", "esclude": "esclude",
         "non_disponibile": "dato non disponibile"}
TIPI = {"A": "salto esistente", "B": "derivazione", "C": "canale", "D": "acquedotto", "E": "rifacimento", "F": "mulino"}
LETTURE = {"prudente": "prudente (criterio dell'analista, predefinita)", "norma": "norma (come dice la legge)"}
# Allegato A: verifiche che lo scouting non fa, raggruppate per ufficio (decisione del 18/12/2026)
VERIFICHE = [
    ("Regione o Provincia (concessione di derivazione)", [
        "domanda di concessione di derivazione d'acqua (R.D. 1775/1933) e domande concorrenti sullo stesso tratto",
        "derivazioni e prelievi in atto non censiti nelle fonti aperte (anche irrigui e idropotabili)",
        "deflusso ecologico prescritto per il corpo idrico (regola regionale ufficiale e fattori dell'atto di concessione)",
        "canoni demaniali e obblighi di rilascio"]),
    ("Autorità di bacino distrettuale (valutazione ERA)", [
        "valutazione ex ante della derivazione con il metodo ERA (Esclusione, Repulsione, Attrazione)",
        "stato ecologico e obiettivi del corpo idrico nel Piano di gestione vigente",
        "effetti cumulati con le altre derivazioni del bacino"]),
    ("Soprintendenza", [
        "autorizzazione paesaggistica (fascia di 150 m dei corsi d'acqua, art. 142 c. 1 lett. c D.Lgs. 42/2004, e altri vincoli)",
        "beni culturali: mulini, opifici e manufatti idraulici storici"]),
    ("Ente parco e Natura 2000", [
        "nulla osta dell'ente parco (L. 394/1991) se l'opera è in un'area protetta",
        "valutazione di incidenza (VINCA) per i siti Natura 2000"]),
    ("Comune", [
        "destinazione urbanistica delle aree di presa, condotta e centrale e titolo edilizio",
        "proprietà dei terreni, servitù di passaggio e accessi"]),
    ("Gestore della rete elettrica", [
        "preventivo di connessione (STMG) e capacità della cabina primaria",
        "tracciato dell'elettrodotto di connessione"]),
    ("Altre verifiche", [
        "misure di portata in sito (almeno un anno) e rilievo topografico del salto",
        "rischio idraulico, trasporto solido e accessibilità del cantiere",
        "consorzio di bonifica o gestore del servizio idrico per i salti su canali e acquedotti (tipi C e D)"]),
]


def numero(x, d: int = 0) -> str:
    try:
        return "—" if x is None or x == "" else R.numero(float(x), d)
    except (TypeError, ValueError):
        return str(x)


def _kw(x) -> str:
    return "—" if x is None else (f"{numero(float(x) / 1000, 2)} MW" if float(x) >= 1000 else f"{numero(x)} kW")


def _maiuscola(t: str) -> str:
    t = str(t or "")
    return t[:1].upper() + t[1:]


def nome_area(esito: dict) -> str:
    a = esito.get("area") or {}
    if a.get("tipo") == "comune":
        return f"comune di {a.get('nome') or '—'}" + (f" ({a['provincia']})" if a.get("provincia") else "")
    if a.get("tipo") == "cabina":
        return f"area convenzionale della cabina primaria {a.get('cod_ac') or '—'}"
    if a.get("tipo") == "fiume":
        return f"{a.get('nome') or 'tratto di fiume'} (fascia di {numero(a.get('fascia_m'))} m)"
    return a.get("nome") or "poligono disegnato"


def nome_file(esito: dict, formato: str = "pdf") -> str:
    a = esito.get("area") or {}
    base = a.get("istat") or a.get("cod_ac") or a.get("tipo") or "area"
    base = re.sub(r"[^A-Za-z0-9_-]+", "_", str(base))[:40]
    return f"idroelettrico_{base}.{formato}"


def motivi(a: dict) -> str:
    cs = [c for c in a.get("controlli") or [] if c.get("esito") not in (None, "ok")]
    return "; ".join(f"{c.get('id', '')} {ESITI.get(c.get('esito'), c.get('esito'))}: {c.get('motivo') or ''}".strip()
                     for c in cs)[:400] or "—"


def _per_classe(alt: list[dict]) -> dict:
    out: dict = {}
    for a in alt:
        out[a.get("classe") or "—"] = out.get(a.get("classe") or "—", 0) + 1
    return out


def migliore(alt: list[dict]) -> dict | None:
    buone = [a for a in alt if a.get("classe") != "non idonea"] or alt
    return max(buone, key=lambda a: (float(a.get("punteggio") or 0), float(a.get("energia_mwh") or 0)), default=None)


# ---------------------------------------------------------------------------------------------- approfondimento: forme
def profilo_punti(ap: dict | None) -> list[dict]:
    p = (ap or {}).get("profilo") or {}
    pts = p.get("punti") if isinstance(p, dict) else p
    out = []
    for x in pts or []:
        if isinstance(x, dict) and x.get("progressiva_m") is not None and (x.get("quota_m") is not None or x.get("quota_monotona_m") is not None):
            out.append(x)
    return out


def durata(ap: dict | None, alt: dict | None = None) -> tuple[list[float], list[float]]:
    """(giorni, portate) della curva di durata dall'approfondimento (lista di 37 valori o {giorni, portate})."""
    ap = ap or {}
    d = ap.get("durata") or ap.get("curva_durata")
    if d is None and isinstance(ap.get("portate"), dict):
        d = ap["portate"].get("durata")
    if d is None and alt:
        d = alt.get("durata")
    if isinstance(d, list) and d and isinstance(d[0], dict):        # forma del motore: [{giorni, q_naturale, …}]
        try:
            return [float(x["giorni"]) for x in d], [float(x.get("q_naturale") or 0) for x in d]
        except (KeyError, TypeError, ValueError):
            return [], []
    if isinstance(d, dict):
        g, q = d.get("giorni") or [], d.get("portate") or d.get("q") or []
        try:
            return [float(x) for x in g][:400], [float(x) for x in q][:400]
        except (TypeError, ValueError):
            return [], []
    if isinstance(d, list) and len(d) == 37:
        return [float(x) for x in list(range(10, 361, 10)) + [365]], [float(x) for x in d]
    return [], []


CAMPI_MESI = {"de": "de", "deflusso_ecologico": "de", "producibilita": "energia_mwh", "producibilita_mensile": "energia_mwh",
              "mensile_mwh": "energia_mwh", "mensili": "q_naturale", "q_mensili": "q_naturale"}


def mensile(ap: dict | None, *chiavi) -> list[float] | None:
    mesi = (ap or {}).get("mesi")
    if isinstance(mesi, list) and len(mesi) == 12 and isinstance(mesi[0], dict):    # forma del motore
        for k in chiavi:
            c = CAMPI_MESI.get(k)
            if c and any(m.get(c) is not None for m in mesi):
                return [None if m.get(c) is None else float(m[c]) for m in mesi]
    for k in chiavi:
        v = (ap or {}).get(k)
        if isinstance(v, dict):
            v = v.get("mensile") or v.get("mensile_mwh")
        if isinstance(v, list) and len(v) == 12:
            try:
                return [float(x) for x in v]
            except (TypeError, ValueError):
                return None
    return None


def png_profilo(punti: list[dict], titolo: str = "") -> bytes | None:
    """Grafico del profilo longitudinale (quota del DTM e profilo monotono) in PNG, con Pillow."""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        return None
    if len(punti) < 2:
        return None
    W, H, ml, mr, mt, mb = 1200, 520, 90, 30, 40, 60
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    try:
        f = ImageFont.load_default(size=18)
    except TypeError:
        f = ImageFont.load_default()
    xs = [float(p["progressiva_m"]) for p in punti]
    qs = [float(p.get("quota_m") if p.get("quota_m") is not None else p.get("quota_monotona_m")) for p in punti]
    qm = [float(p.get("quota_monotona_m") if p.get("quota_monotona_m") is not None else p.get("quota_m")) for p in punti]
    x0, x1 = min(xs), max(xs) or 1
    y0, y1 = min(qs + qm), max(qs + qm)
    if y1 - y0 < 1:
        y1 = y0 + 1
    sx = lambda x: ml + (x - x0) / (x1 - x0 or 1) * (W - ml - mr)   # noqa: E731
    sy = lambda y: H - mb - (y - y0) / (y1 - y0) * (H - mt - mb)    # noqa: E731
    d.rectangle([ml, mt, W - mr, H - mb], outline="#888888")
    for i in range(5):
        y = y0 + (y1 - y0) * i / 4
        d.line([ml, sy(y), W - mr, sy(y)], fill="#e0e0e0")
        d.text((8, sy(y) - 10), f"{numero(y, 1)} m", fill="#333333", font=f)
        x = x0 + (x1 - x0) * i / 4
        d.text((sx(x) - 30, H - mb + 10), f"{numero(x)} m", fill="#333333", font=f)
    d.line([(sx(x), sy(y)) for x, y in zip(xs, qs)], fill="#9e9e9e", width=2)
    d.line([(sx(x), sy(y)) for x, y in zip(xs, qm)], fill="#1565c0", width=4)
    d.text((ml, 8), titolo or "Profilo longitudinale: quota del DTM (grigio) e profilo monotono (blu)", fill="#111111", font=f)
    b = io.BytesIO()
    img.save(b, "PNG", optimize=True)
    return b.getvalue()


# ---------------------------------------------------------------------------------------------- documento
def scheda(esito: dict, alt: dict | None) -> R.Tabella:
    tutte = esito.get("alternative") or []
    pc = _per_classe(tutte)
    m = alt or migliore(tutte)
    sf = esito.get("sfruttamento") or {}
    righe = [["Area", nome_area(esito) + f", {numero((esito.get('area') or {}).get('km2') or esito.get('area_km2'), 1)} km²"],
             ["Alternative trovate", f"{numero(len(tutte))}: " + (", ".join(f"{numero(n)} {k}" for k, n in pc.items()) or "nessuna")],
             ["Alternativa " + ("approfondita" if alt else "con il punteggio più alto"),
              (f"{m.get('id')} – {TIPI.get(str(m.get('tipo')), m.get('tipo'))} sul {m.get('fiume') or 'corso d’acqua'}: "
               f"salto {numero(m.get('salto_m'), 1)} m, {_kw(m.get('potenza_kw'))}, {numero(m.get('energia_mwh'))} MWh/anno, "
               f"classe «{m.get('classe') or '—'}»") if m else "nessuna"],
             ["Sfruttamento del territorio", (f"indice {numero(sf.get('indice'), 2)}; potenza nota {numero(sf.get('potenza_nota_mw'), 2)} MW, "
                                              f"potenziale residuo {numero(sf.get('potenziale_residuo_mw'), 2)} MW; copertura dei dati "
                                              f"{numero(100 * min(1.0, float(sf.get('copertura') or 0)))} %") if sf else "non calcolato"]]
    if m and m.get("rete"):
        c = m["rete"]
        righe.append(["Rete elettrica", f"cabina primaria {c.get('nome') or c.get('codice_cp') or '—'} a "
                                        f"{numero(float(c.get('distanza_m') or 0) / 1000, 1)} km, saturazione "
                                        f"{(c.get('livello') or 'non nota').lower()}"
                      + (f", inversione di flusso {c['inversione']}" if c.get("inversione") else "")])
    if esito.get("economia_attiva") and m and m.get("economia"):
        e = m["economia"]
        righe.append(["Economia (valori tuoi)", f"investimento {numero(e.get('investimento_eur'))} €, ricavo "
                                               f"{numero(e.get('ricavo_eur_anno'))} €/anno, ritorno semplice "
                                               f"{numero(e.get('anni_ritorno_semplice'), 1)} anni ({e.get('fonte_ricavo')})"])
    colori = [None] * len(righe)
    if m and m.get("classe") in CLASSI_COLORI:
        colori[2] = CLASSI_COLORI[m["classe"]]
    return R.Tabella(titolo="Scheda riassuntiva", intestazioni=["Tema", "Esito"], righe=righe, larghezze=[28, 72],
                     colori=colori if any(colori) else None, colonna_colore=1)


def documento(esito: dict, alt: dict | None = None, ap: dict | None = None) -> R.Documento:
    sez: list[R.Sezione] = []
    tutte = esito.get("alternative") or []
    lettura = (esito.get("parametri") or {}).get("lettura", "prudente")
    area = esito.get("area") or {}
    b: list = [scheda(esito, alt),
               R.Avvertenza(testo=esito.get("avvertenza") or "Scouting preliminare e indicativo."),
               R.Paragrafo(testo="La relazione segue lo scouting dell'area: parametri, alternative trovate con la loro classe e "
                                 "i motivi, sfruttamento del territorio e, se è stata scelta, l'alternativa approfondita "
                                 "(profilo, portate, deflusso ecologico, energia, turbina, iter). In fondo il registro dei "
                                 "rischi e due allegati: le verifiche non fatte, per ufficio, e le licenze e le fonti.")]
    if area.get("tipo") == "cabina":
        b.append(R.Paragrafo(testo=f"Area convenzionale della cabina primaria: codice {area.get('cod_ac')} "
                                   f"({area.get('nota') or 'area convenzionale proposta dalla mappa del GSE; verifica ufficiale: GSE'}; "
                                   f"{area.get('attribuzione') or '© GSE S.p.A. – CC BY-NC-SA 3.0 IT'}). Il poligono dell'area è "
                                   "stato usato solo per il calcolo e non è riportato."))
    sez.append(R.Sezione(titolo="Area e risultato", blocchi=b))
    sez.append(R.Sezione(titolo="Indice", nuova_pagina=True, indice=True))

    # area e parametri
    par = esito.get("parametri") or {}
    voci = [R.Voce(chiave="Area", valore=nome_area(esito)),
            R.Voce(chiave="Superficie", valore=f"{numero(area.get('km2') or esito.get('area_km2'), 2)} km²"),
            R.Voce(chiave="Regione", valore=esito.get("regione") or area.get("regione") or "—"),
            R.Voce(chiave="Lettura", valore=LETTURE.get(lettura, lettura))]
    if area.get("istat"):
        voci.append(R.Voce(chiave="Codice ISTAT", valore=area["istat"]))
    righe_p = [["Salto minimo", f"{numero(par.get('H_min_m'), 1)} m"], ["Potenza minima", f"{numero(par.get('P_min_kw'))} kW"],
               ["Rendimento complessivo η", numero(par.get("rendimento"), 2)],
               ["Portata di progetto", f"superata per {numero(par.get('giorni_progetto'))} giorni l'anno"],
               ["Minimo tecnico della turbina", f"{numero(100 * float(par.get('minimo_tecnico') or 0))} % della portata di progetto"],
               ["Lunghezza massima della derivazione", f"{numero(par.get('L_max_m'))} m"]]
    sez.append(R.Sezione(titolo="1. Area e parametri", nuova_pagina=True, blocchi=[
        R.ChiaveValore(voci=voci),
        R.Tabella(titolo="Parametri tecnici (modificabili nella pagina)", intestazioni=["Parametro", "Valore"], righe=righe_p),
        R.Paragrafo(testo="Potenza P = η · 9,81 · Q · H (kW, Q in m³/s, H in m); potenza nominale di concessione = 9,81 · "
                          "Q media derivata · H (senza η). Energia dalla curva di durata della portata disponibile (naturale "
                          "meno il deflusso ecologico), fra il minimo tecnico e la portata di progetto.")]))

    # alternative
    righe = []
    colori = []
    for a in sorted(tutte, key=lambda x: -float(x.get("punteggio") or 0))[:80]:
        righe.append([str(a.get("id") or ""), f"{a.get('tipo') or ''} {TIPI.get(str(a.get('tipo')), '')}".strip(),
                      a.get("fiume") or "—", a.get("salto_m"), a.get("q_media"), a.get("potenza_kw"), a.get("energia_mwh"),
                      a.get("classe") or "—", motivi(a)])
        colori.append(CLASSI_COLORI.get(a.get("classe")))
    b = [R.Paragrafo(testo="Tipi: A salto esistente (traversa, briglia, gradino), B derivazione ad acqua fluente, C salto su "
                           "canale, D acquedotto, E rifacimento di un impianto, F mulino. Classe: «idonea speditiva» (nessun "
                           "controllo esclude o condiziona), «da verificare», «non idonea». Motivi: i controlli H1–H11 che "
                           "non sono «ok».")]
    if righe:
        b.append(R.Tabella(titolo=f"Alternative ({numero(len(tutte))}{', le prime 80 per punteggio' if len(tutte) > 80 else ''})",
                           intestazioni=["Id", "Tipo", "Corso d'acqua", "Salto m", "Q media m³/s", "Potenza kW", "Energia MWh/anno",
                                         "Classe", "Motivi"],
                           righe=righe, decimali=[None, None, None, 1, 3, 0, 0, None, None],
                           larghezze=[9, 9, 11, 6, 7, 7, 8, 10, 33], colori=colori if any(colori) else None, colonna_colore=7))
    else:
        b.append(R.Paragrafo(testo="Nessuna alternativa trovata con questi parametri."))
    sf = esito.get("sfruttamento") or {}
    if sf:
        b.append(R.ChiaveValore(titolo="Indice di sfruttamento", voci=[
            R.Voce(chiave="Potenza degli impianti noti", valore=f"{numero(sf.get('potenza_nota_mw'), 2)} MW"),
            R.Voce(chiave="Potenziale residuo (alternative)", valore=f"{numero(sf.get('potenziale_residuo_mw'), 2)} MW"),
            R.Voce(chiave="Indice di sfruttamento", valore=numero(sf.get("indice"), 2)),
            R.Voce(chiave="Copertura dei dati sugli impianti", valore=f"{numero(100 * min(1.0, float(sf.get('copertura') or 0)))} % "
                   "degli impianti della regione localizzati (confronto con i numeri di Terna, solo elaborazione)")]))
    if esito.get("avvisi"):
        b.append(R.Elenco(voci=[_maiuscola(x) for x in esito["avvisi"][:40]]))
    sez.append(R.Sezione(titolo="2. Alternative", blocchi=b))

    # alternativa approfondita
    if alt:
        sez.append(sezione_approfondita(alt, ap))
    sez.append(registro_rischi(alt, ap))
    if esito.get("economia_attiva"):
        sez.append(sezione_economia(esito, alt))
    sez += allegati(esito)

    fonti, visti = [], set()
    for x in list(esito.get("licenze") or []) + list(esito.get("fonti") or []):
        t = (x.get("testo") or x.get("attribuzione") or x.get("nome") or "") if isinstance(x, dict) else str(x)
        t = t.strip()
        if t and t not in visti:
            visti.add(t)
            u = x.get("url") if isinstance(x, dict) else None
            fonti.append(R.Fonte(testo=t[:1000], url=u if u and str(u).startswith("http") and " " not in u else None))
    fonti.append(R.Fonte(testo="Elaborazione: EuGEnio – eugenio.statocritico.it (dati elaborati CC BY 4.0; dati OpenStreetMap "
                               "ODbL 1.0; aree GSE solo come codice)", url=R.SITO))
    return R.Documento(titolo="Opportunità idroelettriche", sottotitolo=f"Scouting preliminare – {nome_area(esito)}"[:300],
                       nome_file=nome_file(esito, "pdf")[:-4], sezioni=sez, fonti=fonti[:100])


def sezione_approfondita(alt: dict, ap: dict | None) -> R.Sezione:
    ap = ap or {}
    b: list = []
    if ap.get("errore"):
        b.append(R.Avvertenza(testo=f"Approfondimento non riuscito: {ap['errore']}. Restano i numeri dello scouting."))
    reg = alt.get("regime") or {}
    voci = [R.Voce(chiave="Alternativa", valore=f"{alt.get('id')} – {TIPI.get(str(alt.get('tipo')), alt.get('tipo'))}"),
            R.Voce(chiave="Corso d'acqua", valore=alt.get("fiume") or "—"),
            R.Voce(chiave="Presa (lon, lat)", valore=_punto(alt.get("presa"))),
            R.Voce(chiave="Restituzione (lon, lat)", valore=_punto(alt.get("restituzione"))),
            R.Voce(chiave="Salto", valore=f"{numero(ap.get('salto_m', alt.get('salto_m')), 1)} m"),
            R.Voce(chiave="Lunghezza", valore=f"{numero(alt.get('lunghezza_m'))} m"),
            R.Voce(chiave="Area drenata alla presa", valore=f"{numero(alt.get('area_km2'), 1)} km²"),
            R.Voce(chiave="Portata media", valore=f"{numero(ap.get('q_media', alt.get('q_media')), 3)} m³/s"),
            R.Voce(chiave="Portata di progetto", valore=f"{numero(ap.get('q_progetto', alt.get('q_progetto')), 3)} m³/s"),
            R.Voce(chiave="Potenza installata", valore=_kw(ap.get("potenza_kw", alt.get("potenza_kw")))),
            R.Voce(chiave="Potenza nominale di concessione", valore=_kw(ap.get("potenza_concessione_kw", alt.get("potenza_concessione_kw")))),
            R.Voce(chiave="Energia", valore=f"{numero(ap.get('energia_mwh', alt.get('energia_mwh')))} MWh/anno, "
                                            f"{numero(ap.get('ore_equivalenti', alt.get('ore_equivalenti')))} ore equivalenti"),
            R.Voce(chiave="Regime", valore=f"derivazione {reg.get('derivazione') or '—'}; titolo {reg.get('titolo') or '—'}; "
                                           f"FER X {reg.get('fer_x') or '—'}"),
            R.Voce(chiave="Classe", valore=alt.get("classe") or "—")]
    b.append(R.ChiaveValore(voci=voci))
    pts = profilo_punti(ap)
    png = png_profilo(pts) if pts else None
    if png:
        fonte = (ap.get("profilo") or {}).get("fonte") if isinstance(ap.get("profilo"), dict) else None
        b.append(R.Immagine(formato="png", dati=base64.b64encode(png).decode(), larghezza_cm=16,
                            didascalia=f"Profilo longitudinale da presa a restituzione ({fonte or 'DTM'})."[:300]))
    g, q = durata(ap, alt)
    if q:
        sel = [i for i, x in enumerate(g) if int(x) in (10, 30, 60, 91, 120, 150, 180, 210, 240, 270, 300, 330, 355, 365)] or list(range(len(q)))
        b.append(R.Tabella(titolo="Curva di durata delle portate naturali (EFAS)", intestazioni=["Giorni", "Portata m³/s"],
                           righe=[[g[i], q[i]] for i in sel], decimali=[0, 3]))
    de = mensile(ap, "de", "deflusso_ecologico") or ((alt.get("de") or {}).get("mensile") if isinstance(alt.get("de"), dict) else None)
    prod = mensile(ap, "producibilita", "producibilita_mensile", "mensile_mwh")
    qm = mensile(ap, "mensili", "q_mensili")
    if de or prod or qm:
        righe = [[MESI[i], (qm or [None] * 12)[i], (de or [None] * 12)[i], (prod or [None] * 12)[i]] for i in range(12)]
        b.append(R.Tabella(titolo="Mese per mese", intestazioni=["Mese", "Portata media m³/s", "Deflusso ecologico m³/s",
                                                                 "Producibilità MWh"], righe=righe, decimali=[None, 3, 3, 1]))
        dm = (ap.get("de") or alt.get("de") or {}) if isinstance(ap.get("de") or alt.get("de"), dict) else {}
        if dm.get("metodo"):
            b.append(R.Paragrafo(testo=f"Deflusso ecologico: {dm['metodo']}" + (f" ({dm['fonte']})" if dm.get("fonte") else "") + "."))
    t = ap.get("turbina")
    if isinstance(t, dict) and "scelta" in t:                      # forma del motore: {scelta, alternative, nota}
        sc = t.get("scelta") or {}
        b.append(R.ChiaveValore(titolo="Turbina", voci=[
            R.Voce(chiave="Turbina indicata", valore=(sc.get("nome") or "non scelta") + (f" ({sc['campo']})" if sc.get("campo") else "")),
            R.Voce(chiave="Altre possibili", valore=", ".join(x.get("nome", "") for x in t.get("alternative") or []) or "—"),
            R.Voce(chiave="Nota", valore=(t.get("nota") or sc.get("nota") or "—")[:300])]))
    elif t:
        if isinstance(t, dict):
            b.append(R.ChiaveValore(titolo="Turbina", voci=[R.Voce(chiave=_maiuscola(str(k).replace("_", " ")), valore=_testo(v))
                                                            for k, v in t.items() if not isinstance(v, (dict, list)) or k in ("alternative",)][:15]))
        else:
            b.append(R.Paragrafo(testo=f"Turbina: {t}"))
    it = ap.get("iter")
    if it:
        if isinstance(it, list) and it and isinstance(it[0], dict):
            b.append(R.Tabella(titolo="Iter autorizzativo", intestazioni=["Passo", "Norma", "Chi", "Quando"],
                               righe=[[x.get("passo") or x.get("fase") or x.get("nome") or "", x.get("norma") or "",
                                       x.get("ente") or x.get("chi") or "", (x.get("quando") or x.get("note") or x.get("nota") or x.get("tempi") or "")[:300]]
                                      for x in it[:30]]))
        elif isinstance(it, list):
            b.append(R.Elenco(voci=[str(x)[:500] for x in it[:30]], numerato=True))
        else:
            b.append(R.Paragrafo(testo=f"Iter: {it}"))
    cs = alt.get("controlli") or []
    if cs:
        b.append(R.Tabella(titolo="Controlli", intestazioni=["Controllo", "Esito", "Motivo", "Fonte"],
                           righe=[[c.get("id") or "", ESITI.get(c.get("esito"), c.get("esito") or ""), (c.get("motivo") or "")[:300],
                                   (c.get("fonte") or "")[:200]] for c in cs[:30]], larghezze=[10, 14, 50, 26]))
    return R.Sezione(titolo=f"3. Alternativa approfondita {alt.get('id')}", nuova_pagina=True, blocchi=b)


def _punto(p) -> str:
    try:
        return f"{float(p[0]):.5f}, {float(p[1]):.5f}"
    except (TypeError, ValueError, IndexError):
        return "—"


def _testo(v) -> str:
    if isinstance(v, list):
        return ", ".join(str(x) for x in v)[:300]
    if isinstance(v, float):
        return numero(v, 2)
    return str(v)[:300]


def rischi(alt: dict | None, ap: dict | None) -> list[list]:
    """Registro dei rischi: quello dell'approfondimento, o uno di base dai controlli non «ok» dell'alternativa."""
    rr = (ap or {}).get("rischi") or (ap or {}).get("registro_rischi")
    if isinstance(rr, dict):
        rr = rr.get("righe") or rr.get("rischi")
    if isinstance(rr, list) and rr:
        return [[(x.get("rischio") or x.get("voce") or "")[:300],
                 x.get("probabilita") or x.get("probabilità") or x.get("effetto_testo") or x.get("effetto") or "",
                 x.get("impatto") or x.get("controllo") or "",
                 (x.get("condizione") or x.get("mitigazione") or x.get("azione") or "")[:300], x.get("chi") or x.get("ente") or ""]
                for x in rr[:40] if isinstance(x, dict)]
    out = []
    for c in (alt or {}).get("controlli") or []:
        if c.get("esito") in ("segnala", "condiziona", "esclude", "non_disponibile"):
            out.append([f"{c.get('id')}: {c.get('motivo') or ''}"[:300],
                        "alta" if c.get("esito") in ("esclude", "condiziona") else "media",
                        "alto" if c.get("esito") == "esclude" else "medio",
                        "verifica con l'ufficio competente (Allegato A)", ""])
    out += [["Portata reale diversa da quella del modello (EFAS, griglia di ~1,8 km)", "media", "alto",
             "misure di portata in sito per almeno un anno", "progettista"],
            ["Salto reale diverso da quello del DTM", "media", "medio", "rilievo topografico o LiDAR", "progettista"],
            ["Deflusso ecologico prescritto più alto di quello stimato", "media", "alto",
             "chiedere la regola all'ufficio della concessione", "Regione o Provincia"]]
    return out


def registro_rischi(alt: dict | None, ap: dict | None) -> R.Sezione:
    return R.Sezione(titolo="4. Registro dei rischi", nuova_pagina=True, blocchi=[
        R.Paragrafo(testo="Rischi principali dell'alternativa" + (f" {alt.get('id')}" if alt else " con il punteggio più alto")
                          + ", con probabilità, impatto e azione per ridurli. È un elenco di partenza, da completare."),
        R.Tabella(intestazioni=["Rischio", "Effetto o probabilità", "Controllo o impatto", "Condizione o azione", "Chi"],
                  righe=rischi(alt, ap),
                  larghezze=[36, 10, 10, 30, 14])])


def sezione_economia(esito: dict, alt: dict | None) -> R.Sezione:
    tutte = esito.get("alternative") or []
    lista = [alt] if alt else sorted(tutte, key=lambda x: -float(x.get("punteggio") or 0))[:20]
    righe = []
    fonti = set()
    for a in lista:
        e = a.get("economia") or {}
        if not e:
            continue
        fonti.add(e.get("fonte_ricavo") or "")
        righe.append([a.get("id"), a.get("potenza_kw"), a.get("energia_mwh"), e.get("costo_eur_kw"), e.get("investimento_eur"),
                      e.get("ricavo_eur_mwh"), e.get("ricavo_eur_anno"), e.get("anni_ritorno_semplice")])
    b = [R.Paragrafo(testo="Valori economici facoltativi: il costo per kW è sempre un valore inserito dall'utente; il ricavo "
                           "per MWh è il valore inserito dall'utente o, se manca, la tariffa di riferimento FER X (DM "
                           "18/06/2026) della classe di potenza, da verificare con il GSE. Nessun prezzo di mercato (GME). "
                           "Ritorno semplice = investimento / ricavo annuo, senza costi di esercizio, canoni, tasse e "
                           "attualizzazione.")]
    if righe:
        b.append(R.Tabella(intestazioni=["Alternativa", "Potenza kW", "Energia MWh", "Costo €/kW", "Investimento €", "Ricavo €/MWh",
                                         "Ricavo €/anno", "Ritorno anni"], righe=righe, decimali=[None, 0, 0, 0, 0, 1, 0, 1]))
        b.append(R.Elenco(voci=[_maiuscola(f) for f in sorted(fonti) if f]))
    return R.Sezione(titolo="5. Economia (valori tuoi)", blocchi=b)


def allegati(esito: dict) -> list[R.Sezione]:
    b = [R.Paragrafo(testo="Lo scouting usa solo dati aperti e modelli: queste verifiche non le fa e vanno chieste agli uffici "
                           "indicati, prima di ogni decisione.")]
    for ufficio, voci in VERIFICHE:
        b.append(R.Elenco(voci=[f"{ufficio}: {v}" for v in voci]))
    lic = []
    for x in esito.get("licenze") or []:
        t = x.get("testo") if isinstance(x, dict) else str(x)
        if t:
            lic.append(t + (f" – {x['url']}" if isinstance(x, dict) and x.get("url") else ""))
    lic.append("AMBER Barrier Atlas e Terna: solo elaborazioni (numeri calcolati, nessun dato grezzo mostrato).")
    return [R.Sezione(titolo="Allegato A – Verifiche non fatte", nuova_pagina=True, blocchi=b),
            R.Sezione(titolo="Allegato B – Licenze e fonti", blocchi=[
                R.Paragrafo(testo="Dati usati, con la loro licenza. OpenStreetMap (ODbL 1.0) è tenuto a parte dalle fonti CC BY. "
                                  "Le portate EFAS: «Contains modified Copernicus Emergency Management Service information»."),
                R.Elenco(voci=[_maiuscola(x)[:1000] for x in lic[:60]])])]


def file(esito: dict, alt: dict | None = None, ap: dict | None = None, formato: str = "pdf") -> bytes:
    return R.genera(documento(esito, alt, ap), formato)
