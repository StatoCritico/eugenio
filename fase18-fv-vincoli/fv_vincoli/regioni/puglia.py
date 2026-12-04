"""Puglia (tappa 3b, 01/12/2026): strati dal SIT Puglia (ArcGIS REST https://webapps.sit.puglia.it/arcgis/rest/services)
e dal portale dei dati aperti (dati.puglia.it). Ricerca, licenze e prove: ../../ricerche/T3b_basilicata_puglia_umbria.md.

| id                          | fonte                                                         | licenza          | mostrabile |
|-----------------------------|---------------------------------------------------------------|------------------|------------|
| pug_pptr_bp_136             | PPTR, beni paesaggistici art. 136 (ultimo aggiornamento DGR)   | IODL 2.0         | sì         |
| pug_pptr_bp_142             | PPTR, beni paesaggistici art. 142                              | IODL 2.0         | sì         |
| pug_pptr_ucp_esclude        | PPTR, UCP dove le NTA dichiarano non ammissibili gli impianti FER (FV a terra) | IODL 2.0 | sì |
| pug_pptr_ucp_condiziona     | PPTR, UCP con FV a terra ammesso solo a condizioni / da accertamento (art. 91) | IODL 2.0 | sì |
| pug_pptr_ucp_segnala        | PPTR, UCP senza misure specifiche per gli impianti FER (condiziona: accertamento art. 89, DF) | IODL 2.0 | sì |
| pug_pptr_vincolo_idrogeologico | PPTR, UCP «Vincolo idrogeologico»                           | IODL 2.0         | sì         |
| pug_rr24_non_idonee         | R.R. 24/2010, aree non idonee FER (senza il PAI)               | non dichiarata   | no         |
| pug_pai_alluvioni_ap/mp/bp  | PAI (UoM Puglia e Bradano) nel servizio FERAreeNonIdonee       | non dichiarata   | no         |
| pug_pai_rischio             | idem, aree a rischio R1–R4                                     | non dichiarata   | no         |
| pug_sin                     | SIT, perimetri dei SIN in Puglia                               | non dichiarata   | no         |
| pug_impianti_fer_2122       | Censimento impianti FER (DGR 2122/2012): FV, eolico, biomasse  | non dichiarata   | no (solo numeri) |
| pug_incendi_eventi          | dati.puglia.it, incendi di bosco, macchia e canneti 2017–2024 (punti) | CC BY 4.0 | sì    |

Uso sull'host:
    python -m fv_vincoli.regioni.puglia scarica [--dest DIR] [--solo id …] [--bbox lon0 lat0 lon1 lat1]
    python -m fv_vincoli.regioni.puglia ripartisci-ucp [--dest DIR]    # dal vecchio pug_pptr_ucp.sqlite, senza rete
    python -m fv_vincoli scarica --modulo regioni.puglia

Ulteriori contesti (UCP, decisione di Paolo del 02/12/2026): un solo scarico dal SIT, poi tre archivi secondo l'effetto
delle NTA del PPTR sul fotovoltaico a terra (tabella `UCP_CONTESTI`, ricerca in ../../ricerche/UCP_PPTR_Puglia.md).
`--solo pug_pptr_ucp` vale ancora e costruisce i tre archivi.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import logging
import re
import sqlite3
import sys
from pathlib import Path

from .. import DATI
from ..archivio import bbox_allargato, cerca, in_metri
from . import (arcgis_features, arcgis_strati, client, costruisci_strato, costruisci_tutti, norm, righe_da_feature,
               strati_modulo, valuta as valuta_regione)

log = logging.getLogger(__name__)
MODULO = "regioni.puglia"
REGIONE = "Puglia"

SIT = "https://webapps.sit.puglia.it/arcgis/rest/services"
PPTR = f"{SIT}/Operationals/PPTR_APPROVATO/MapServer"
FER_NON_IDONEE = f"{SIT}/Operationals/FERAreeNonIdonee/MapServer"
IMPIANTI_2122 = f"{SIT}/Operationals/ImpiantiFERDGR2122/MapServer"
SIN = f"{SIT}/Operationals/SIN/MapServer/0"
INCENDI_CSV = ("https://dati.puglia.it/ckan/dataset/0f421c6e-0249-4e0e-b8a6-572a409a0458/resource/"
               "be366946-997e-41a9-a8b6-c953f237c677/download/dataset-incendi-vito-martella.csv")

# nomi degli strati dentro il gruppo «PPTR aggiornato alla DGR …» più recente (prova del 01/12/2026: DGR 1155/2026)
BP_136 = {"Immobili e aree di notevole interesse pubblico"}
BP_142 = {"Territori costieri": "art. 142 c. 1 lett. a – territori costieri",
          "Aree contermini ai laghi": "art. 142 c. 1 lett. b – territori contermini ai laghi",
          "Fiumi e torrenti, acque pubbliche": "art. 142 c. 1 lett. c – fiumi, torrenti, acque pubbliche",
          "Boschi": "art. 142 c. 1 lett. g – boschi",
          "Zone umide Ramsar": "art. 142 c. 1 lett. i – zone umide Ramsar",
          "Parchi e riserve": "art. 142 c. 1 lett. f – parchi e riserve",
          "Zone gravate da usi civici validate": "art. 142 c. 1 lett. h – usi civici (validate)",
          "Zone gravate da usi civici": "art. 142 c. 1 lett. h – usi civici",
          "Zone di interesse archeologico": "art. 142 c. 1 lett. m – zone di interesse archeologico"}
VINCOLO = {"Vincolo idrogeologico"}
NON_UCP = {"Figure", "Ambiti", "Luoghi panoramici", "Strade a valenza paesaggistica", "Strade panoramiche"}

# Ulteriori contesti (UCP) per tipo: nome dello strato del SIT (senza « (poligoni)») → (chiave, articolo delle NTA,
# effetto sul fotovoltaico a terra nella lettura «norma», certezza). Decisione di Paolo del 02/12/2026; testo delle NTA
# (elaborato 2, febbraio 2015) e dell'elaborato 4.4.1 parte seconda letti il 02/12/2026: vedi ricerche/UCP_PPTR_Puglia.md.
#   esclude    → le misure di salvaguardia dichiarano non ammissibili gli impianti per la produzione di energia, salvo
#                quelli dell'elaborato 4.4.1 parte seconda, che per il FV ammette solo moduli sugli edifici e moduli a
#                terra fino a 3 kW (in pochi contesti 20 o 200 kW): un impianto FV a terra non ci rientra;
#    condiziona → nessun divieto esplicito per gli impianti, ma accertamento di compatibilità paesaggistica (art. 91) con
#                condizioni (nella lettura «prudente» esclude);
#    segnala    → nessuna misura di salvaguardia per gli impianti (solo indirizzi e direttive; l'accertamento dell'art.
#                89 c. 1 lett. b.1 resta per ogni modifica dello stato dei luoghi negli UCP). È il nome dell'archivio
#                `pug_pptr_ucp_segnala`, ma dal 02/12/2026 lo strato «condiziona» in tutte e due le letture, per legge
#                (accertamento art. 89: decisione di Paolo, DF, al posto di D19.3).
UCP_CONTESTI = {
    # 6.1.1 componenti geomorfologiche
    "Versanti": ("versanti", "NTA art. 53 c. 2 lett. a5", "esclude", "alta"),
    "Lame e gravine": ("lame_gravine", "NTA art. 54 c. 2 lett. a6", "esclude", "alta"),
    "Grotte": ("grotte", "NTA art. 55 c. 2 lett. a5", "esclude", "alta"),
    "Geositi (fascia tutela)": ("geositi", "NTA art. 56 c. 2 lett. a5", "esclude", "alta"),
    "Inghiottitoi": ("inghiottitoi", "NTA art. 56 c. 2 lett. a5", "esclude", "alta"),
    "Cordoni dunari": ("cordoni_dunari", "NTA art. 56 c. 2 lett. a5", "esclude", "alta"),
    # doline: nessuna misura propria nelle NTA, «esclude» per decisione di Paolo (02/12/2026, D19.1)
    "Doline": ("doline", "NTA artt. 50 c. 3, 52 c. 2, 89, 91 (nessuna misura propria)", "esclude", "bassa"),
    # 6.1.2 componenti idrologiche
    "Sorgenti": ("sorgenti", "NTA art. 48 c. 2 lett. a6", "esclude", "alta"),
    # reticolo RER: nessun divieto esplicito, «esclude» per decisione di Paolo (02/12/2026, D19.2)
    "Reticolo idrografico di connessione della R.E.R.": ("reticolo_rer", "NTA art. 47 c. 2–3 lett. b3", "esclude",
                                                         "media"),
    # 6.2.1 componenti botanico-vegetazionali
    "Aree di rispetto dei boschi": ("rispetto_boschi", "NTA art. 63 c. 2 lett. a5", "esclude", "alta"),
    "Aree umide": ("aree_umide", "NTA art. 65 c. 2 lett. a8", "esclude", "alta"),
    "Prati e pascoli naturali": ("prati_pascoli", "NTA art. 66 c. 2 lett. a6", "esclude", "alta"),
    "Formazioni arbustive in evoluzione naturale": ("formazioni_arbustive", "NTA art. 66 c. 2 lett. a6", "esclude",
                                                    "alta"),
    # 6.2.2 aree protette e siti naturalistici
    "Siti di rilevanza naturalistica": ("siti_rilevanza_naturalistica", "NTA art. 73 c. 4 lett. a2", "esclude", "alta"),
    "Aree di rispetto dei parchi e delle riserve regionali": ("rispetto_parchi", "NTA art. 72 c. 2 lett. a2", "esclude",
                                                              "alta"),
    # 6.3.1 componenti culturali e insediative
    "a - siti interessati da beni storico culturali": ("stratificazione_siti", "NTA art. 81 c. 2 lett. a2, a4",
                                                       "esclude", "alta"),
    "b - aree appartenenti alla rete dei tratturi": ("stratificazione_tratturi", "NTA art. 81 c. 2 lett. a2, a4",
                                                     "esclude", "alta"),
    "c - aree a rischio archeologico": ("rischio_archeologico", "NTA art. 81 c. 3 bis–3 ter", "condiziona", "alta"),
    "Rete tratturi": ("rispetto_tratturi", "NTA art. 82 c. 2 lett. a2, a4", "esclude", "alta"),
    "Siti storico culturali": ("rispetto_siti_storico_culturali", "NTA art. 82 c. 2 lett. a2, a4", "esclude", "alta"),
    "Zone interesse archeologico": ("rispetto_zone_archeologiche", "NTA art. 82 c. 2 lett. a2, a4", "esclude", "alta"),
    "Citta consolidata": ("citta_consolidata", "NTA artt. 76 c. 1, 77, 78 (solo indirizzi e direttive)", "segnala",
                          "alta"),
    "Paesaggi rurali": ("paesaggi_rurali", "NTA art. 83 c. 2 lett. a4", "esclude", "alta"),
    # 6.3.2 componenti dei valori percettivi
    "Coni visuali": ("coni_visuali", "NTA artt. 85 c. 4, 88 c. 2 lett. a4", "esclude", "media"),
    "Luoghi panoramici": ("luoghi_panoramici", "NTA artt. 85 c. 3, 86, 87 (solo indirizzi e direttive)", "segnala",
                          "media"),
    "Strade a valenza paesaggistica": ("strade_valenza_paesaggistica",
                                       "NTA artt. 85 c. 1, 86, 87 (solo indirizzi e direttive)", "segnala", "media"),
    "Strade panoramiche": ("strade_panoramiche", "NTA artt. 85 c. 2, 86, 87 (solo indirizzi e direttive)", "segnala",
                           "media"),
}
# contesto nuovo nel servizio (non ancora letto nelle NTA): nell'archivio «condiziona», con la nota (scelta prudente)
UCP_IGNOTO = ("altro", "NTA artt. 89, 91 (contesto non ancora classificato)", "condiziona", "bassa")
UCP_STRATI = {"esclude": "pug_pptr_ucp_esclude", "condiziona": "pug_pptr_ucp_condiziona",
              "segnala": "pug_pptr_ucp_segnala"}
UCP_VECCHIO = "pug_pptr_ucp"           # id del 01/12/2026 (un solo archivio): alias di --solo e fonte di ripartisci_ucp
# Contesti che escludono per DECISIONE di Paolo (02/12/2026, D19.1–2), non per le NTA: per legge resta l'accertamento di
# compatibilità paesaggistica (NTA artt. 89 e 91, «condiziona»), minimo sotto cui «Personalizza» non scende (D17).
UCP_DECISIONE = {"doline": "D19.1: nessuna misura di salvaguardia propria nelle NTA (artt. 50, 52)",
                 "reticolo_rer": "D19.2: NTA art. 47, nessun divieto esplicito (impianti «così come indicati» nella 4.4.1)"}
NORMA_ACCERTAMENTO = "PPTR Puglia, NTA artt. 89 c. 1 lett. b.1 e 91 (accertamento di compatibilità paesaggistica)"
# Impianti piccolissimi (decisione di Paolo, 02/12/2026, D19.4; soglie ricontrollate sull'elaborato il 02/12/2026, DI):
# soglie della linea guida 4.4.1 parte seconda per i moduli FV «ubicati al suolo», per contesto e, dove l'elaborato le
# distingue, per sito (kW). Sotto la soglia (potenza inserita dall'utente ≤ soglia) il contesto «condiziona» invece di
# «escludere»; la nota resta sempre. Pagine e paragrafi: ../../ricerche/UCP_PPTR_Puglia.md § «Soglie della 4.4.1».
#   - nei contesti non elencati qui la 4.4.1 ammette solo FV sugli edifici (o nessun impianto): nessuna soglia;
#   - coni visuali: fascia A 3 kW, fascia B 20 kW e fascia C 200 kW (solo per i coni elencati nelle fasce B e C): le fasce
#     non si distinguono nel servizio (D19.5), si usa la più severa (3 kW);
#   - siti di rilevanza naturalistica (SIC e ZPS) e aree di rispetto dei parchi regionali: la soglia dipende dal sito
#     (tabelle per lettera della 4.4.1); un sito che non si riconosce dal nome non ha soglia (prudenza); dove la 4.4.1
#     ammette anche 200 kW «su aree agricole, solo se previsti da un piano di miglioramento aziendale approvato» la soglia
#     è 200, con la condizione nella nota.
SOGLIE_UCP_KW = {"coni_visuali": 3.0}
# (contesto, soglia kW, nomi dei siti come nella 4.4.1; pagina del PDF e lettera dell'elaborato)
SOGLIE_UCP_SITI = [
    # Siti di rilevanza naturalistica – SIC (pp. 14–25 del PDF, 13–24 a stampa)
    ("siti_rilevanza_naturalistica", 3.0, ("Isola e Lago di Varano", "Valle Fortore", "Lago di Occhito",
                                           "Valle del Cervaro", "Bosco dell'Incoronata", "Valle Ofanto",
                                           "Lago di Capaciotti", "Torre Colimena")),                      # A, p. 14
    ("siti_rilevanza_naturalistica", 200.0, ("Monte Cornacchia", "Bosco Faeto", "Monte Sambuco", "Murgia dei Trulli",
                                             "Mar Piccolo", "Litorale di Ugento", "Alimini", "Palude del Conte",
                                             "Punta Prosciutto", "Porto Cesareo", "Litorale Gallipoli",
                                             "Isola Sant'Andrea", "Manacore del Gargano")),               # B, p. 15
    ("siti_rilevanza_naturalistica", 3.0, ("Monte Saraceno", "Duna e Lago di Lesina", "Foce del Fortore", "Monte Calvo",
                                           "Piana di Montenero", "Bosco Quarto", "Monte Spigno", "Bosco Difesa Grande",
                                           "Valloni e Steppe Pedegarganiche")),                           # C, pp. 15–16
    ("siti_rilevanza_naturalistica", 3.0, ("Valloni di Mattinata", "Monte Sacro", "Isole Tremiti", "Bosco di Mesola",
                                           "Masseria Torre Bianca", "Punta della Contessa")),             # D, p. 16
    ("siti_rilevanza_naturalistica", 0.0, ("Testa del Gargano", "Torre Uluzzo")),                         # E, p. 17
    ("siti_rilevanza_naturalistica", 0.0, ("Pineta Marzini", "Monte La Serra", "Bosco Jancuglia", "Monte Castello",
                                           "Laghi di Conversano", "Pozzo Cucu", "Duna di Campomarino",
                                           "Pineta dell'arco Jonico", "Bosco Guarini", "Acquatina di Frigole",
                                           "Torre dell'Orso", "Boschetto di Tricase", "Rauccio",
                                           "Bosco Macchia di Ponente", "Bosco di Cardigliano", "Palude del Capitano",
                                           "Bosco di Otranto", "Bosco Chiuso di Presicce", "Bosco Serra dei Cianci",
                                           "Parco delle Querce di Castro", "Bosco Pecorara", "Bosco Le Chiuse",
                                           "Bosco Danieli", "Torre Venneri", "Bosco di Cervalora", "Bosco la Lizza",
                                           "Masseria Zanzara", "Le Cesine", "Specchia dell'Alto", "Bosco Tramazzone",
                                           "Litorale Brindisino", "Bosco I Lucci", "Torre Guaceto",
                                           "Bosco di Santa Teresa", "Foce Canale Giancola")),             # F, p. 17
    ("siti_rilevanza_naturalistica", 3.0, ("Zone Umide della Capitanata",)),                              # G, p. 18
    ("siti_rilevanza_naturalistica", 200.0, ("Accadia", "Deliceto")),                                     # H, p. 19
    ("siti_rilevanza_naturalistica", 200.0, ("Grotte di Castellana", "Montagna Spaccata",
                                             "Rupi di San Mauro")),                                       # I, p. 20
    ("siti_rilevanza_naturalistica", 200.0, ("Murgia Alta", "Alta Murgia")),                              # L, p. 21
    ("siti_rilevanza_naturalistica", 200.0, ("Murgia di Sud Est",)),                                      # M, p. 22
    ("siti_rilevanza_naturalistica", 3.0, ("Costa Otranto", "Santa Maria di Leuca", "Palude dei Tamari",
                                           "Torre Inserraglio", "Bosco Curtiprezzi")),                    # N, p. 23
    ("siti_rilevanza_naturalistica", 200.0, ("Area delle Gravine",)),                                     # O, p. 24
    ("siti_rilevanza_naturalistica", 0.0, ("Foresta Umbra",)),                                            # P, p. 25
    # Siti di rilevanza naturalistica – ZPS (pp. 26–29 del PDF)
    ("siti_rilevanza_naturalistica", 3.0, ("Laghi di Lesina e Varano", "Lago di Lesina",
                                           "Paludi presso il Golfo di Manfredonia", "Isole Tremiti")),    # A, p. 26
    ("siti_rilevanza_naturalistica", 0.0, ("Le Cesine", "Punta della Contessa", "Torre Guaceto")),        # B, p. 26
    ("siti_rilevanza_naturalistica", 200.0, ("Promontorio del Gargano", "Alta Murgia")),                  # C, p. 27
    ("siti_rilevanza_naturalistica", 200.0, ("Area delle Gravine",)),                                     # D, p. 28
    ("siti_rilevanza_naturalistica", 3.0, ("Litorale di Gallipoli", "Isola di Sant'Andrea")),             # E, p. 29
    # Parchi e riserve naturali regionali e UCP «Area di rispetto (100 m)» (pp. 10–14 del PDF, 9–13 a stampa)
    ("rispetto_parchi", 0.0, ("Palude del Conte", "Lama Balice", "Fiume Ofanto", "Dune Costiere",
                              "Porto Selvaggio", "Palude del Capitano", "Punta della Contessa")),                 # D, p. 10
    ("rispetto_parchi", 3.0, ("Isola di Sant'Andrea", "Litorale di Punta Pizzo", "Costa Otranto",
                              "Santa Maria di Leuca", "Bosco Tricase", "Bosco di Tricase", "Litorale di Ugento",
                              "Bosco delle Pianelle", "Litorale Tarantino Orientale")),                           # E, p. 11
    ("rispetto_parchi", 3.0, ("Medio Fortore",)),                                                         # F, p. 11
    ("rispetto_parchi", 3.0, ("Terra delle Gravine",)),                                                   # G, p. 12
    ("rispetto_parchi", 0.0, ("Bosco Incoronata",)),                                                      # H, p. 13
    ("rispetto_parchi", 0.0, ("Bosco e Paludi di Rauccio", "Rauccio")),                                   # I, p. 13
    ("rispetto_parchi", 0.0, ("Bosco di Cerano", "Bosco di Santa Teresa", "Bosco I Lucci", "Laghi di Conversano",
                              "Gravina di Monsignore", "Palude la Vela")),                                        # L, p. 14
]
CONTESTI_PER_SITO = {c for c, _s, _n in SOGLIE_UCP_SITI}
NOTA_SOGLIE = ("Eccezioni dell'elaborato 4.4.1 parte seconda per il FV con moduli al suolo (ricontrollate il "
               "02/12/2026): fino a 3 kW in molti siti di rilevanza naturalistica, nelle aree di rispetto di alcuni "
               "parchi regionali (Isola di Sant'Andrea e Punta Pizzo, Costa Otranto, Litorale di Ugento, Bosco delle "
               "Pianelle, Litorale Tarantino Orientale, Medio Fortore, Terra delle Gravine) e nei coni visuali "
               "(fascia A; 20 kW in fascia B e 200 kW in fascia C per i coni elencati, fasce non distinguibili nei "
               "dati); fino a 200 kW in alcuni siti (Murgia Alta, Murgia di Sud Est, Area delle Gravine, Promontorio "
               "del Gargano, Accadia-Deliceto, Grotte di Castellana, Monte Cornacchia-Bosco Faeto e altri), solo su "
               "aree agricole con un piano di miglioramento aziendale approvato; negli altri contesti e siti solo FV "
               "sugli edifici. Sotto la soglia del contesto il vincolo condiziona invece di escludere (decisione di "
               "Paolo, 02/12/2026, D19.4).")


def _chiave_nome(s: str) -> str:
    """Nome confrontabile: minuscole senza accenti, «S.» e «Sant'» come «santa», solo lettere e spazi singoli."""
    import unicodedata
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\bs\.\s*|\bsant'?\s*", "santa ", s)
    s = re.sub(r"[^a-z]+", " ", s)
    return " " + re.sub(r"\s+", " ", s).strip() + " "


