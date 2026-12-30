"""Casi di riferimento **sintetici** (nessun dato reale): meteo, curve e ingressi inventati, risultati del gemello Python.

    python casi/genera.py         riscrive serie_sintetiche.csv e i casi *.json
Le prove controllano che pagina (JS), Python ed Excel diano gli stessi numeri."""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import numpy as np

QUI = Path(__file__).resolve().parent
sys.path.insert(0, str(QUI.parent))
from fv import calcolo, motore  # noqa: E402

SERIE = QUI / "serie_sintetiche.csv"
ORE_PROVA = [10, 500, 1500, 2067, 2070, 2500, 2508, 3300, 3444, 3445, 3450, 4000, 4500, 4501, 4502, 4600, 4836, 5001, 5005, 5304, 5500, 6300, 6636, 7178, 7180, 7500, 8100, 8300, 8412, 8700]


def scrivi_serie():
    """Radiazione di Haurwitz con nuvole a caso, in ora solare (UTC+1); consumi di un ufficio e di una comunità, con ore mancanti."""
    rng = np.random.default_rng(20)
    cal = motore.Calendario(2026, ora_legale=False)
    alt, _, _ = motore.sole(cal.jd, 44.06, 12.57)
    cz = np.sin(np.radians(np.maximum(alt, 0)))
    sereno = np.where(cz > .01, 1098 * cz * np.exp(-.057 / np.maximum(cz, .01)), 0)
    g = np.arange(365)
    cielo = np.clip(rng.beta(2.2, 1.1, 365) * (0.86 + 0.14 * np.sin(2 * np.pi * (g - 100) / 365)) + .1, .12, 1)
    k = np.clip(np.repeat(cielo, 24) * rng.normal(1, .12, 8760), .05, 1.02)
    ghi = np.round(sereno * k)
    dhi = np.round(np.minimum(ghi, ghi * np.clip(1.15 - .95 * k, .12, 1)))
    t = np.round(14 - 10 * np.cos(2 * np.pi * (np.arange(8760) / 24 - 20) / 365) - 4 * np.cos(2 * np.pi * (cal.ora - 3) / 24) + np.repeat(rng.normal(0, 2.5, 365), 24), 1)
    civ = motore.Calendario(2026, festivi=["01-01", "12-25", "12-26", "08-15"])
    lavoro = (civ.tipo == 0) & (civ.ora >= 8) & (civ.ora < 19)
    curva = np.round((12 + 60 * lavoro) * rng.normal(1, .1, 8760) * civ.fisiche, 2)
    manca = rng.random(8760) < .01
    manca[24 * 40:24 * 46] = True                  # sei giorni di febbraio
    membri = np.round((25 + 45 * np.isin(civ.ora, [7, 8, 12, 13, 19, 20, 21, 22])) * rng.normal(1, .15, 8760) * civ.fisiche, 2)
    with open(SERIE, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";", lineterminator="\n")
        w.writerow(["ghi", "dhi", "t", "curva_consumi", "curva_membri"])
        for h in range(8760):
            w.writerow([int(ghi[h]), int(dhi[h]), t[h], "" if manca[h] and civ.fisiche[h] else curva[h], membri[h]])


def leggi_serie(scelte: list[str]) -> dict:
    """scelte: «meteo» (ora solare), «utc» (la stessa serie spostata in UTC), «senza_diffusa», «buchi_t», «curva», «membri», «quarti»."""
    m = np.genfromtxt(SERIE, delimiter=";", skip_header=1)
    if "utc" in scelte:
        m[:, :3] = np.roll(m[:, :3], -1, axis=0)
    if "buchi_t" in scelte:
        m[3000:3400, 2] = np.nan
    s = {"irradianza": m[:, 0], "irradianza_diffusa": None if "senza_diffusa" in scelte else m[:, 1], "temperatura": m[:, 2]}
    if "curva" in scelte:
        s["curva_consumi"] = m[:, 3]
    if "membri" in scelte:
        s["curva_membri"] = m[:, 4]
    if "quarti" in scelte:                         # curva quartoraria inventata: forma che cambia da un'ora all'altra, buchi vuoti, qualche ora a zero
        forma = 1 + .5 * np.sin(np.arange(8760)[:, None] * 1.7 + np.array([0, 1.4, 2.9, 4.1]))
        forma[200:240] = 0
        q = m[:, [3]] * forma / np.maximum(forma.sum(1, keepdims=True), 1e-9)
        s |= {f"curva_quarto_{j + 1}": q[:, j] for j in range(4)}
    return s


def mf(f1, f2, f3):
    return [f1, f2, f3]


