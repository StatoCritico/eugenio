"""Deflusso ecologico (DE) mese per mese (agente C, 18/12/2026).

Emilia-Romagna (regione pilota): Piano di Tutela delle Acque della Regione Emilia-Romagna, approvato con deliberazione
dell'Assemblea legislativa n. 40 del 21/12/2005, Norme, Titolo IV, art. 54 (testo letto il 18/12/2026 su
https://ambiente.regione.emilia-romagna.it/it/acque/consultazione/documenti/piano-di-tutela-delle-acque-2005/norme/titolo-iv/@@download/file):

- comma 3, componente idrologica: DMVci = k · Qm, con k = ko − 2,24·10⁻⁵ · S (S superficie del bacino sotteso in km²,
  Qm portata media annua naturale in m³/s); ko = 0,086 per gli affluenti emiliani del Po, 0,075 nel resto della regione;
- comma 2, bacini con S < 50 km²: collinari (quota media ≤ 600 m s.l.m.) k = ko con limite minimo di deflusso 50 l/s;
  sottobacini montani (quota media > 600 m) k = 0,5, cioè DMV = 50 % di Qm;
- comma 4: Taro e Secchia con bacino oltre 1.830 km² valori fissi 1,33 e 1,04 m³/s; Reno da Bastia alla foce 1,03 m³/s
  (spento: la rete non sa dove sia Bastia); Po nei tratti perimetrali 10 % della portata media storica;
- comma 5: DMV = DMVci · M · Z · A · T (Z = massimo di N, F, Q). La norma non dà valori numerici per M, Z, A, T (si
  fissano con le indagini dell'art. 55; il DMV di riferimento dei corpi idrici è nell'Allegato D della DGR 2067/2015):
  qui valgono 1 (parametri in `regole.toml`), con l'avviso «da completare dalla DGR 2067/2015».

La Direttiva Deflussi Ecologici dell'Autorità di bacino distrettuale del fiume Po (deliberazione della Conferenza
istituzionale permanente n. 4 del 14/12/2017) chiede alle Regioni di adeguare i propri metodi: per l'Emilia-Romagna non
abbiamo trovato un atto regionale di recepimento con una formula diversa da quella del PTA 2005, che resta quella citata
negli atti di Arpae del 2025. Se Paolo ne trova uno, si cambiano i parametri nel TOML.

Fuori dall'Emilia-Romagna, e dove la formula regionale non si applica, il **ripiego**: 20 % della portata media
naturale tutti i mesi (decisione di Paolo del 18/12/2026, «più prudente altrove»; la proposta diceva 10 %), con l'avviso
«regola regionale non disponibile».
"""
from __future__ import annotations

from .portate import regole

FONTE_ER = ("PTA Emilia-Romagna 2005 (DAL n. 40 del 21/12/2005), Norme, art. 54 – "
            "https://ambiente.regione.emilia-romagna.it/it/acque/consultazione/documenti/piano-di-tutela-delle-acque-2005/norme/titolo-iv/@@download/file")
_ER = {"emilia-romagna", "emilia romagna", "er"}


def _risposta(metodo: str, mensile: list[float], da_confermare: bool, avvisi: list[str], fonte: str, **altro) -> dict:
    return {"metodo": metodo, "mensile": [round(v, 6) for v in mensile], "annuo": round(sum(mensile) / 12, 6),
            "da_confermare": da_confermare, "avvisi": avvisi, "fonte": fonte, **altro}


def ripiego(q_media: float, r: dict | None = None, motivo: str = "regola regionale non disponibile") -> dict:
    d = (r or regole())["deflusso_ecologico"]
    f = float(d["ripiego_frazione"])
    return _risposta(f"ripiego {f:.0%} della portata media naturale", [f * q_media] * 12, False,
                     [f"{motivo}: deflusso ecologico al {f:.0%} della portata media ({d['ripiego_nota']})"],
                     "decisione di Paolo del 18/12/2026 (ID5): 20 % della portata media fuori dall'Emilia-Romagna",
                     frazione=f)