_SITI_NORM = [(c, v, [_chiave_nome(n) for n in nomi]) for c, v, nomi in SOGLIE_UCP_SITI]


def soglia_ucp_kw(contesto: str, nome: str = "") -> float:
    """Potenza massima (kW) del FV a terra ammessa dalla 4.4.1 parte seconda nel contesto (0 = solo sugli edifici o
    niente). Per i contesti con le tabelle per sito vale il sito riconosciuto dal nome dell'elemento (la parte dopo «:»);
    se il nome è in più tabelle (es. un SIC e una ZPS) vale la soglia più bassa; sito non riconosciuto: 0."""
    if contesto not in CONTESTI_PER_SITO:
        return SOGLIE_UCP_KW.get(contesto, 0.0)
    n = _chiave_nome(str(nome or "").split(":", 1)[-1])
    trovate = [v for c, v, nomi in _SITI_NORM if c == contesto and any(k in n for k in nomi)]
    return min(trovate) if trovate else 0.0


def _senza_poligoni(n: str) -> str:
    return re.sub(r"\s*\(poligoni\)\s*$", "", str(n or "").strip())


_UCP_NORM = {norm(k): v for k, v in UCP_CONTESTI.items()}


def contesto_ucp(nome: str) -> tuple[str, str, str, str]:
    """(chiave, articolo, effetto, certezza) del tipo di UCP dal nome dello strato del SIT (o dal `tipo` «UCP – …» di un
    archivio); UCP_IGNOTO se il nome non è nella tabella."""
    n = _senza_poligoni(re.sub(r"^\s*UCP\s*[–-]\s*", "", str(nome or ""), flags=re.I))
    return _UCP_NORM.get(norm(n), UCP_IGNOTO)