# modulo sempre esplicito: i casi non cambiano se cambia il valore di partenza del catalogo
CASI = {
    "1_ospedale_rid": ("Ente pubblico, consumo annuo con profilo, 350 kWp a sud, ritiro dedicato", ["meteo"],
        dict(anno=2026, gamma=-.29, noct=43, riferimento_orario_meteo="solare", consumo_annuo=1200000, prezzo_f1=.21, prezzo_f2=.2, prezzo_f3=.17, prezzo_zonale=80, costi_fissi=1000)),
    "2_casa_batteria": ("Casa, due falde est-ovest, batteria in alternata, carichi spostati, scaldacqua, detrazione", ["meteo"],
        dict(anno=2026, riferimento_orario_meteo="solare", tipo_soggetto="abitazione_principale", potenza_kwp=3, inclinazione=20, azimut=-90, ombre=4, potenza_kwp_2=3, inclinazione_2=20, azimut_2=90,
             ombre_2=8, gamma=-.37, noct=45, dc_ac=1.1, fornitura="monofase", inverter_fase="monofase", cavo_lunghezza=25, cavo_sezione=10, albedo=[.6, .4] + [.2] * 9 + [.5], consumo_annuo=4200, profilo_f="abitazione",
             quota_spostabile=15, potenza_spostabile=1.5, diverter="scaldacqua_pdc", acs_giorno=6, diverter_kw=.6, costo_diverter=400, capacita=10, soc_minimo=5, riserva_emergenza=20, prezzo_f1=.24,
             limite_immissione=4, zona_incentivi="nord", degrado_batteria=2.5, costo_connessione=120)),
    "3_scuola_cer": ("Scuola, consumi per fascia con un mese mancante, comunità energetica con curva dei membri, obbligo di nuova costruzione", ["meteo", "membri"],
        dict(anno=2027, gamma=-.29, noct=43, riferimento_orario_meteo="solare", potenza_kwp=120, inclinazione=10, azimut=15, modo_consumi="automatico", scelta_inverter="ottimizzata", profilo_f="scuola",
             consumi_f1=[5200, 5100, 4900, 3900, 3800, 2100, 900, 500, 3600, None, 5000, 4300], consumi_f2=[1300, 1250, 1300, 1100, 1000, 700, 500, 450, 1000, 1200, 1300, 1250], consumi_f3=[1900, 1700, 1850, 1700, 1600, 1500, 1500, 1600, 1500, 1650, 1800, 2100],
             prezzo_f1=.22, prezzo_f3=.19, scenario="cer", prezzi_zonali_mf=mf([120, 110, 80, 60, 55, 60, 70, 75, 85, 95, 115, 125], [125, 118, 95, 80, 75, 82, 90, 95, 100, 108, 120, 130], [105, 100, 85, 65, 58, 62, 72, 78, 84, 92, 104, 110]),
             configurazione="gruppo", valorizzazione_gruppo=.6, contributo=20, quota_enti_esenti=30, quota_produttore=70, n_consumatori=12, zona_incentivi="nord", data_esercizio="2027-03-01", data_adesione="2028-09-15",
             obbligo_attivo="si", tipo_intervento="nuova_costruzione", superficie_pianta=900, costi_cer=150)),
    "4_impresa_curva_dc": ("Impresa, curva di carico con ore mancanti riempite dalle bollette, batteria in continua, limite di immissione, taglio dei picchi, iperammortamento, debito, terzo", ["utc", "senza_diffusa", "curva", "quarti"],
        dict(anno=2026, gamma=-.29, noct=43, riferimento_orario_meteo="utc", tipo_soggetto="impresa", potenza_kwp=150, potenza_kwp_2=50, inclinazione_2=15, azimut_2=-60, dc_ac=1.5, perdita_distacchi=5, modo_consumi="automatico", profilo_f="ufficio",
             consumi_f1=[None, 15500] + [None] * 10, consumi_f2=[None, 5200] + [None] * 10, consumi_f3=[None, 4300] + [None] * 10, capacita=120, potenza_batteria=50, accoppiamento="dc", limite_immissione=60,
             potenza_impegnata=70, taglio_picchi="si", quota_potenza=40, prezzo_f1=.19, prezzo_f2=.2, prezzo_f3=.16, scenario="mercato", prezzo_mercato_f1=.07, prezzo_mercato_f2=.09, iper="si", quota_debito=60, tasso_debito=5,
             terzo="si", ppa_quota_max=80, ppa_prezzi_ipotesi=[[.12, None], [.13, None], [.11, None]], affitto_tetto=1500, inflazione=1.8, crescita_prezzo=.5, fattore_consumi=1.05)),
    "5_ssp_media": ("Scambio sul posto già attivo, curva con ore mancanti riempite con la media, moduli bifacciali, Hay-Davies, senza ora legale", ["meteo", "curva"],
        dict(anno=2025, gamma=-.29, noct=43, riferimento_orario_meteo="solare", ora_legale="no", tipo_soggetto="ente_non_commerciale", potenza_kwp=100, inclinazione=35, trasposizione="haydavies", bifaccialita=.7, modo_consumi="curva",
             metodo_ore_mancanti="media_misurata", prezzo_f1=.2, scenario="ssp", prezzo_zonale=70, pun=110, ssp_prima_firma="2018-05-10", data_esercizio="2026-01-01", crescita_prezzo=-1, crescita_prezzo_immessa=-2, festivo_4_ottobre="si")),
    "6_terra_ferx_pdc": ("Impianto a terra da 900 kWp, tariffa per nuovi impianti, pompa di calore, mesi chiusi, anno bisestile, 30 anni", ["meteo", "buchi_t"],
        dict(anno=2028, gamma=-.29, noct=43, riferimento_orario_meteo="solare", tipo_soggetto="impresa", potenza_kwp=900, inclinazione=25, azimut=-10, posa="terra", dc_ac=1.35, consumo_annuo=700000, profilo_f="industria", mesi_chiusi=[None] * 7 + [1] + [None] * 4,
             temperatura_mensile=[4, 5, 9, 13, 18, 22, 25, 25, 20, 15, 10, 5], pdc_fabbisogno=300000, pdc_scop=3.2, capacita=500, prezzo_f1=.17, prezzo_f2=.18, prezzo_f3=.15, scenario="ferx", ferx_amianto="si", zona_incentivi="centro",
             prezzo_zonale=65, contributo=10, vita=30, valore_residuo=5, costo_smaltimento=15, quota_revisione=2, altro_beneficio=3000, altro_beneficio_anni=5, obbligo_attivo="si", tipo_intervento="ristrutturazione_1", superficie_pianta=2500)),
}


