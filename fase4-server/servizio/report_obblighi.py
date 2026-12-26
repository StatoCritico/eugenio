"""Report delle pagine «Obbligo di rinnovabili (D.Lgs. 199/2021)» e «Dati per le certificazioni ambientali» (26/12/2026).

I numeri e i testi arrivano già calcolati dal browser (obbligo_fer.js, obbligo_verifica.js, certificazioni_calcolo.js): qui si
controllano, si impaginano e si citano le norme. Registrati in report_servizi.TIPI."""
from __future__ import annotations

from .report import Avvertenza, ChiaveValore, Documento, Elenco, Fonte, Immagine, Paragrafo, Sezione, Tabella, Voce

NOTA_QUOTE = ("Rapporto fra i consumi scritti dall'utente, calcolati nel progetto, e la parte che viene da rinnovabili. EuGEnio non calcola "
              "i consumi.")
NOTA_ODBL = ("Le superfici dei tetti vengono da sagome con licenza Open Database License 1.0 (ODbL): chi pubblica un archivio ricavato "
             "da questi dati deve usare la stessa licenza e citare la fonte.")
ISPRA = Fonte(testo="ISPRA (2026), Settore elettrico: emissioni di CO2 e altri impatti, Rapporto 430/2026, tabella 1.7 (CC BY 4.0)",
              url="https://www.isprambiente.gov.it/it/pubblicazioni/rapporti/settore-elettrico-emissioni-di-co2-e-altri-impatti-edizione-2026")


def _url(x) -> str | None:
    x = str(x or "")
    return x if x.startswith("https://") and len(x) <= 500 and not any(c.isspace() for c in x) else None


def _cifre(v, decimali, pdf: bool):
    """Nel PDF il numero scritto con i suoi decimali (le righe hanno unità diverse); in Excel e ODS il numero resta numero."""
    from .report_servizi import _num
    v = _num(v)
    if v is None or not pdf:
        return v
    n = _num(decimali)
    n = min(4, max(0, int(n))) if n is not None else 2
    if n and abs(v - round(v)) < 1e-9 and n > 2:
        n = 0
    return f"{v:,.{n}f}".replace(",", "·").replace(".", ",").replace("·", ".")


def _tabella_regimi(d: dict, pdf: bool) -> Tabella | None:
    from .report_servizi import _diz, _lista, _num, _testo
    r = [x for x in map(_diz, _lista(d.get("regimi")))][:2]
    if not r:
        return None

    def riga(nome, chiave, testo=False, decimali=1):
        def cella(x):
            if testo:
                return _testo(x.get(chiave), 300) or "–"
            v = _num(x.get(chiave))
            n = decimali if chiave == "k" or v is None or abs(v - round(v)) > 1e-9 or chiave == "kw_minimo" else 0
            return "–" if v is None else _cifre(v, n, pdf)
        return [nome, *map(cella, r)]

    totale = _testo(d.get("totale_nome"), 80) or "consumi"
    righe = [riga("Obbligo", "esito", True), riga("Superficie in pianta S (m²)", "superficie"), riga("Coefficiente k (kW/m²)", "k", decimali=3),
             riga("Potenza minima, per eccesso (kW)", "kw_minimo"), riga("Quota di acqua calda da rinnovabili (%)", "acs"),
             riga(f"Quota di {totale} da rinnovabili (%)", "totale"),
             ["Titoli chiesti", *(f"dal {_testo(x.get('dal'), 12)}" + (f" al {_testo(x.get('al'), 12)}" if x.get("al") else "") for x in r)], riga("Norma", "norma", True)]
    if r[0].get("esito") == "no" and all(x.get("esito") == "no" for x in r):
        righe = [righe[0], *righe[-2:]]
    return Tabella(intestazioni=["", *(_testo(x.get("chi"), 40) for x in r)], righe=righe, larghezze=[2.2] + [3] * len(r))