def attributi_ucp(nome: str) -> dict:
    k, art, eff, cert = contesto_ucp(nome)
    return {"contesto": k, "articolo_nta": art, "effetto_nta": eff, "certezza": cert}
# R.R. 24/2010: strati del servizio FERAreeNonIdonee; il PAI (gruppo «P.A.I.») sta in strati a parte
PAI_GRUPPO = "P.A.I."
PAI_AP = [(22, "PERICOLOSI = 'AP'", "PAI Puglia – alta pericolosità idraulica (AP, Tr 30 anni)"),
          (31, "1=1", "PAI Bradano – fascia di pertinenza fluviale Tr 30 anni")]
PAI_MP = [(22, "PERICOLOSI = 'MP'", "PAI Puglia – media pericolosità idraulica (MP, Tr 200 anni)"),
          (32, "1=1", "PAI Bradano – fascia di pertinenza fluviale Tr 200 anni")]
PAI_BP = [(22, "PERICOLOSI = 'BP'", "PAI Puglia – bassa pericolosità idraulica (BP, Tr 500 anni)"),
          (33, "1=1", "PAI Bradano – fascia di pertinenza fluviale Tr 500 anni")]
PAI_RISCHIO = [(24, "1=1", "PAI Puglia"), (34, "RISCHIO LIKE 'R%'", "PAI Bradano")]
IMPIANTI = {2: "fotovoltaico", 1: "eolico", 0: "biomasse"}


