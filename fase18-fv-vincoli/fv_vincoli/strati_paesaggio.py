"""Strati dei gruppi «paesaggio» e «beni_culturali» della fase 18 (agente A, 30/11/2026).

Fonte principale: il **SITAP** del Ministero della cultura (https://sitap.cultura.gov.it/, servizio WFS
https://sitap.cultura.gov.it/geoserver/wfs), che espone in un solo GeoServer:

- i vincoli dell'**art. 136** del D.Lgs. 42/2004 (decreti ex L. 1497/1939 e L. 431/1985) di tutta Italia (`v1497`);
- alcune categorie dell'**art. 142** di tutta Italia (fasce di 150 m dei corsi d'acqua, boschi della banca dati
  VAS-VIA, zone oltre i 1.200/1.600 m, zone umide, vulcani, usi civici puntuali, parchi);
- copie (`sitap_ws_clone`) e rimandi (`sitap_wms_bounce`) degli strati dei **piani paesaggistici regionali** dove la
  Regione li ha dati al Ministero (Puglia, Basilicata, Campania, Calabria, Lazio, Sardegna, Toscana, Lombardia,
  Piemonte, Veneto, Friuli Venezia Giulia, Umbria, Liguria, Abruzzo, Marche, Emilia-Romagna);
- i beni culturali di **Vincoli in Rete** (punti, con la classe «di interesse culturale» per quelli dichiarati) e le
  aree archeologiche vincolate; i siti UNESCO con le zone tampone.

Il SITAP stesso avverte che la sua cartografia è un supporto ricognitivo, «a cui non può essere attribuita valenza di
tipo certificativo»; la licenza dei dati **non è dichiarata** → nel registro `mostrabile = false` (decisione del 20/11 per
Terna): si usano per le elaborazioni e la relazione cita la fonte, ma le geometrie non si servono alla mappa.

In più la fascia costiera di 300 m (art. 142 c. 1 a) **ricostruita** dalle terre emerse di OpenStreetMap (ODbL), per le
Regioni che non l'hanno data al SITAP: è segnata «da verificare» (non tiene conto delle esclusioni del c. 2).
"""
from __future__ import annotations

import logging
import math
from pathlib import Path

from .strati_ambiente import (OSM_TERRE, SITAP_WFS, Fonte, griglia, leggi_grezzi, proietta, ripara, valuta_strati)

log = logging.getLogger("fv_vincoli.strati_paesaggio")

NON_DICH = "non dichiarata (SITAP, MiC)"


def _s(strato: str, layer: str, tipo: str, regione: str = "", **k) -> Fonte:
    """Fonte del SITAP: licenza non dichiarata → mai mostrata."""
    k.setdefault("licenza", NON_DICH)
    k.setdefault("mostrabile", False)
    return Fonte(strato, "geoserver", SITAP_WFS, layer, tipo, regione, **k)


def _regionali(strato: str, tipo: str, voci: list[tuple[str, str]]) -> list[Fonte]:
    return [_s(strato, ("sitap_" + l) if not l.startswith("sitap_") else l, tipo, reg) for reg, l in voci]