def report_obbligo_fer(d: dict, formato: str = "pdf", **_) -> Documento:
    """Corpo da fase5-sito/sito/fv_dlgs199.js: comune, regione, intervento, data, superficie {mappa, con_sporto, sporto, usata, regionale,
    fonte}, regimi [{chi, esito, superficie, k, kw, kw_minimo, acs, totale, norma, indirizzo, dal, al}], potenza, aree, quote, motivi,
    economia {kwp, van, tir, pbt, lcoe}, testo, da_verificare, note, immagini_png, fonti."""
    from . import config as C
    from .report_servizi import _diz, _fonti, _immagine_ortofoto, _lista, _num, _testo
    d = _diz(d)
    regimi = [x for x in map(_diz, _lista(d.get("regimi")))][:2]
    if not regimi:
        raise ValueError("manca il risultato")
    sez: list[Sezione] = []
    primi: list = []
    if d.get("sintetico"):
        primi.append(Avvertenza(testo="Dati sintetici di esempio: l'edificio è inventato e serve solo a mostrare la pagina."))
    primi.append(Avvertenza(livello="info", testo="Promemoria per il progettista: non sostituisce la relazione tecnica né il parere del Comune. Le superfici "
                                                 "ricavate dalla mappa vanno controllate sul progetto."))
    sez.append(Sezione(blocchi=primi))
    s = _diz(d.get("superficie"))
    si = lambda x: "sì" if x else "no"     # noqa: E731
    voci = [("Edificio", _testo(d.get("edificio"), 200), None, None), ("Comune", _testo(d.get("comune"), 80), None, None), ("Regione", _testo(d.get("regione"), 40), None, None),
            ("Intervento", _testo(d.get("intervento"), 120), None, None), ("Titolo edilizio chiesto il", _testo(d.get("data"), 12), None, None),
            ("Edificio pubblico", si(d.get("pubblico")), None, None), ("Centro storico (zona A)", si(d.get("centro_storico")), None, None),
            ("Teleriscaldamento efficiente per tutto il fabbisogno", si(d.get("teleriscaldamento")), None, None),
            ("Superficie S usata", _num(s.get("usata")), "m²", 1), ("Origine di S", _testo(s.get("fonte"), 80), None, None),
            ("Superficie dalla mappa, sagome unite", _num(s.get("mappa")), "m²", 1), ("Sporto della gronda", _num(s.get("sporto")), "m", 2),
            ("Superficie con lo sporto", _num(s.get("con_sporto")), "m²", 1), ("Superficie S per la Regione", _num(s.get("regionale")), "m²", 1)]
    sez.append(Sezione(titolo="Edificio e intervento", blocchi=[ChiaveValore(voci=[Voce(chiave=k, valore=v, unita=u, decimali=n) for k, v, u, n in voci if v not in (None, "")])]))
    bl: list = [_tabella_regimi(d, formato == "pdf")]
    if len(regimi) > 1:
        bl.append(Paragrafo(testo="Vale il valore più alto fra Stato e Regione, voce per voce."))
    m = _diz(d.get("millesimi"))
    if _num(m.get("kw")) is not None:
        bl.append(ChiaveValore(voci=[Voce(chiave="Potenza minima dell'intero edificio", valore=_num(d.get("kw_minimo")), unita="kW", decimali=1),
                                     Voce(chiave="Millesimi dell'unità", valore=_num(m.get("valore")), decimali=2), Voce(chiave="Parte dell'unità", valore=_num(m.get("kw")), unita="kW", decimali=2)]))
    sez.append(Sezione(titolo="Obbligo: Stato e Regione", blocchi=bl))
    p = _diz(d.get("potenza"))
    if _num(p.get("totale")) is not None:
        copre = p.get("copre") is True
        bl = [ChiaveValore(voci=[Voce(chiave="Potenza minima", valore=_num(d.get("kw_minimo")), unita="kW", decimali=1), Voce(chiave="Fotovoltaico previsto", valore=_num(p.get("prevista")), unita="kWp", decimali=2),
                                 Voce(chiave="Già presente o da altre fonti", valore=_num(p.get("altra")), unita="kW", decimali=2), Voce(chiave="Potenza mancante", valore=_num(p.get("manca")), unita="kW", decimali=2),
                                 Voce(chiave="Esito", valore="potenza minima raggiunta" if copre else "potenza minima non raggiunta" if _num(p.get("totale")) else "nessuna potenza prevista indicata")])]
        aree = [x for x in map(_diz, _lista(d.get("aree")))][:100]
        if aree:
            bl.append(Tabella(titolo="Aree dei moduli sui tetti", intestazioni=["Area", "m²", "Inclinazione (°)", "Orientamento (°)", "Montaggio", "Moduli", "kWp"],
                              righe=[[_testo(x.get("id"), 20), _num(x.get("area")), _num(x.get("inclinazione")), _num(x.get("orientamento")), {"telai": "su telai", "aderente": "aderente"}.get(str(x.get("montaggio")), ""),
                                      _num(x.get("moduli")), _num(x.get("kwp"))] for x in aree], decimali=[None, 1, 0, 0, None, 0, 2]))
        posa = [t for t in (_testo(x, 400) for x in _lista(d.get("posa"))[:30]) if t]
        if posa:
            bl.append(Elenco(voci=posa))
        sez.append(Sezione(titolo="Potenza prevista e potenza minima", blocchi=bl))
    q = [x for x in map(_diz, _lista(d.get("quote")))][:8]
    if q:
        tele = bool(d.get("teleriscaldamento"))
        esito = lambda x: "non si applica" if tele else {True: "raggiunta", False: "non raggiunta"}.get(x.get("ok"), "da verificare")     # noqa: E731
        sez.append(Sezione(titolo="Quote di copertura dei consumi", blocchi=[Tabella(
            intestazioni=["Quota", "Regola", "Consumo (kWh)", "Da rinnovabili (kWh)", "Dovuta (%)", "Nel progetto (%)", "Esito"],
            righe=[[_testo(x.get("voce"), 80), _testo(x.get("chi"), 40), _num(x.get("totale")), _num(x.get("rinnovabile")), _num(x.get("dovuta")), _num(x.get("raggiunta")), esito(x)] for x in q],
            decimali=[None, None, 0, 0, 1, 1, None]), Paragrafo(testo=NOTA_QUOTE)]))
    motivi = [t for t in (_testo(x, 200) for x in _lista(d.get("motivi"))[:10]) if t]
    if d.get("motivi_note"):
        motivi.append(_testo(d.get("motivi_note"), 600))
    e = _diz(d.get("economia"))
    conti = [Voce(chiave=k, valore=_num(e.get(c)), unita=u, decimali=n) for k, c, u, n in (("Potenza calcolata", "kwp", "kWp", 1), ("VAN", "van", "€", 0), ("TIR", "tir", "%", 1),
             ("Tempo di rientro", "pbt", "anni", 1), ("LCOE", "lcoe", "€/kWh", 3)) if _num(e.get(c)) is not None]
    if motivi or conti:
        bl = [Elenco(voci=motivi)] if motivi else []
        if conti:
            bl += [ChiaveValore(titolo="Conti economici indicati dall'utente", voci=conti), Paragrafo(testo="La norma non fissa una soglia di convenienza economica: EuGEnio riporta i numeri senza giudizio.")]
        bl.append(Paragrafo(testo="Impossibilità tecnica e non convenienza economica vanno motivate nella relazione tecnica, per tutte le tecnologie disponibili (D.Lgs. 199/2021, Allegato III, sez. D)."))
        sez.append(Sezione(titolo="Motivi per cui l'obbligo non si può rispettare", blocchi=bl))
    testo = [t.strip() for t in _testo(d.get("testo"), 8000).split("\n\n") if t.strip()][:20]
    if testo:
        sez.append(Sezione(titolo="Testo per la relazione tecnica", blocchi=[Paragrafo(testo=t) for t in testo]))
    for titolo, chiave in (("Da controllare", "da_verificare"), ("Note sul calcolo", "note")):
        v = [t for t in (_testo(x, 900) for x in _lista(d.get(chiave))[:25]) if t]
        if v:
            sez.append(Sezione(titolo=titolo, blocchi=[Elenco(voci=v)]))
    norme = [Fonte(testo=f"{_testo(x.get('norma'), 300)}. Letta il {_testo(d.get('letto'), 12)}", url=_url(x.get("indirizzo"))) for x in regimi if x.get("norma")]
    sez.append(Sezione(titolo="Norme applicate", blocchi=[Elenco(voci=[f.testo + " (collegamento in «Fonti e attribuzioni»)" for f in norme]
                       + ["DM 26/6/2015 come modificato dal DM 28/10/2025: definizioni degli interventi"])]))
    foto: list[Fonte] = []
    if formato == "pdf":
        imm: list[Immagine] = []
        for x in _lista(d.get("immagini_png"))[:C.REPORT_MAX_IMMAGINI]:
            i, f = _immagine_ortofoto(x)
            if i is not None:
                imm.append(i)
                foto.append(f)
        if imm:
            sez.append(Sezione(titolo="Figure", blocchi=imm))
    return Documento(titolo=_testo(d.get("titolo"), 200) or "Obbligo di rinnovabili", sottotitolo=" – ".join(x for x in (_testo(d.get("comune"), 80), _testo(d.get("intervento"), 120)) if x) or None,
                     nome_file="obbligo_rinnovabili", sezioni=sez[:C.REPORT_MAX_SEZIONI], fonti=_fonti(*norme, *foto, extra=d.get("fonti")))