# ---------------------------------------------------------------------------------------------- PPTR
def gruppo_pptr_recente(strati: list[dict]) -> tuple[str, list[dict]]:
    """(nome del gruppo, strati foglia) del gruppo «PPTR aggiornato alla DGR …» con l'id più basso (il servizio elenca
    per primo l'aggiornamento più recente). Le foglie sono gli strati senza sotto-strati del gruppo, a ogni livello."""
    per_id = {s["id"]: s for s in strati}
    gruppi = [s for s in strati if str(s.get("name", "")).startswith("PPTR aggiornato") and s.get("subLayerIds")]
    if not gruppi:
        raise RuntimeError("PPTR: nessun gruppo «PPTR aggiornato alla DGR …» nel servizio")
    g = min(gruppi, key=lambda s: s["id"])
    foglie, coda = [], list(g["subLayerIds"])
    while coda:
        s = per_id.get(coda.pop(0))
        if s is None:
            continue
        if s.get("subLayerIds"):
            coda = list(s["subLayerIds"]) + coda
        else:
            foglie.append(s)
    return g["name"], foglie


def _nome_pptr(p: dict, strato: str) -> str:
    for k in ("DENOMINAZI", "DENOMINAZ", "OGGETTO__1", "OGGETTO_VI", "DENOM_TRAT", "NOME_GU", "NOME", "TOPONIMO",
              "LOCALITA", "TIPOLOGIA"):
        v = p.get(k)
        if v and str(v).strip() not in ("", " "):
            return f"{strato}: {str(v).strip()[:120]}"
    com = p.get("NOME_COM") or p.get("NOME_COMUN") or p.get("COMUNE")
    return f"{strato}{' (' + str(com).strip() + ')' if com else ''}"