# ---------------------------------------------------------------------------------------------------- gruppo paesaggio
P136 = "art. 136 – notevole interesse pubblico"
FONTI_PAESAGGIO: list[Fonte] = [
    _s("paesaggio_136", "sitap_public:wms_sitap_v1497_pol", P136),
    _s("paesaggio_136", "sitap_public:wms_sitap_v1497_lin", P136 + " (linea)"),
    _s("paesaggio_136", "sitap_public:wms_sitap_v1497_pun", P136 + " (punto)"),
    *_regionali("paesaggio_136", P136, [
        ("Puglia", "ws_clone:PUGLIA_art_136_upd_20253010"), ("Basilicata", "ws_clone:Basilicata_Art136"),
        ("Campania", "ws_clone:CAMPANIA_art_136_vigenti_last_release"), ("Lazio", "ws_clone:LAZIO_art_136_c_d"),
        ("Abruzzo", "ws_clone:abruzzo_art136_pol"), ("Calabria", "ws_clone:calabria_art136"),
        ("Liguria", "ws_clone:liguria_art136_bellInsieme"), ("Liguria", "ws_clone:liguria_art136_bellSingole"),
        ("Lombardia", "ws_clone:lombardia_art136_perimetri"), ("Toscana", "ws_clone:toscana_art136"),
        ("Umbria", "ws_clone:UMBRIA_Beni_Paesaggistici_art136"),
        ("Friuli Venezia Giulia", "ws_clone:FVG_Perimetri_Beni_tutelati_art_136_Dlgs_42_2004"),
        ("Piemonte", "ws_clone:PIEMONTE_bene_ex_L_1497_39_poligoni"), ("Piemonte", "ws_clone:PIEMONTE_bene_ex_DDMM_1_8_1985"),
        ("Piemonte", "ws_clone:PIEMONTE_bene_ex_dlgs_42_2004_artt_138_141"), ("Sardegna", "ws_clone:SARDEGNA_art_136"),
        ("Emilia-Romagna", "ws_clone:emiliaromagna_art_136_poligonali")]),

    # art. 142 c. 1 a, b, c: coste, laghi, corsi d'acqua
    _s("paesaggio_142_acque", "sitap_public:aree_di_rispetto", "art. 142 c. 1 c – corsi d'acqua, 150 m"),
    Fonte("paesaggio_142_acque", "osm_costa", OSM_TERRE, "", "art. 142 c. 1 a – costa 300 m (ricostruita, da verificare)",
          licenza="ODbL 1.0 (© OpenStreetMap contributors)", mostrabile=True,
          nota="fascia di 300 m dalla linea di costa di OpenStreetMap; non considera le esclusioni del c. 2"),
    *_regionali("paesaggio_142_acque", "art. 142 c. 1 c – corsi d'acqua, 150 m", [
        ("Puglia", "ws_clone:PUGLIA_fiumi-torrenti-acque_pubbliche_150m"), ("Basilicata", "ws_clone:BASILICATA_art142_c_fiumi"),
        ("Campania", "ws_clone:CAMPANIA_art_142_c_fiumi"), ("Friuli Venezia Giulia", "ws_clone:FVG_art_142_c_1_c_aree_rispetto_fiumi"),
        ("Lazio", "ws_clone:LAZIO_art_142_fascia_150m_fiumi"), ("Piemonte", "ws_clone:PIEMONTE_art_142_fascia_150m_fiumi"),
        ("Sardegna", "ws_clone:SARDEGNA_art_142_fascia_150m_fiumi"), ("Calabria", "ws_clone:calabria_art142_corsi_acqua"),
        ("Lombardia", "ws_clone:lombardia_142_rispetto_fiumi"), ("Toscana", "ws_clone:toscana_art142_rispetto_fiumi"),
        ("Marche", "wms_bounce:MARCHE_art_142_c_fiumi"), ("Veneto", "wms_bounce:VENETO_art_142_new_c_fiumi"),
        ("Emilia-Romagna", "ws_clone:emiliaromagna_art_142_c_1_c_aree_rispetto_fiumi")]),
    *_regionali("paesaggio_142_acque", "art. 142 c. 1 b – laghi, 300 m", [
        ("Puglia", "ws_clone:puglia_art_142_c_1_b_territori_contermini_laghi"),
        ("Basilicata", "ws_clone:BASILICATA_art142_b_laghi_buffer"), ("Campania", "ws_clone:CAMPANIA_art_142_b_laghi"),
        ("Friuli Venezia Giulia", "ws_clone:FVG_art_142_c_1_b_aree_rispetto_laghi"),
        ("Lazio", "ws_clone:LAZIO_art_142_c_1_b_aree_rispetto_laghi"),
        ("Piemonte", "ws_clone:PIEMONTE_art_142_territori_contermini_laghi"),
        ("Sardegna", "ws_clone:SARDEGNA_art_142_territori_contermini_laghi"), ("Calabria", "ws_clone:calabria_art142_laghi"),
        ("Lombardia", "ws_clone:lombardia_142_rispetto_laghi"), ("Toscana", "ws_clone:toscana_art142_rispetto_laghi"),
        ("Veneto", "ws_clone:VENETO_art.142_lett b_BUFFER 300m_LAGHI"), ("Marche", "wms_bounce:MARCHE_art_142_b_laghi"),
        ("Emilia-Romagna", "wms_bounce:emiliaromagna_art_142_c_1_b_territori_contermini_laghi")]),
    *_regionali("paesaggio_142_acque", "art. 142 c. 1 a – costa 300 m", [
        ("Puglia", "ws_clone:PUGLIA_territori_costieri_300m"), ("Basilicata", "ws_clone:basilicata_art_142_c_1_a_territori_costieri"),
        ("Campania", "ws_clone:CAMPANIA_art_142_a_coste"), ("Lazio", "ws_clone:LAZIO_art_142_c_1_a_territori_costieri"),
        ("Sardegna", "ws_clone:SARDEGNA_art_142_territori_costieri_300m"), ("Calabria", "ws_clone:calabria_142_territori_costieri"),
        ("Toscana", "ws_clone:toscana_art142_territori_costieri"), ("Marche", "wms_bounce:MARCHE_art_142_a_coste"),
        ("Veneto", "wms_bounce:VENETO_art_142_new_a_coste"),
        ("Emilia-Romagna", "wms_bounce:emiliaromagna_art_142_c_1_a_territori_costieri")]),

    # art. 142 c. 1 g: boschi
    _s("paesaggio_142_boschi", "sitap_ws:vw_vasvia_boschi", "art. 142 c. 1 g – boschi"),
    *_regionali("paesaggio_142_boschi", "art. 142 c. 1 g – boschi", [
        ("Basilicata", "ws_clone:BASILICATA_art142_g_boschi"), ("Campania", "ws_clone:CAMPANIA_art_142_g_boschi"),
        ("Friuli Venezia Giulia", "ws_clone:FVG_art_142_c_1_g_boschi"), ("Lazio", "ws_clone:LAZIO_art142_g_boschi"),
        ("Sardegna", "ws_clone:SARDEGNA_art142_g_boschi"), ("Calabria", "ws_clone:calabria_142_boschi"),
        ("Lombardia", "ws_clone:lombardia_142_boschi_e_foreste"), ("Veneto", "wms_bounce:VENETO_art_142_new_g_boschi")]),

    # art. 142 c. 1 d, e: montagne e ghiacciai
    _s("paesaggio_142_montagne", "sitap_public:zone_altimetriche", "art. 142 c. 1 d – montagne oltre 1.600/1.200 m"),
    *_regionali("paesaggio_142_montagne", "art. 142 c. 1 d – montagne oltre 1.600/1.200 m", [
        ("Basilicata", "ws_clone:BASILICATA_art142_d_montagne"), ("Campania", "ws_clone:CAMPANIA_art_142_d_monti"),
        ("Friuli Venezia Giulia", "ws_clone:FVG_art_142_c_1_d_montagne"), ("Piemonte", "ws_clone:PIEMONTE_art_142_c_1_d_montagne"),
        ("Sardegna", "ws_clone:SARDEGNA_art_142_c_1_d_montagne"), ("Lombardia", "ws_clone:lombardia_142_montagne"),
        ("Toscana", "ws_clone:toscana_art142_montagne"), ("Veneto", "ws_clone:VENETO_montagne_1600m")]),
    *_regionali("paesaggio_142_montagne", "art. 142 c. 1 e – ghiacciai e circhi glaciali", [
        ("Piemonte", "ws_clone:PIEMONTE_art_142_c_1_e_circhi_glaciali"), ("Lombardia", "ws_clone:lombardia_142_ghiacciai"),
        ("Toscana", "ws_clone:toscana_art142_ghiacciai")]),

    # art. 142 c. 1 i: zone umide
    _s("paesaggio_142_umide", "sitap_ws:vw_vasvia_zone_umide", "art. 142 c. 1 i – zone umide"),
    *_regionali("paesaggio_142_umide", "art. 142 c. 1 i – zone umide", [
        ("Basilicata", "ws_clone:BASILICATA_art142_i_z_umide"), ("Campania", "ws_clone:CAMPANIA_art_142_i_zone_umide_ramsar"),
        ("Lazio", "ws_clone:LAZIO_142_zone_umide"), ("Sardegna", "ws_clone:SARDEGNA_art_142_zone_umide_DPR_448_76"),
        ("Calabria", "ws_clone:calabria_142_zone_umide"), ("Lombardia", "ws_clone:lombardia_142_zone_umide")]),

    # art. 142 c. 1 h: usi civici
    _s("paesaggio_142_usi_civici", "sitap_ws:tab_usi_civici", "art. 142 c. 1 h – usi civici (punto)"),
    *_regionali("paesaggio_142_usi_civici", "art. 142 c. 1 h – usi civici", [
        ("Campania", "ws_clone:CAMPANIA_art_142_h_usi_civici"), ("Friuli Venezia Giulia", "ws_clone:FVG_art_142_c_1_h_usi_civici"),
        ("Lazio", "ws_clone:LAZIO_142_usi_civici"), ("Calabria", "ws_clone:calabria_142_usi_civici_pol"),
        ("Calabria", "ws_clone:calabria_142_usi_civici_2_pol"), ("Umbria", "ws_clone:UMBRIA_Zone_interessate_da_usi_civici"),
        ("Veneto", "wms_bounce:VENETO_art_142_new_h_usi_civici")]),

    # art. 142 c. 1 l: vulcani
    _s("paesaggio_142_vulcani", "sitap_public:vulcani", "art. 142 c. 1 l – vulcani"),
    _s("paesaggio_142_vulcani", "sitap_ws_clone:CAMPANIA_art_142_l_vulcani", "art. 142 c. 1 l – vulcani", "Campania"),

    # art. 142 c. 1 m: zone di interesse archeologico
    _s("paesaggio_142_archeo", "sitap_ws:wms_sitap_v1497_pol_lettera_m", "art. 142 c. 1 m – interesse archeologico"),
    *_regionali("paesaggio_142_archeo", "art. 142 c. 1 m – interesse archeologico", [
        ("Puglia", "ws_clone:PUGLIA_142_c1_lett_m_zone_interesse_archeologico"),
        ("Basilicata", "ws_clone:BASILICATA_art142_m_interesse_archeo"),
        ("Campania", "ws_clone:CAMPANIA_art_142_m_zone_interesse_archeo_base"),
        ("Campania", "ws_clone:CAMPANIA_art_142_m_componenti_areali_archeo"),
        ("Friuli Venezia Giulia", "ws_clone:FVG_art_142_c_1_m_interesse_archeo"),
        ("Sardegna", "ws_clone:SARDEGNA_art_142_zone_interesse_archeo"),
        ("Veneto", "ws_clone:VENETO_art_142_c1_lett_m_zone_int_archeo")]),
]