def semplice(x):
    if isinstance(x, dict):
        return {k: semplice(y) for k, y in x.items()}
    if isinstance(x, (list, tuple, np.ndarray)):
        return [semplice(y) for y in x]
    return float(x) if isinstance(x, (np.floating, float)) else int(x) if isinstance(x, np.integer) else x


def attesi(valori, scelte):
    r = calcolo.calcola(valori, leggi_serie(scelte))
    e, b = r["economia"], r["b"]
    out = {"anno": {**{n: b["e"][k] for n, k in (("produzione", "P"), ("consumo", "C"), ("autoconsumo", "A"), ("immissione", "I"), ("prelievo", "R"), ("picco_consumo", "maxC"), ("picco_prelievo", "maxR"), ("picco_immissione", "maxI"))},
                    "da_batteria": b["sca"].sum(), "scaldacqua": b["q"].sum(), "tagliata": (b["Tinv"] + b["Tlim"]).sum(), "recuperata": b["carT"].sum(), "cicli": b["cicli"], "resa": r["resa"], "pr": r["pr"], "potenza_ac": r["p"]["pac"]},
           "mesi": r["mesi"], "economia": {k: e[k] for k in ("investimento", "risparmio_1", "ricavi_1", "costi_1", "van", "tir", "tir_reale", "pbt", "pbt_attualizzato", "lcoe", "tirm", "indice_profitto", "benefici_costi", "rendita_annua", "roi", "tir_progetto", "llcr", "dscr_minimo", "co2_vita", "flussi")},
           "terzo": r["terzo"], "potenza_minima": r["potenza_minima"], "taglie": r["taglie"], "dc_ac": r["dc_ac"], "capacita": r["capacita"], "capacita_suggerita": r["suggerita"], "batteria": r.get("batteria"),
           "sensibilita": r["sensibilita"], "scenari": r["scenari"],
           "ore": {"indici": ORE_PROVA, **{n: b[k][ORE_PROVA] for n, k in (("produzione", "P"), ("consumo", "C"), ("autoconsumo", "A"), ("immissione", "I"), ("prelievo", "R"), ("soc", "soc"))}}}
    return semplice(out)


def main():
    scrivi_serie()
    for nome, (descr, scelte, valori) in CASI.items():
        d = {"nome": nome, "descrizione": descr, "nota": "Dati sintetici: nessun edificio, consumo o prezzo reale.", "serie": scelte, "valori": valori, "attesi": attesi(valori, scelte)}
        (QUI / f"{nome}.json").write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        a, e = d["attesi"]["anno"], d["attesi"]["economia"]
        print(f"{nome}: {a['produzione']:.0f} kWh, autoconsumo {100 * a['autoconsumo'] / a['produzione']:.1f} %, VAN {e['van']:.0f}, TIR {e['tir']}, rientro {e['pbt']}")


if __name__ == "__main__":
    main()