def righe_pptr(scelta: str, c=None, bbox=None, strati_servizio: list[dict] | None = None) -> tuple[list, dict]:
    """Righe di una parte del PPTR: «bp_136», «bp_142», «vincolo», «ucp» (tutti gli ulteriori contesti) oppure
    «ucp_esclude», «ucp_condiziona», «ucp_segnala» (solo i contesti con quell'effetto, tabella UCP_CONTESTI). Ogni
    elemento UCP ha negli attributi il tipo di contesto (`contesto`, `articolo_nta`, `effetto_nta`, `certezza`)."""
    c = c or client()
    strati_servizio = strati_servizio if strati_servizio is not None else arcgis_strati(PPTR, c)
    gruppo, foglie = gruppo_pptr_recente(strati_servizio)
    solo_effetto = scelta.split("_", 1)[1] if scelta.startswith("ucp_") else None
    out, usati, ignoti = [], [], []
    for s in foglie:
        n = s["name"].strip()
        extra = {}
        if scelta == "bp_136" and n in BP_136:
            tipo = "art. 136 – immobili e aree di notevole interesse pubblico"
        elif scelta == "bp_142" and n in BP_142:
            tipo = BP_142[n]
        elif scelta == "vincolo" and n in VINCOLO:
            tipo = "vincolo idrogeologico (UCP del PPTR)"
        elif scelta.startswith("ucp") and n not in BP_136 and n not in BP_142 and n not in VINCOLO and n not in NON_UCP:
            extra = attributi_ucp(n)
            if solo_effetto and extra["effetto_nta"] != solo_effetto:
                continue
            if extra["contesto"] == UCP_IGNOTO[0]:
                ignoti.append(n)
                log.warning("PPTR: ulteriore contesto «%s» non classificato: va nell'archivio «condiziona»", n)
            tipo = f"UCP – {_senza_poligoni(n)}"
        else:
            continue
        f = arcgis_features(f"{PPTR}/{s['id']}", c, bbox=bbox)
        out += righe_da_feature(f, lambda p, n=n: _nome_pptr(p, n), tipo,
                                lambda p, x=extra: {"comune": p.get("NOME_COM") or p.get("NOME_COMUN") or p.get("COMUNE"),
                                                    "norma": (str(p.get("NORMA") or "").strip() or None),
                                                    "codice": p.get("CODICE") or p.get("COD_SITAP"), **x})
        usati.append(f"{s['id']} {n}")
    info = {"edizione": gruppo, "strati_fonte": usati}
    if ignoti:
        info["contesti_non_classificati"] = ignoti
    return out, info


def dividi_ucp(righe: list[tuple]) -> dict[str, list[tuple]]:
    """Righe UCP divise per effetto («esclude», «condiziona», «segnala»), con gli attributi del tipo di contesto
    (aggiunti dal `tipo` «UCP – …» se mancano, come negli archivi del 01/12/2026)."""
    out = {k: [] for k in UCP_STRATI}
    for g, nome, tipo, a in righe:
        a = dict(a or {})
        a.update(attributi_ucp(tipo))          # sempre dalla tabella di oggi (D19: doline e reticolo RER ora escludono)
        out.setdefault(a["effetto_nta"], []).append((g, nome, tipo, a))
    return out


def _leggi_tutto(p: Path) -> tuple[dict, list[tuple]]:
    from shapely import wkb
    con = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
    try:
        info = dict(con.execute("SELECT chiave, valore FROM info"))
        righe = [(wkb.loads(bytes(w)), n or "", t or "", json.loads(a) if a else {})
                 for w, n, t, a in con.execute("SELECT wkb, nome, tipo, attributi FROM elementi")]
    finally:
        con.close()
    return info, righe


def ripartisci_ucp(dest: Path = DATI, sorgente: Path | None = None) -> dict:
    """Costruisce i tre archivi UCP (esclude, condiziona, segnala) senza scaricare di nuovo: dal vecchio archivio unico
    `pug_pptr_ucp.sqlite` (01/12/2026) o, se manca, dai tre archivi già costruiti (per applicare la tabella di oggi:
    decisione di Paolo del 02/12/2026, D19, doline e reticolo RER passati a «esclude»). Stessi elementi, con il tipo di
    contesto negli attributi. Gli elementi dei tre archivi vecchi si leggono tutti prima di riscriverli."""
    dest = Path(dest)
    p = Path(sorgente) if sorgente else dest / f"{UCP_VECCHIO}.sqlite"
    tre = [dest / f"{sid}.sqlite" for sid in UCP_STRATI.values()]
    if p.exists():
        info, righe = _leggi_tutto(p)
    elif sorgente is None and any(x.exists() for x in tre):
        info, righe = {}, []
        for x in tre:
            if x.exists():
                i, r = _leggi_tutto(x)
                info = info or i
                righe += r
        p = tre[0]
    else:
        raise FileNotFoundError(f"manca {p}: usare «scarica --solo {UCP_VECCHIO}»")
    extra = {k: info.get(k) for k in ("edizione", "strati_fonte") if info.get(k)}
    if extra.get("strati_fonte"):
        try:
            extra["strati_fonte"] = json.loads(extra["strati_fonte"])
        except ValueError:
            pass
    extra["ripartito_da"] = f"{p.name} del {info.get('data_costruzione', '?')}"
    per_id = {s["id"]: s for s in strati_modulo(MODULO)}
    esito = {}
    for eff, rr in dividi_ucp(righe).items():
        sid = UCP_STRATI[eff]
        if rr:
            esito[sid] = costruisci_strato(per_id[sid], rr, dest, **extra)
        elif (dest / f"{sid}.sqlite").exists():         # archivio rimasto senza elementi: vuoto, non vecchio
            from ..archivio import scrivi_archivio
            s = per_id[sid]
            esito[sid] = scrivi_archivio(dest / f"{sid}.sqlite", {
                "id": sid, "nome": s["nome"], "fonte": s.get("fonte", ""), "licenza": s.get("licenza", ""),
                "attribuzione": s.get("attribuzione", ""), "copertura": s.get("copertura", ""), "regione": REGIONE,
                "mostrabile": "true" if s.get("mostrabile") else "false", "ripartito_da": extra["ripartito_da"]}, [])
        else:
            esito[sid] = "nessun elemento"
    return esito