# ---------------------------------------------------------------------------------------------------- beni culturali
VIR = "sitap_ws:tab_vir_v_geo_anagrafica_beni"
FONTI_BENI: list[Fonte] = [
    _s("beni_culturali_vincolati", VIR, "bene culturale dichiarato", seleziona="classe~interesse culturale"),
    _s("beni_culturali_vincolati", "sitap_ws_clone:Beni_monumentali_art_10_tutela_indiretta",
       "tutela indiretta (art. 45)"),
    _s("beni_culturali_vincolati", "sitap_ws_clone:BASILICATA_art_10_beni_monumentali", "bene monumentale (art. 10)",
       "Basilicata"),
    _s("beni_culturali_vincolati", "sitap_ws_clone:calabria_vincoli_archit_pol", "vincolo architettonico", "Calabria"),
    _s("beni_culturali_vincolati", "sitap_ws_clone:liguria_vincoli_architettonici_puntuali", "vincolo architettonico",
       "Liguria"),
    _s("beni_culturali_schedati", VIR, "bene culturale catalogato", seleziona="classe!~interesse culturale"),
    _s("aree_archeologiche", "sitap_ws:tab_vir_geo_aree_archeol_vincolate", "area archeologica vincolata"),
    _s("aree_archeologiche", "sitap_ws_clone:BASILICATA_art_10_beni_archeologici_aree", "bene archeologico (art. 10)",
       "Basilicata"),
    _s("aree_archeologiche", "sitap_ws_clone:calabria_vincoli_archeo_pol", "vincolo archeologico", "Calabria"),
    _s("aree_archeologiche", "sitap_ws_clone:liguria_vincoli_archeologici", "vincolo archeologico", "Liguria"),
    _s("aree_archeologiche", "sitap_ws_clone:liguria_vincoli_archeologici_puntuali", "vincolo archeologico (punto)",
       "Liguria"),
    _s("unesco", "sitap_ws:vw_unesco_sito", "sito"),
    _s("unesco", "sitap_ws:vw_unesco_buffer", "zona tampone"),
]