def emilia_romagna(q_media: float, area_km2: float, r: dict | None = None, *, quota_media_m: float | None = None,
                   affluente_po: bool | None = None, corso: str | None = None) -> dict:
    """DMV/DE secondo il PTA Emilia-Romagna 2005, art. 54 (vedi il commento del modulo)."""
    e = (r or regole())["deflusso_ecologico"]["emilia_romagna"]
    avvisi: list[str] = []
    nome = (corso or "").strip().lower()
    for ecc in e.get("eccezioni", []):
        if not ecc.get("attiva", True) or not nome:
            continue
        if (nome == ecc["corso"] or nome.split()[-1] == ecc["corso"]) and area_km2 >= float(ecc.get("area_min_km2", 0)):
            ci = float(ecc["valore_m3s"]) if "valore_m3s" in ecc else float(ecc["frazione_qm"]) * q_media
            mensile = [ci * e["M"] * e["Z"] * e["A"] * t for t in e["T"]]
            return _risposta(f"PTA ER art. 54 c. 4 ({ecc['corso'].capitalize()})", mensile, False,
                             ["valore fisso della norma per questo corso d'acqua"], FONTE_ER, k=None, dmv_ci=ci)
    if affluente_po is None:
        affluente_po = bool(e["affluente_po_ignoto"])
        avvisi.append("non si sa se è un affluente emiliano del Po: usato ko = "
                      f"{e['ko_affluenti_po'] if affluente_po else e['ko_altri']}")
    ko = float(e["ko_affluenti_po"] if affluente_po else e["ko_altri"])
    minimo = 0.0
    if area_km2 < float(e["soglia_piccoli_km2"]):
        montano = None if quota_media_m is None else quota_media_m > float(e["quota_montana_m"])
        if montano is None:
            montano = e["quota_ignota"] == "montano"
            avvisi.append(f"quota media del bacino non nota: assunto bacino {'montano' if montano else 'collinare'}")
        if montano:
            k, comma = float(e["k_montani"]), "c. 2 (bacino < 50 km², montano)"
        else:
            k, comma, minimo = ko, "c. 2 (bacino < 50 km², collinare)", float(e["minimo_collinari_m3s"])
    else:
        k, comma = ko - float(e["coeff_area"]) * area_km2, "c. 3"
        if k <= 0:
            avvisi.append(f"k = ko − 2,24·10⁻⁵·S non positivo per S = {area_km2:.0f} km²: serve il valore dell'atto "
                          "regionale per questo corpo idrico; uso il ripiego")
            out = ripiego(q_media, r, "formula regionale fuori campo")
            out["avvisi"] = avvisi + out["avvisi"]
            return out
    ci = max(k * q_media, minimo)
    mensile = [ci * e["M"] * e["Z"] * e["A"] * t for t in e["T"]]
    if all(float(e[x]) == 1.0 for x in ("M", "Z", "A")) and all(float(t) == 1.0 for t in e["T"]):
        avvisi.append("parametri M, Z, A, T posti a 1 (la norma li fa fissare con indagini sul corpo idrico): "
                      "da completare dalla DGR 2067/2015 (Allegato D, DMV di riferimento) e dal disciplinare")
    if minimo and ci == minimo:
        avvisi.append("vale il limite minimo di deflusso di 50 l/s")
    return _risposta(f"PTA ER art. 54 {comma}: DMV = k·Qm·M·Z·A·T, k = {k:.4f}", mensile, False, avvisi, FONTE_ER,
                     k=k, dmv_ci=ci)


def deflusso_ecologico(q_media: float, area_km2: float, regione: str | None, r: dict | None = None, **kw) -> dict:
    """DE mese per mese (12 valori, m³/s, gennaio→dicembre) per la regione del nodo.
    `kw`: quota_media_m, affluente_po, corso (solo Emilia-Romagna)."""
    if (regione or "").strip().lower() in _ER:
        return emilia_romagna(q_media, area_km2, r, **kw)
    return ripiego(q_media, r)