# ---------------------------------------------------------------------------------------------- R.R. 24/2010 e PAI
def righe_rr24(c=None, bbox=None) -> tuple[list, dict]:
    c = c or client()
    strati = arcgis_strati(FER_NON_IDONEE, c)
    per_id = {s["id"]: s for s in strati}

    def nel_pai(s):
        while s is not None:
            if str(s.get("name", "")).strip() == PAI_GRUPPO:
                return True
            s = per_id.get(s.get("parentLayerId"))
        return False
    out, usati, errori = [], [], []
    for s in strati:
        if s.get("subLayerIds") or nel_pai(s) or (s.get("type") and s["type"] != "Feature Layer"):
            continue                                   # gruppi, PAI (strati a parte) e strati raster (zone dei coni)
        n = s["name"].strip()
        try:
            f = arcgis_features(f"{FER_NON_IDONEE}/{s['id']}", c, bbox=bbox)
        except RuntimeError as e:                      # uno strato che non risponde non ferma gli altri
            log.warning("R.R. 24/2010, strato %s non letto: %s", s["id"], e)
            errori.append(f"{s['id']} {n}")
            continue
        out += righe_da_feature(f, lambda p, n=n: f"Area non idonea R.R. 24/2010 – {n}"
                                + (f": {str(p.get('OGGETTO_VI')).strip()[:100]}" if p.get("OGGETTO_VI") else ""),
                                n, lambda p: {"codice": p.get("CODICE")})
        usati.append(f"{s['id']} {n}")
    return out, {"strati_fonte": usati, "strati_non_letti": errori or None,
                 "edizione": "R.R. 30/12/2010 n. 24 (cartografia del SIT)"}


def righe_pai(elenco, c=None, bbox=None, classe=None) -> tuple[list, dict]:
    c = c or client()
    out = []
    for lid, where, testo in elenco:
        f = arcgis_features(f"{FER_NON_IDONEE}/{lid}", c, where=where, bbox=bbox)
        out += righe_da_feature(
            f, lambda p, t=testo: t + (f" – {p.get('RISCHIO')}" if p.get("RISCHIO") and classe is None else ""),
            (lambda p: str(p.get("RISCHIO") or p.get("PERICOLOSI") or "")) if classe is None else classe,
            lambda p: {"data": p.get("DATA"), "bacino": p.get("BACINO")})
    return out, {"valore": "PAI dell'Autorità di bacino distrettuale dell'Appennino meridionale (copia del SIT Puglia)"}


# ---------------------------------------------------------------------------------------------- SIN, impianti, incendi
def righe_sin(c=None, bbox=None) -> tuple[list, dict]:
    f = arcgis_features(SIN, c or client(), bbox=bbox)
    return righe_da_feature(f, lambda p: f"SIN {str(p.get('SITO') or '').strip()}", "SIN",
                            lambda p: {"codice": p.get("DGC_CODICE")}), {}


def _stato(p: dict) -> str:
    """Stato dell'impianto in tre classi: realizzato, autorizzato (non ancora realizzato), in_iter; altro (annullato,
    decaduto, rinuncia) → "decaduto"."""
    si = str(p.get("STATO_IMPIANTO") or "").upper()
    im = str(p.get("IMPATTO") or "").upper()
    sp = str(p.get("STATO_PRATICA_AUTORIZZAZIONE") or "").upper()
    if si == "REALIZZATO" or im == "REALIZZATO":
        return "realizzato"
    if si == "CANTIERIZZATO" or im == "CANTIERIZZATO":
        return "autorizzato"
    if sp in ("ANNULLATO", "DECADUTO", "RINUNCIA") or im in ("ANNULLATO", "DECADUTO"):
        return "decaduto"
    if sp in ("AUTORIZZATO", "CONCLUSO") or im in ("AUTORIZZATO", "VALUTAZIONE AMBIENTALE CONCLUSA"):
        return "autorizzato"
    if sp == "IN VALUTAZIONE":
        return "in_iter"
    return "non_noto"


def righe_impianti(c=None, bbox=None) -> tuple[list, dict]:
    c = c or client()
    out = []
    for lid, fonte in IMPIANTI.items():
        f = arcgis_features(f"{IMPIANTI_2122}/{lid}", c, bbox=bbox)
        out += righe_da_feature(
            f, lambda p, fo=fonte: f"Impianto {fo} ({_stato(p).replace('_', ' ')}) – {p.get('ID_AUTOR') or ''}".strip(" –"),
            fonte, lambda p: {"stato": _stato(p), "id_autor": p.get("ID_AUTOR"),
                              "tipo_autorizzazione": p.get("TIPO_AUTORIZZAZIONE"),
                              "stato_pratica": p.get("STATO_PRATICA_AUTORIZZAZIONE"),
                              "stato_impianto": p.get("STATO_IMPIANTO"), "impatto": p.get("IMPATTO")})
    return out, {"nota": "solo elaborazioni: numeri e superfici per fascia, mai le geometrie (licenza non dichiarata)"}


def righe_incendi(testo: str | None = None, c=None, bbox=None) -> tuple[list, dict]:
    """Punti degli incendi (CSV con DATA;COMUNE;LOCALITA';LAT;LONG;TIPOLOGIA;CODICE COL;PROV;ANNO)."""
    from shapely.geometry import Point
    if testo is None:
        r = (c or client()).get(INCENDI_CSV)
        r.raise_for_status()
        testo = r.content.decode("utf-8-sig", errors="replace")
    out = []
    for row in csv.DictReader(io.StringIO(testo.lstrip("﻿")), delimiter=";"):
        try:
            lat, lon = float(str(row.get("LAT")).replace(",", ".")), float(str(row.get("LONG")).replace(",", "."))
        except (TypeError, ValueError):
            continue
        if not (39.5 < lat < 42.5 and 14.5 < lon < 19.0):
            continue
        if bbox and not (bbox[0] <= lon <= bbox[2] and bbox[1] <= lat <= bbox[3]):
            continue
        tip = (row.get("TIPOLOGIA") or "").strip()
        out.append((Point(lon, lat), f"Incendio {tip.lower() or 'di vegetazione'} del {row.get('DATA', '')} – "
                                     f"{row.get('COMUNE', '')} {row.get("LOCALITA'") or ''}".strip(),
                    str(row.get("ANNO") or "")[:4], {"data": row.get("DATA"), "comune": row.get("COMUNE"),
                                                     "tipologia": tip}))
    return out, {"periodo": "2017–2024", "nota": "punti di innesco/località, non i perimetri"}