def fonti_gruppo(gruppo: str) -> list[Fonte]:
    if gruppo == "paesaggio":
        return FONTI_PAESAGGIO
    if gruppo == "beni_culturali":
        return FONTI_BENI
    raise ValueError(f"gruppo sconosciuto: {gruppo}")


# ---------------------------------------------------------------------------------------------------- costa ricostruita
def fascia_costiera(terre, bbox, larghezza_m: float = 300.0, passo: float = 0.05):
    """Fascia di `larghezza_m` metri verso terra dalla linea di costa, dai poligoni delle terre emerse (EPSG:4326).

    Per ogni cella della griglia: terra = unione delle terre nella cella allargata di ~1 km; mare = cella allargata −
    terra; fascia = terra ∩ (mare allargato di `larghezza_m`) ∩ cella. Il calcolo del margine si fa in EPSG:3035.
    Le celle sul bordo del riquadro richiedono che le terre siano state lette con un margine (si legge `bbox` + 0,02°)."""
    import shapely
    from pyproj import Transformer
    a = Transformer.from_crs(4326, 3035, always_xy=True)
    b = Transformer.from_crs(3035, 4326, always_xy=True)
    albero = shapely.STRtree(terre)
    m = 0.012                                            # ~1 km in gradi: più della fascia
    x0, y0, x1, y1 = bbox
    for i in range(math.floor(x0 / passo), math.floor(x1 / passo) + 1):
        for j in range(math.floor(y0 / passo), math.floor(y1 / passo) + 1):
            cella = shapely.box(i * passo, j * passo, (i + 1) * passo, (j + 1) * passo).intersection(shapely.box(*bbox))
            if cella.is_empty or cella.area == 0:
                continue
            larga = cella.buffer(m, join_style="mitre")
            idx = albero.query(larga, predicate="intersects")
            if len(idx) == 0:
                continue                                 # tutto mare
            terra = shapely.union_all([terre[k] if terre[k].is_valid else shapely.make_valid(terre[k])
                                       for k in idx]).intersection(larga)
            mare = larga.difference(terra)
            if mare.is_empty or mare.area < 1e-12:
                continue                                 # tutto terra
            T = proietta(terra, a)
            M = proietta(mare, a)
            # la proiezione può rendere non valide terra e mare (side location conflict sulla costa romagnola, 04/12/2026)
            T = T if T.is_valid else shapely.make_valid(T)
            M = M if M.is_valid else shapely.make_valid(M)
            f = T.intersection(M.buffer(larghezza_m, quad_segs=4))
            if f.is_empty:
                continue
            f = proietta(f, b).intersection(cella)
            f = ripara(f)
            if f is not None and shapely.get_dimensions(f) == 2:
                yield f