def report_dati_ambientali(d: dict, formato: str = "pdf", **_) -> Documento:
    """Corpo da fase5-sito/sito/fv_certificazioni.js: progetto, odbl, temi [{titolo, risultati [{voce, valore, unita, obiettivo, confronto}],
    dati [{voce, valore, unita, stato, fonte, data, licenza}]}]. Mai punteggi né esiti di un protocollo: solo il confronto con il valore dell'utente."""
    from . import config as C
    from .report_servizi import _diz, _lista, _num, _testo
    d = _diz(d)
    temi = [x for x in map(_diz, _lista(d.get("temi")))][:10]
    if not any(_lista(t.get("dati")) for t in temi):
        raise ValueError("mancano i dati")
    odbl, pdf = bool(d.get("odbl")), formato == "pdf"
    sez = [Sezione(blocchi=[Avvertenza(livello="info", testo="Raccolta di dati per chi segue una certificazione ambientale dell'edificio. Non contiene punteggi, soglie o criteri di nessun protocollo e non dice se "
                                                            "l'edificio si può certificare."), *([Avvertenza(testo=NOTA_ODBL)] if odbl else [])])]
    ispra = False
    for t in temi:
        bl: list = []
        r = [x for x in map(_diz, _lista(t.get("risultati"))) if _num(x.get("valore")) is not None][:20]
        if r:
            bl.append(Tabella(titolo="Risultati", intestazioni=["Voce", "Valore", "Unità", "Valore scritto dall'utente", "Confronto"],
                              righe=[[_testo(x.get("voce"), 120), _cifre(x.get("valore"), x.get("decimali"), pdf), _testo(x.get("unita"), 20), _cifre(x.get("obiettivo"), 1, pdf),
                                      {"sopra": "sopra", "sotto": "sotto"}.get(_testo(x.get("confronto"), 60).split(" ")[0], "")] for x in r],
                              decimali=[None, 2, None, 2, None]))
        v = [x for x in map(_diz, _lista(t.get("dati")))][:C.REPORT_MAX_RIGHE]
        if v:
            ispra = ispra or any("ISPRA" in str(x.get("fonte")) for x in v)
            bl.append(Tabella(titolo="Dati di partenza", intestazioni=["Dato", "Valore", "Unità", "Stato", "Fonte", "Data", "Licenza"],
                              righe=[[_testo(x.get("voce"), 120), _cifre(x.get("valore"), x.get("decimali"), pdf), *(_testo(x.get(k), 120) for k in ("unita", "stato", "fonte", "data", "licenza"))] for x in v],
                              decimali=[None, 2, None, None, None, None, None], larghezze=[25, 13, 14, 20, 26, 15, 15]))
        if bl:
            sez.append(Sezione(titolo=_testo(t.get("titolo"), 80), blocchi=bl))
    sez.append(Sezione(titolo="Come leggere i numeri", blocchi=[Elenco(voci=[
        "I rapporti usano consumi finali: il gas diventa kWh con 9,525 kWh per Smc, il potere calorifico inferiore usato da ISPRA.",
        "La CO₂ evitata è energia prodotta per fattore di emissione: un valore medio, non la centrale che si spegne davvero.",
        "Il rapporto fra finestre e pavimento non è una simulazione della luce negli ambienti.",
        "Le superfici senza riflettanza contano come sotto il minimo scritto dall'utente.",
        "I nomi dei protocolli e i marchi sono dei loro proprietari. EuGEnio non è affiliato a nessun ente di certificazione."])]))
    fonti = [ISPRA] if ispra else []
    if odbl:
        fonti.append(Fonte(testo=f"Sagome degli edifici: {_testo(d.get('sagome'), 80)}, Open Database License 1.0", url="https://opendatacommons.org/licenses/odbl/1-0/"))
    return Documento(titolo=_testo(d.get("titolo"), 200) or "Dati per le certificazioni ambientali", sottotitolo=_testo(d.get("progetto"), 120) or None, nome_file="dati_ambientali",
                     asterisco_licenza=odbl, sezioni=sez[:C.REPORT_MAX_SEZIONI], fonti=fonti)