def raccogli(c=None, bbox=None) -> dict:
    cache = {}

    def pptr(scelta):
        def f(**_k):
            if "strati" not in cache:
                cache["strati"] = arcgis_strati(PPTR, c)
            return righe_pptr(scelta, c, bbox, cache["strati"])
        return f
    def ucp(effetto):                  # un solo scarico per i tre archivi UCP
        def f(**_k):
            if "ucp" not in cache:
                if "strati" not in cache:
                    cache["strati"] = arcgis_strati(PPTR, c)
                righe, info = righe_pptr("ucp", c, bbox, cache["strati"])
                cache["ucp"] = (dividi_ucp(righe), info)
            per, info = cache["ucp"]
            return per.get(effetto) or [], info
        return f
    return {
        "pug_pptr_bp_136": pptr("bp_136"), "pug_pptr_bp_142": pptr("bp_142"),
        **{sid: ucp(eff) for eff, sid in UCP_STRATI.items()},
        "pug_pptr_vincolo_idrogeologico": pptr("vincolo"),
        "pug_rr24_non_idonee": lambda **_k: righe_rr24(c, bbox),
        "pug_pai_alluvioni_ap": lambda **_k: righe_pai(PAI_AP, c, bbox, "AP"),
        "pug_pai_alluvioni_mp": lambda **_k: righe_pai(PAI_MP, c, bbox, "MP"),
        "pug_pai_alluvioni_bp": lambda **_k: righe_pai(PAI_BP, c, bbox, "BP"),
        "pug_pai_rischio": lambda **_k: righe_pai(PAI_RISCHIO, c, bbox),
        "pug_sin": lambda **_k: righe_sin(c, bbox),
        "pug_impianti_fer_2122": lambda **_k: righe_impianti(c, bbox),
        "pug_incendi_eventi": lambda **_k: righe_incendi(None, c, bbox),
    }


def scarica(dest: Path = DATI, solo: list[str] | None = None, bbox=None) -> dict:
    """Scarica e costruisce gli archivi (non servono file temporanei: i servizi danno GeoJSON/Esri JSON)."""
    c = client()
    if solo and UCP_VECCHIO in solo:   # id del 01/12/2026: ora sono tre archivi
        solo = [x for x in solo if x != UCP_VECCHIO] + [x for x in UCP_STRATI.values() if x not in solo]
    return costruisci_tutti(MODULO, raccogli(c, bbox), Path(dest), solo)


costruisci = scarica


# ---------------------------------------------------------------------------------------------- valutazione
NOTE = {
    "pug_pptr_ucp_esclude": (
        "Ulteriori contesti del PPTR in cui le misure di salvaguardia delle NTA dichiarano non ammissibili gli impianti "
        "per la produzione di energia, salvo quelli dell'elaborato 4.4.1 parte seconda. " + NOTA_SOGLIE + " Agrivoltaico: "
        "escluso come il FV a terra, ma la giurisprudenza non è univoca (TAR Lecce 248/2022 lo ha tenuto fuori dalla "
        "4.4.1, TAR Bari 992/2024 e TAR Lecce 2025 no; decisione di Paolo, 02/12/2026, D19.6)."),
    "pug_pptr_ucp_condiziona": (
        "Ulteriori contesti del PPTR senza divieto esplicito per gli impianti: serve l'accertamento di compatibilità "
        "paesaggistica (NTA artt. 89 e 91), con le condizioni dell'articolo (aree a rischio archeologico: saggi "
        "preventivi con nulla osta della Soprintendenza; contesti nuovi non ancora classificati: prudenza)."),
    "pug_pptr_ucp_segnala": (
        "Ulteriori contesti del PPTR senza misure di salvaguardia proprie per gli impianti (solo indirizzi e direttive): "
        "le modifiche dello stato dei luoghi richiedono l'accertamento di compatibilità paesaggistica (NTA art. 89 c. 1 "
        "lett. b.1), quindi condiziona in tutte e due le letture (decisione di Paolo, 02/12/2026, DF)."),
    "pug_rr24_non_idonee": ("Aree non idonee del R.R. 24/2010: indicano un'elevata probabilità di esito negativo, non un "
                            "divieto (Corte cost. 156/2026; l'art. 11-bis D.Lgs. 190/2024 non prevede più aree non "
                            "idonee statali). La L.R. 26/2026 non le richiama."),
    "pug_incendi_eventi": ("Punti degli incendi di bosco, macchia e canneti 2017–2024 (Regione Puglia, CC BY 4.0), non "
                           "i perimetri: verificare il catasto comunale delle aree percorse dal fuoco (L. 353/2000 "
                           "art. 10)."),
}


# note aggiunte quando il contesto è fra quelli trovati (decisioni di Paolo, 02/12/2026, D19)
NOTE_CONTESTO = {
    "doline": "Doline: escludono per decisione di Paolo (D19.1); per le NTA serve l'accertamento di compatibilità.",
    "reticolo_rer": "Reticolo idrografico della RER: esclude per decisione di Paolo (D19.2); l'art. 47 non lo vieta "
                    "espressamente.",
    "coni_visuali": "Coni visuali: le fasce di intervisibilità A, B e C non si distinguono nei dati (D19.5).",
    "stratificazione_siti": "Artt. 81–82: valgono nelle zone omogenee a destinazione rurale (verificare la zona nel "
                            "PUG/PRG, D19.7).",
}
for _k in ("stratificazione_tratturi", "rispetto_tratturi", "rispetto_siti_storico_culturali", "rispetto_zone_archeologiche"):
    NOTE_CONTESTO[_k] = NOTE_CONTESTO["stratificazione_siti"]


def contesti_trovati(e: dict) -> list[str]:
    """«Versanti (NTA art. 53 c. 2 lett. a5)» per ogni tipo di UCP fra gli elementi dell'esito, senza doppioni."""
    out = []
    for x in e.get("elementi") or []:
        t = _senza_poligoni(re.sub(r"^\s*UCP\s*[–-]\s*", "", str(x.get("tipo") or ""), flags=re.I))
        v = f"{t} ({contesto_ucp(t)[1]})"
        if t and v not in out:
            out.append(v)
    return out


def _note(e: dict, s: dict) -> dict:
    if s["id"] in NOTE and e.get("esito") in ("interferenza", "fascia", "vicino"):
        nota = NOTE[s["id"]]
        if s["id"] in UCP_STRATI.values():
            trovati = contesti_trovati(e)
            if trovati:
                nota = "Contesti: " + "; ".join(trovati) + ". " + nota
            chiavi = {contesto_ucp(x.get("tipo") or "")[0] for x in e.get("elementi") or []}
            extra = list(dict.fromkeys(NOTE_CONTESTO[k] for k in chiavi if k in NOTE_CONTESTO))
            if extra:
                nota += " " + " ".join(extra)
        e["nota"] = ((e.get("nota") or "") + " " + nota).strip()
    return e