def elementi_costa(f: Fonte, cartella: Path, bbox=None):
    """Costruttore della fonte «osm_costa»: le terre si leggono solo nel riquadro dell'Italia (o di prova)."""
    from .strati_ambiente import ITALIA
    riq = tuple(bbox) if bbox else ITALIA
    largo = (riq[0] - 0.02, riq[1] - 0.02, riq[2] + 0.02, riq[3] + 0.02)
    terre = [g for _, g in leggi_grezzi(cartella, largo)]
    log.info("costa: %d poligoni di terre emerse letti", len(terre))
    if not terre:
        return
    for pezzo in fascia_costiera(terre, riq):
        for p in griglia(pezzo):
            yield p, "fascia costiera di 300 m (ricostruita da OpenStreetMap)", f.tipo, {"fonte_servizio": "osm_costa"}


COSTRUTTORI = {"osm_costa": elementi_costa}


# ---------------------------------------------------------------------------------------------------- valutazione
def valuta(terreno, ctx: dict) -> list[dict]:
    """Esiti degli strati dei gruppi «paesaggio» e «beni_culturali» (contratto § 4), con `effetto_prudente`, `letture`,
    `fasce` e `mostrabile` come in `strati_ambiente.valuta_strato`."""
    return valuta_strati(terreno, ctx, "strati_paesaggio")


# ---------------------------------------------------------------------------------------------------- comandi
# Interfaccia di `python -m fv_vincoli scarica|costruisci` dell'agente E: `modulo.scarica(dest)`, `modulo.costruisci(dest)`.
def scarica(dest: Path | None = None, *, gruppi=("paesaggio", "beni_culturali"), bbox=None, lavoro: Path | None = None,
            strati=None) -> dict:
    """Scarica i grezzi dei gruppi «paesaggio» e «beni_culturali» (dest non serve: c'è per l'interfaccia comune)."""
    from .strati_ambiente import LAVORO, comando_scarica
    return {g: comando_scarica(g, bbox, lavoro or LAVORO, strati) for g in gruppi}


def costruisci(dest: Path | None = None, *, gruppi=("paesaggio", "beni_culturali"), bbox=None,
               lavoro: Path | None = None, strati=None, pulisci: bool = False) -> dict:
    """Costruisce gli archivi dei gruppi «paesaggio» e «beni_culturali» in `dest` (predefinita CARTELLA)."""
    from .strati_ambiente import CARTELLA, LAVORO, comando_costruisci
    return {g: comando_costruisci(g, bbox, lavoro or LAVORO, Path(dest or CARTELLA), strati, pulisci) for g in gruppi}