def _ucp_esclude(e: dict, s: dict, terreno, ctx: dict) -> dict:
    """Esito di `pug_pptr_ucp_esclude` con la potenza dell'utente (D19.4) e il minimo di legge (D17): i contesti in cui la
    potenza è sotto la soglia della 4.4.1 parte seconda condizionano invece di escludere; doline e reticolo RER escludono
    per decisione (minimo di legge: «condiziona», accertamento). Parte esclusa (`_geom`), parte esclusa per legge
    (`_geom_legge`, solo se diversa), `effetto_legge` e `norma_legge` per l'esito."""
    import shapely
    from ..archivio import area_m2, in_gradi
    if e.get("esito") not in ("interferenza", "fascia"):
        return e
    p = Path(ctx.get("dati") or DATI) / f"{s['id']}.sqlite"
    if not p.exists():
        return e
    pot = float(ctx.get("potenza_kwp") or 0)
    fascia = float(s.get("fascia_m") or 0)
    t_m = in_metri(terreno)
    sup = float(t_m.area) or 1.0
    escl, legali, sotto, articoli = [], [], [], []
    for g, nome, tipo, attr in cerca(p, bbox_allargato(terreno, fascia + 10)):
        if g is None or g.is_empty:
            continue
        z = in_metri(g)
        z = z.buffer(fascia) if fascia > 0 else z
        if not z.intersects(t_m):
            continue
        parte = t_m.intersection(z)
        if parte.is_empty or parte.area <= 0:
            continue
        k, art, _eff, _c = contesto_ucp(tipo)
        k = (attr or {}).get("contesto") or k
        soglia = soglia_ucp_kw(k, nome)
        if pot > 0 and pot <= soglia:
            sotto.append(_senza_poligoni(re.sub(r"^\s*UCP\s*[–-]\s*", "", str(tipo or ""), flags=re.I))
                         + (" (oltre 3 kW solo su aree agricole con un piano di miglioramento aziendale approvato)"
                            if pot > 3 and soglia > 20 and k != "coni_visuali" else ""))
            continue
        escl.append(parte)
        if k not in UCP_DECISIONE:
            legali.append(parte)
            articoli.append(art)
    if not sotto and not escl:
        return e
    u = shapely.union_all(escl) if escl else None
    ul = shapely.union_all(legali) if legali else None
    a, al = (float(u.area) if u is not None else 0.0), (float(ul.area) if ul is not None else 0.0)
    if sotto:
        kw = f"{pot:g}".replace(".", ",")
        e["nota"] = ((e.get("nota") or "") + f" Sotto la soglia della 4.4.1 per {kw} kWp (condizionano invece di "
                     f"escludere): {', '.join(dict.fromkeys(sotto))}.").strip()
    if u is None:                                      # tutti i contesti sotto soglia: condiziona
        e["effetto"] = e["effetto_prudente"] = "condiziona"
        for l in ("norma", "prudente"):
            e["letture"][l] = {"effetto": "condiziona", "esclusa_m2": 0.0, "quota_esclusa": 0.0}
    else:
        e["_geom"] = in_gradi(u)
        for l in ("norma", "prudente"):
            e["letture"][l] = {"effetto": "esclude", "esclusa_m2": round(a, 1), "quota_esclusa": round(min(1.0, a / sup), 4)}
    if ul is None:
        e["effetto_legge"], e["norma_legge"] = "condiziona", NORMA_ACCERTAMENTO
    else:
        e["effetto_legge"] = "esclude"
        e["norma_legge"] = "PPTR Puglia, " + "; ".join(dict.fromkeys(articoli))
        if abs(al - a) > 1:
            e["_geom_legge"] = in_gradi(ul)
            e["esclusa_legge_m2"], e["quota_legge"] = round(al, 1), round(min(1.0, al / sup), 4)
    return e


def valuta(terreno, ctx: dict) -> list[dict]:
    out = valuta_regione(MODULO, terreno, ctx, _note)
    per_id = {s["id"]: s for s in strati_modulo(MODULO)}
    for e in out:
        if e.get("strato") == UCP_STRATI["esclude"]:
            try:
                _ucp_esclude(e, per_id[e["strato"]], terreno, {**ctx, "dati": ctx.get("dati") or DATI})
            except Exception:   # noqa: BLE001 - l'esito resta quello generico (esclude tutto)
                log.exception("Puglia: soglie degli UCP non applicate")
    return out


def impianti_autorizzati(terreno, ctx: dict, fasce_km=(1, 3, 5, 10, 20)) -> dict:
    """Numeri degli impianti del Censimento FER (DGR 2122/2012) per fascia (cumulativa, distanza minima dal terreno) e
    per stato (realizzato, autorizzato, in_iter, non_noto; i decaduti si contano a parte), con le superfici in ettari.
    Per la tappa 4 (cumulo): solo numeri, mai geometrie (licenza non dichiarata)."""
    import shapely
    p = Path(ctx.get("dati") or DATI) / "pug_impianti_fer_2122.sqlite"
    fasce = sorted(float(f) for f in fasce_km)
    vuoto = {"disponibile": False, "fasce_km": fasce, "fasce": [],
             "fonte": "Regione Puglia – Censimento impianti FER (DGR 2122/2012)"}
    if not p.exists():
        return {**vuoto, "nota": "archivio non ancora preparato sul server"}
    t_m = in_metri(terreno)
    per_imp: dict = {}
    for g, _n, tipo, a in cerca(p, bbox_allargato(terreno, max(fasce) * 1000 + 10)):
        k = (tipo, a.get("id_autor") or id(g))
        x = per_imp.setdefault(k, {"tipo": tipo, "stato": a.get("stato", "non_noto"), "geom": []})
        x["geom"].append(in_metri(g))
    righe = []
    for x in per_imp.values():
        u = shapely.union_all(x["geom"])
        righe.append((x["tipo"], x["stato"], float(t_m.distance(u)) / 1000, float(u.area) / 10000))
    out = []
    for f in fasce:
        dentro = [r for r in righe if r[2] <= f]
        voce = {"km": f, "per_stato": {}}
        for tipo in ("fotovoltaico", "eolico", "biomasse"):
            for st in ("realizzato", "autorizzato", "in_iter", "non_noto", "decaduto"):
                rr = [r for r in dentro if r[0] == tipo and r[1] == st]
                if rr:
                    voce["per_stato"].setdefault(tipo, {})[st] = {"n": len(rr), "ha": round(sum(r[3] for r in rr), 2)}
        out.append(voce)
    return {**vuoto, "disponibile": True, "fasce": out,
            "nota": "impianti del censimento regionale (in esercizio, autorizzati, in iter); decaduti a parte"}


def main(argv=None) -> int:
    a = argparse.ArgumentParser(prog="fv_vincoli.regioni.puglia")
    a.add_argument("comando", choices=("scarica", "costruisci", "ripartisci-ucp"))
    a.add_argument("--dest", type=Path, default=DATI)
    a.add_argument("--solo", nargs="*", default=None)
    a.add_argument("--bbox", nargs=4, type=float, default=None)
    x = a.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    if x.comando == "ripartisci-ucp":
        print(json.dumps(ripartisci_ucp(x.dest), ensure_ascii=False, indent=1))
        return 0
    print(json.dumps(scarica(x.dest, x.solo, x.bbox), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
