"""Cogenerazione › motore orario del cogeneratore (chp_calcolo.js) e calcoli di norma (car_calcolo.js), 25/12/2026.

Con Node (si salta se manca), senza browser e senza alcun dato vero:
- PARITÀ con simula.py, il programma che riproduce il foglio piano_CHP_v5: casi sintetici a seme fisso (caso_sintetico),
  valori attesi ATTESI calcolati da simula.py e scritti qui. Per rifarli: fase13-cogenerazione/NOTE_MOTORE.md;
- bilanci di energia che chiudono; calendario e fasce uguali a fase6-mercati/mercati_energia/fasce.py;
- ogni opzione: spenta non cambia nulla, con valori neutri nemmeno, accesa dà il conto fatto a mano su un caso piatto;
- PES, quota CHP, K, certificati, accise e budget di dissipazione contro gli esempi degli atti e delle analisi;
- nessun prezzo di mercato né predefinito nel codice.
"""
from __future__ import annotations

import datetime as dt
import json
import random
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

RADICE = Path(__file__).resolve().parents[2]
SITO = RADICE / "fase5-sito" / "sito"
PARAMETRI = RADICE / "fase13-cogenerazione" / "parametri_chp.json"
NODE = shutil.which("node")
con_node = pytest.mark.skipif(not NODE, reason="Node non disponibile")

COMUNE = r"""
const fs = require("fs"), [, S, P] = process.argv;
const M = require(S + "/chp_calcolo.js"), CAR = require(S + "/car_calcolo.js");
const norme = CAR.tabelle(JSON.parse(fs.readFileSync(P, "utf8")));
const ing = JSON.parse(fs.readFileSync(0, "utf8"));
"""


def node(codice, ingressi=None):
    """Esegue il codice con M (motore), CAR, norme e ing (ingressi) già pronti; il codice stampa un JSON."""
    r = subprocess.run([NODE, "-e", COMUNE + codice, str(SITO), str(PARAMETRI)], input=json.dumps(ingressi), capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr[-3000:]
    return json.loads(r.stdout)


# ---------------------------------------------------------------------------------------------- casi sintetici
NORME = dict(
    RefEl=[[1900, 0.525], [2016, 0.53], [2024, 0.53]],
    RefTh=[[1900, 2016, 2024], [[0.9, 0.85, 0.82], [0.92, 0.87, 0.84], [0.92, 0.87, 0.84]]],
    CorrClima={"Zona A": 0.369, "Zona B": -0.104},
    PerdUE={">= 345 kV": [1, 0.976], ">= 200 - < 345 kV": [0.972, 0.963], ">= 100 - < 200 kV": [0.963, 0.951], ">= 50 - < 100 kV": [0.952, 0.936],
            ">= 12 - < 50 kV": [0.935, 0.914], ">= 0,45 - < 12 kV": [0.918, 0.891], "< 0,45 kV": [0.888, 0.851]},
    MappaDM={">= 345 kV": 1, ">= 200 - < 345 kV": 1, ">= 100 - < 200 kV": 2, ">= 50 - < 100 kV": 3, ">= 12 - < 50 kV": 4, ">= 0,45 - < 12 kV": 4, "< 0,45 kV": 5},
    PerdDM=[[1, 0.985], [0.985, 0.965], [0.965, 0.945], [0.945, 0.925], [0.925, 0.86]],
    K=[[0, 1, 1.4], [1, 10, 1.3], [10, 80, 1.2], [80, 100, 1.1], [100, 1e12, 1.0]],
    Dom=[[0, 120, 0.044], [120, 480, 0.175], [480, 1560, 0.17], [1560, 1e12, 0.186]],
    SogliaPESgrande=0.1, SogliaPESpiccola=0.0, SogliaPiccolaKW=1000.0, SogliaRendGlob=0.75, Cdefault=0.75, EtaERif=0.46, EtaTRifAcqua=0.9,
    EtaTRifFumi=0.82, TepCB=0.086, SC=0.22, AccGasEl=0.00045, QuotaAutoprod=0.3, AccGasTh=0.012498, AccEl1=0.0125, AccEl2=0.0075, AccElFisso=4820.0,
    IVAord=0.22, IVArid=0.1)


def caso_sintetico():
    """Edificio inventato, seme fisso: curva misurata con buchi e zeri, gas giornaliero parziale, freddo estivo, 2024 bisestile."""
    r = random.Random(20261225)
    n = 8784
    cat = ["ufficio", "struttura"]
    prof = {k: [[round(0.3 + r.random() + (0.8 if 8 <= h < 19 else 0), 3) for _ in range(6)] for h in range(24)] for k in ("termico", "frigo", "elettrico")}
    el = []
    for k in range(n):
        h, g = k % 24, k // 24
        x = 420 + (260 if 8 <= h < 19 else 0) + (90 if 150 < g < 260 and 10 <= h < 18 else 0) + 70 * (r.random() - 0.5) - (140 if g % 7 in (5, 6) else 0)
        el.append(None if 2000 <= k < 2300 else 0 if r.random() < 0.004 else round(x, 2))
    inverno = [1, 0.9, 0.7, 0.42, 0.24, 0.17, 0.15, 0.14, 0.2, 0.42, 0.72, 0.97]
    mese = [(dt.date(2024, 1, 1) + dt.timedelta(d)).month - 1 for d in range(366)]
    gas_g = [None if d % 11 == 3 or 200 <= d < 215 else round(2300 * inverno[mese[d]] * (0.85 + 0.3 * r.random()), 1) for d in range(366)]
    p = dict(NORME)
    p.update(
        Anno=2024, FestaExtra="2024-07-29", MoltTh=1.02, MoltEl=0.98, EtaCaldaie=0.92, PCI=9.6, QuotaBaseGas=0.25, AnnoCostruzione=2026.0, AnnoEsercizio=2027.0,
        CapAcc=1500.0, PerdAcc=0.004, PotAss=180.0, COPass=0.66, EERfrigo=3.4, PGcald=0.41, PGchp=0.39, AddizReg=0.003, PrezzoTEE=77.0, AnniTEE=10.0,
        Tasso=0.04, Tasso2=0.07, Tasso3=0.02, CrescEl=0.015, CrescEl2=0.0, CrescEl3=0.03, CrescGas=0.02, CrescGas2=0.05, CrescGas3=0.01, CrescOM=0.01, Durata=15.0,
        ManutFissa=2500.0, CostoAvv=6.0, OlioKg=0.3, OlioPrezzo=4.0, RappDissip=45.0, RevPerc=0.35, VitaOre=95000.0, CO2gas=2.0, TepEl=0.187, Scala=1.1, EspScala=0.75,
        CatTermico="struttura", CatFrigo="ufficio", CatElettrico="struttura", ZeriMancanti="Sì", Tensione=">= 12 - < 50 kV", ZonaClima="Zona A", TipoRecupero="Acqua calda",
        SottoMinimo="Minimo tecnico (immette)", IVAdet="No", CreditoImm="Sì", TabPerditeCB="DM 4/8/2011 all. VII", MetodoK="per quote", MetodoC="effettivo (macchina)",
        MetodoInvest="importo a mano", InvestOverride=640000.0, ManutOverride=None, TaraGas="Sì", IVAgasCHP="10 % (ridotta)", SelCO2="rete", FattoriCO2={"rete": 0.2, "fossile": 0.37},
        FermoOre=[24.0, 0, 0, 30.0, 0, 0, 0, 170.0, 0, 0, 12.0, 0], FermoGiorno=[8.0, 1, 1, 15.0, 1, 1, 1, 10.0, 1, 1, 3.0, 1],
        PrezzoAcqMF=[[0.171 + 0.001 * m, 0.162, 0.131 - 0.0005 * m] for m in range(12)], PrezzoCesMF=[[0.082, 0.077, 0.055]] * 12,
        GasFattM=[round(2300 * x * 30.5, 0) for x in inverno], ElFattMF=[[96000.0 + 900 * m, 61000.0, 128000.0 - 500 * m] for m in range(12)],
        FrigoMese=[0, 0, 0, 4000.0, 18000.0, 52000.0, 81000.0, 77000.0, 30000.0, 5000.0, 0, 0], GasGiorno=gas_g, GG=[round(max(0.0, 14 * inverno[m] + 4 * r.random() - 3), 2) for m in mese],
        ElMis=el, Categorie=cat, Prof_termico=prof["termico"], Prof_frigo=prof["frigo"], Prof_elettrico=prof["elettrico"],
        Codici=[[4, 3, 3]] * 3 + [[1, 3, 6]] * 2 + [[2, 2, 6]] * 3 + [[6, 1, 5]] * 2 + [[4, 3, 3]] * 2, ScaleDim=[0.4, 0.8, 1.1, 1.6], ModelliDim=["B"])
    p["DB"] = {"A": dict(kWe=520.0, el=[0.352, 0.381, 0.398], th=[0.498, 0.471, 0.452], xmin=0.5, eurkwe=1180.0, manut=14.5, orerev=42000.0),
               "B": dict(kWe=1250.0, el=[0.38, 0.409, 0.421], th=[0.46, 0.44, 0.431], xmin=0.45, eurkwe=960.0, manut=11.0, orerev=60000.0)}
    p["Mod"] = p["DB"]["A"]
    p["CO2rete"] = p["FattoriCO2"][p["SelCO2"]]
    return p


def varianti():
    """Nome → modifiche al caso sintetico. Coprono le sei modalità, accumulo, assorbitore e i rami delle norme."""
    unica = lambda c: {"Codici": [[c] * 3] * 12}
    return {
        "misto": {}, "scambio_zero": unica(1), "elettrico": unica(2), "termico": unica(3), "piena": {**unica(4), "CapAcc": 0.0}, "economico": unica(6),
        "economico_gas_caro": {**unica(6), "PGchp": 0.62, "PotAss": 0.0},
        "elettrico_spento": {**unica(2), "SottoMinimo": "Spento", "PotAss": 0.0, "CapAcc": 0.0, "Scala": 2.2},
        "sotto_soglia_75": {**unica(4), "Scala": 2.4, "PotAss": 0.0, "CapAcc": 0.0, "MetodoC": "di base", "MetodoK": "unico"},
        "norme_e_iva": {"IVAdet": "Sì", "TipoRecupero": "Vapore", "ZonaClima": "Zona B", "Tensione": "< 0,45 kV", "TabPerditeCB": "Reg. UE", "AnnoCostruzione": 2012.0, "AnnoEsercizio": 2024.0,
                        "MetodoInvest": "da €/kWe del modello", "CreditoImm": "No", "ManutOverride": 17.0},
        "bollette_2025": {"Anno": 2025, "ElMis": None, "GasGiorno": None, "FestaExtra": None, "TaraGas": "No", "IVAgasCHP": "22 % (ordinaria)", "MetodoInvest": "da €/kWe del modello"},
    }


CHIAVI = ["TotCaricoEl", "TotCaricoTh", "TotEel", "TotAuto", "TotImm", "TotPrel", "TotPth", "TotUtile", "TotDissip", "TotCaldaie", "TotComb", "TotOre", "TotAvvii", "EtaGlob", "E_CHP",
          "F_CHP", "RefE", "RefH", "PES", "CAR", "RISP", "Kcoef", "CB", "C_Pre", "C_Post", "Risparmio", "S_el", "S_gas", "S_om", "InvTot", "VAN", "TIR", "PBatt", "PBsempl", "LCOE",
          "SparkSpread", "InvSuRisp", "RispDomestico", "RispAltraIVA", "TepRisparmiati", "CO2Risparmiata", "CO2pareggio"]
CHIAVI_TAGLIE = ["ore", "E", "H", "PES", "CB", "risparmio", "VAN", "PB"]
# valori di simula.py: per variante, CHIAVI + VAN dei 3 scenari + freddo e x (somma pesata con l'ora) + 4 taglie + 1 modello
ATTESI = json.loads(r"""
{
"misto": [4340782.072558, 4197633.29363, 3259931.718769, 2865917.179073, 394014.5396957, 1417703.812923, 3764376.323786, 3176877.101731, 569521.9983308, 1315222.364494, 8261968.508467, 6053, 596, 0.7790890045035, 3259.931718769, 8261.968508467, 0.4891472632232, 0.92, 0.183410107505, "Sì", 2909.339569867, 1.4, 350, 1127765.618842, 796248.5348359, 331517.0840058, 583335.504503, -212674.318688, -66094.10180922, 838656.8885412, 2615476.519724, 0.3867208312047, 2.695813319964, 2.506406261748, 131.6517748159, 63.48022863394, 2.529754661231, 370236.8823037, 297941.2086327, -176.9225234967, 407.6362220797, 0.3233602735692, 2615476.519724, 1080741.010729, 4242129.460756, 194347.673913, 24008010.08149, 7683, 1581.758737603, 1603.193047556, 0.2016265137422, 183, 186287.8155181, 1281585.128958, 2.093510799299, 6950, 2785.278934965, 2439.399590187, 0.2304278105919, 280, 287572.1439958, 2138626.205515, 2.278473975882, 6053, 3259.931718769, 2714.895972761, 0.227108419778, 309, 307020.2326794, 2325407.063718, 2.704279867337, 4590, 3318.058462828, 2767.562054854, 0.2165393778366, 304, 285902.271045, 1936365.370605, 3.824927128857, 3961, 3822.003791617, 2696.011766608, 0.2206459341148, 318, 267206.953364, 1617735.569934, 5.478899338394],
"scambio_zero": [4340782.072558, 4197633.29363, 1664308.501654, 1664308.501654, 2.387423592154e-12, 2676473.570904, 2000113.991226, 2000113.991226, 0.0, 2197519.302404, 4307652.145944, 3535, 555, 0.8506774383651, 1664.308501654, 4307.652145944, 0.48779266, 0.92, 0.2288422885252, "Sì", 1826.115068458, 1.4, 220, 1127765.618842, 910031.1492871, 217734.4695546, 320204.7855964, -83085.90572517, -36324.41031658, 838656.8885412, 1530815.15678, 0.2543175950388, 4.178199021358, 3.782952114321, 136.3569314463, 73.44011266852, 3.851741482443, 248193.3477603, 200592.8176261, -127.767805118, 111.6414661191, 0.2670797908009, 1530815.15678, 676618.8096708, 2460991.359515, 8.366214387934e-12, 11765531.56667, 7107, 1395.592602615, 1610.488255195, 0.2332767539752, 185, 174143.2110151, 1275660.365218, 2.236451326252, 4817, 1758.619968105, 2073.001590749, 0.2309012263147, 232, 223606.6188994, 1804513.948592, 2.917609660461, 3535, 1664.308501654, 2000.113991226, 0.2288422885252, 220, 217734.4695546, 1530815.15678, 3.782952114321, 2096, 1201.905501453, 1529.880822012, 0.2223352726688, 158, 164149.0376753, 833380.8059681, 6.527896656177, 1079, 714.2907643572, 852.2363427499, 0.220933460167, 91, 107559.0940787, -186734.5611401, 13.61112244892],
"elettrico": [4340782.072558, 4197633.29363, 3926537.152086, 3869056.130099, 57481.02198707, 398791.3793874, 4748415.785268, 3586460.546228, 1129779.356189, 986896.2541351, 10197642.98796, 8548, 5, 0.7367386470759, 3157.989596015, 8201.641602385, 0.4879567277152, 0.92, 0.2091137156089, "Sì", 3202.798322995, 1.4, 386, 1127765.618842, 712103.4813855, 415662.1374561, 743957.3758509, -283153.0781723, -74864.16022253, 838656.8885412, 2543961.840595, 0.4709932787936, 2.133038670882, 2.006079330341, 138.2876923543, 71.23980641964, 2.017640802392, 450613.1168365, 375220.5167598, -166.4469841369, 602.5667784044, 0.3516133272862, 2543961.840595, 1336761.081167, 3695822.657601, 247977.514444, 30219451.04544, 8548, 1776.750462959, 1744.658089375, 0.1939334004894, 199, 203832.9385529, 1282878.023979, 1.915538857662, 8548, 3322.032992467, 2701.083839432, 0.2272340300637, 308, 342918.9749366, 2149956.483118, 1.915484129353, 8548, 3926.537152086, 3088.597448246, 0.2092112026907, 332, 391053.9770928, 2315088.582996, 2.13037032829, 8548, 4456.339906566, 3419.890409413, 0.1730805212946, 325, 386754.3441517, 1837674.203428, 2.843777318621, 8548, 5154.584134868, 3492.826278678, 0.16230364632, 339, 374399.1299809, 1567689.161565, 3.91026549681],
"termico": [4340782.072558, 4197633.29363, 1974366.791226, 1736823.862493, 237542.9287332, 2603958.210066, 2305463.993057, 2305463.993057, 0.0, 1892169.300573, 5033320.799419, 3811, 551, 0.8502996242117, 1974.366791226, 5033.320799419, 0.4891410720631, 0.92, 0.2306537133648, "Sì", 2156.376491846, 1.4, 260, 1127765.618842, 900785.7209293, 226979.8979124, 347255.8260219, -98566.01192325, -41729.91618618, 838656.8885412, 1627064.485538, 0.2663108480784, 3.998858236402, 3.633519407317, 126.7695732508, 58.93273182973, 3.694850937261, 263195.3102118, 206644.7807867, -151.8908826049, 131.6644910321, 0.2666869457171, 1627064.485538, 701654.9173975, 2628029.746318, 9.941913958755e-12, 13807433.06542, 7109, 1396.619392605, 1611.463572673, 0.233284533678, 185, 174174.5765582, 1275578.53772, 2.236056699494, 4828, 1836.040230735, 2137.868694849, 0.2318000614993, 242, 224142.2838422, 1806851.085813, 2.911011218102, 3811, 1974.366791226, 2305.463993057, 0.2306537133648, 260, 226979.8979124, 1627064.485538, 3.633519407317, 2773, 1956.953766428, 2329.766318579, 0.2268986527641, 255, 194867.7635054, 1168720.598883, 5.544580765059, 2205, 2039.82850336, 2221.025006777, 0.2334541712654, 260, 179082.6939535, 615922.2037364, 8.174994287166],
"piena": [4340782.072558, 4197633.29363, 4889456.0, 3868865.457846, 1020590.542154, 398791.3793874, 5552849.527638, 3658976.707813, 1893872.819825, 915362.3435519, 12285065.32663, 8548, 5, 0.6958394180681, 3221.842322366, 8095.081211975, 0.490132032375, 0.92, 0.2327348709234, "Sì", 3508.326279762, 1.4, 422, 1127765.618842, 760501.7141571, 367263.9046846, 800861.0056048, -372645.4149404, -93445.68597974, 838656.8885412, 2065231.513718, 0.4047457766531, 2.428308438814, 2.268340869166, 135.7560464617, 50.28450304437, 2.283526580869, 402744.4293905, 316904.6396874, -170.5728800625, 832.0216969948, 0.3690930826673, 2065231.513718, 792811.7256066, 3251606.793041, 248625.800105, 37494534.0, 8548, 1777.984, 1745.339134126, 0.1939208819757, 199, 203803.9214494, 1282589.652445, 1.915811528216, 8548, 3555.968, 2762.713943532, 0.2342954853006, 321, 334138.7017534, 2062018.382055, 1.965857199394, 8548, 4889.456, 3282.270950078, 0.2328107825263, 379, 351316.8492498, 1918792.876733, 2.370122181429, 8548, 7111.936, 3821.330633252, 0.2305771176268, 437, 275599.3846406, 729923.7004112, 5.440851870754, 8548, 10685.0, 4076.243483592, 0.2422625535148, 511, 172681.1215293, -456175.2716793, 8.478054734846],
"economico": [4340782.072558, 4197633.29363, 4476952.026595, 3669374.585498, 807577.4410974, 605367.0721302, 5084408.23323, 3808064.483128, 1240927.647351, 729777.0086302, 11248657.25241, 7827, 256, 0.7365338212211, 3353.118726294, 8424.946940385, 0.4898143292164, 0.92, 0.2330424864267, "Sì", 3656.039831162, 1.4, 440, 1127765.618842, 736219.3308402, 391546.2880015, 759259.0705536, -315014.9619526, -86577.82059948, 838656.8885412, 2577283.955262, 0.451070294839, 2.270677543713, 2.128344751695, 130.2070762462, 55.68699312829, 2.141909945876, 435117.1730948, 345435.6340786, -201.283251473, 655.0934638025, 0.3450793070674, 2577283.955262, 1163316.881087, 3950106.041937, 224537.4107645, 34122297.36626, 8548, 1777.984, 1745.339134126, 0.1939208819757, 199, 203803.9214494, 1282589.652445, 1.915811528216, 8378, 3485.103708353, 2748.57042376, 0.2343631085291, 319, 333860.824801, 2121428.906294, 1.967385085781, 7827, 4476.952026595, 3182.505574246, 0.2331081249216, 368, 355859.7747536, 2220020.407446, 2.339244702453, 6236, 5177.823692704, 3335.40208256, 0.2310775934588, 382, 313563.3579222, 1912156.671475, 3.502625156933, 5063, 6243.358012315, 3199.097772532, 0.2419152731752, 401, 269589.3052369, 1189703.062458, 5.430482484139],
"economico_gas_caro": [4340782.072558, 4197633.29363, 2489275.898368, 2359889.015485, 129386.8828834, 1980893.057074, 2855925.600111, 2469770.646623, 371375.3901572, 1727862.647007, 6287965.638557, 4520, 756, 0.7886567500596, 2489.275898368, 6287.965638557, 0.4883751997647, 0.92, 0.1919432999562, "Sì", 2299.893732902, 1.4, 277, 1127765.618842, 988048.2435284, 139717.3753132, 486370.722871, -314819.4536131, -53162.89394461, 838656.8885412, 459302.4770382, 0.1194168558652, 6.932584220723, 5.956213153804, 205.3484439495, 12.58204011175, 6.002523928473, 176184.9729186, 98964.03562945, -154.1119128997, 254.5104457432, 0.3025828596761, 459302.4770382, -815594.1650722, 1698975.648927, 0.0, 18534226.75627, 7732, 1595.960188071, 1667.005221056, 0.2103996368091, 191, 84320.93334279, 188231.4908637, 6.327391365206, 6188, 2532.866844694, 2297.935245253, 0.1703571599129, 256, 121753.9622109, 296272.8014596, 7.423227666423, 4520, 2489.275898368, 2204.351937779, 0.2303498104712, 253, 120902.9810756, 230974.7607436, 6.920849139533, 3205, 2544.907277766, 1994.026966631, 0.227810909132, 227, 78877.08996942, -594737.1225024, "non rientra", 1476, 1657.928705633, 1511.87606415, 0.204034753154, 184, 35936.09997815, -1153197.525174, 40.73897837802],
"elettrico_spento": [4340782.072558, 4197633.29363, 2002877.545062, 2002877.545062, 1.716671249596e-11, 2337904.527497, 2688849.703407, 1543867.988489, 1144981.714918, 2653765.305141, 5514671.975089, 2945, 296, 0.6431471444852, 1359.423582785, 3743.002238324, 0.48779266, 0.92, 0.1617026639828, "Sì", 1167.291673696, 1.387412587413, 139, 1127765.618842, 908992.9447215, 218772.6741202, 416435.0946768, -165262.3949705, -43103.02558611, 1410447.142404, 856411.1393937, 0.1274023989707, 7.311331188897, 6.254889835665, 196.9807912857, 83.11585118864, 6.447090104267, 227449.5414952, 198143.9086606, -39.89574969554, 403.7955061712, 0.4042018124764, 856411.1393937, -201048.3977105, 1964201.966008, 0.0, 7877467.237299, 8546, 1776.542462959, 1744.363816647, 0.1939315807462, 199, 203797.1767101, 1282897.064547, 1.915872853916, 8513, 3314.752992467, 2693.028361573, 0.2274406578481, 307, 342178.8371065, 2153562.237331, 1.919599315151, 7656, 3671.425152086, 2860.917894887, 0.2144374860979, 313, 372912.5452794, 2481878.72583, 2.232209343952, 5279, 3096.435906566, 2406.30437367, 0.1906817502515, 243, 317103.7005202, 2316076.963031, 3.452915249855, 2956, 2009.084134868, 1453.050397035, 0.179401386512, 150, 240431.0552596, 1379885.323258, 6.089063654523],
"sotto_soglia_75": [4340782.072558, 4197633.29363, 10667904.0, 4221156.657558, 6446747.342442, 119625.415, 12115308.0603, 4115029.025742, 8000279.03456, 82604.26788799, 26803778.89447, 8548, 5, 0.5515242117144, 3086.271769306, 7754.451681674, 0.4945654858872, 0.92, 0.2761797165295, "Sì", 3977.534844101, 1.3, 445, 1127765.618842, 1082872.398643, 44893.22019878, 1205200.828475, -985571.0320956, -209001.5761802, 1505560.582829, -2145354.646922, null, "non rientra", "non rientra", 150.0602377233, 0.9678207220153, 33.53648003334, 49296.27132532, -64981.53979508, -41.53883629084, 2554.25125775, 0.4434911376158, -2145354.646922, -3820751.006078, -752978.4479668, 0.0, 37494534.0, 8548, 1777.984, 1745.339134126, 0.1939208819757, 199, 203803.9214494, 1282589.652445, 1.915811528216, 8548, 3555.968, 2762.713943532, 0.2813479926961, 328, 334677.7017534, 2066390.15488, 1.962726119415, 8548, 4889.456, 3282.270950078, 0.280040309188, 388, 352009.8492498, 1924413.727509, 2.365545819244, 8548, 7111.936, 3821.330633252, 0.2780735482781, 448, 276446.3846406, 736793.6291363, 5.424556019336, 8548, 10685.0, 4076.243483592, 0.3157176240473, 487, 170833.1215293, -471164.2070796, 8.569766722602],
"norme_e_iva": [4340782.072558, 4197633.29363, 3063163.718769, 2733180.514659, 329983.2041099, 1555901.517651, 3540911.157957, 3135526.760574, 388478.0622555, 1328440.073729, 7767576.548668, 5709, 700, 0.7980211640664, 3063.163718769, 7767.576548668, 0.4479783975024, 0.85, 0.2621004135403, "Sì", 3504.835171542, 1.4, 422, 924398.0482309, 671848.5690281, 252549.4792027, 461697.8579521, -182363.8185578, -59278.56019162, 674960.0, 1893847.109494, 0.3668108853557, 2.855361227935, 2.648104989462, 118.5587849938, 47.44768675249, 2.672585198476, 285451.8473947, 252549.4792027, -119.4258825466, 413.2688469687, 0.3488587800063, 1893847.109494, 692649.9998695, 3155255.473583, 175780.1368438, 22519727.08149, 7683, 1581.758737603, 1603.193047556, 0.2674815449521, 222, 140943.3059269, 922062.2695878, 2.22625784774, 6822, 2732.030934965, 2424.825894276, 0.2933503246969, 331, 214540.0449835, 1531461.887891, 2.457440395214, 5709, 3063.163718769, 2670.651976443, 0.2894610521306, 359, 228781.6057693, 1619720.77111, 2.920850456812, 4481, 3227.370462828, 2737.940215771, 0.2786186644019, 356, 215949.599478, 1343464.740826, 4.078113288128, 3940, 3795.753791617, 2686.737734292, 0.2810482008966, 373, 216081.7661597, 1242118.157423, 5.553453312267],
"bollette_2025": [3377472.0, 3795874.393416, 2739734.125315, 2153004.510509, 586729.6148066, 1176704.420961, 3220911.282977, 2887917.724074, 316969.6603921, 1154008.840556, 7009869.095704, 5419, 774, 0.8028183939752, 2739.734125315, 7009.869095704, 0.4901928076019, 0.92, 0.1968652682125, "Sì", 2608.1094571, 1.4, 314, 896722.2423098, 663643.9004914, 233078.3418184, 464378.3751432, -197804.6771894, -57673.35613542, 823451.2, 1644687.183739, 0.2676918879618, 3.827368798903, 3.486192693244, 139.6202079917, 42.2816880978, 3.53293743887, 269416.3782259, 261296.4087851, -164.1170943031, 306.0501701658, 0.3100720362969, 1644687.183739, 401342.4328527, 2938436.059071, 162394.4330019, 20163860.19907, 7489, 1538.965087808, 1473.649955012, 0.1854978590796, 166, 155533.1289987, 1005297.912945, 2.457507228043, 6487, 2548.159200282, 2238.762748312, 0.2277509096944, 255, 225053.5867801, 1582256.841279, 2.852794902428, 5419, 2739.734125315, 2454.401415756, 0.2187932464299, 272, 212236.8746624, 1399172.160986, 3.824946863221, 4256, 2861.428604645, 2443.22224987, 0.2061579878508, 259, 160307.0300276, 437108.8990023, 6.654593651074, 3684, 3385.95745509, 2341.114443521, 0.2146076505461, 270, 132264.7952483, -23320.24725952, 11.06870499631]
}
""")


def vicini(a, b, tol=1e-9):
    if isinstance(a, str) or isinstance(b, str) or a is None or b is None:
        return a == b
    return abs(a - b) <= tol * max(1e-6, abs(a), abs(b))


@con_node
def test_parita_con_simula():
    base = caso_sintetico()
    casi = {n: {**base, **v} for n, v in varianti().items()}
    o = node("""
const out = {};
for (const [n, p] of Object.entries(ing.casi)) {
  const r = M.esegui(p, { dettaglio: true });
  let sx = 0; for (let k = 0; k < M.N_ORE; k++) sx += r.ore.x[k] * (k + 1);
  out[n] = [...ing.chiavi.map((k) => r[k]), ...r.VAN_scenari, r.TotFreddo, sx, ...r.dimensionamento.concat(r.dimensionamento_modelli).flatMap((d) => ing.taglie.map((k) => d[k]))];
}
console.log(JSON.stringify(out));""", dict(casi=casi, chiavi=CHIAVI, taglie=CHIAVI_TAGLIE))
    assert set(o) == set(ATTESI) == set(casi)
    nomi = CHIAVI + ["VAN1", "VAN2", "VAN3", "freddo", "x pesato"] + [f"{t}.{k}" for t in ("0,4", "0,8", "1,1", "1,6", "modello B") for k in CHIAVI_TAGLIE]
    for n in casi:
        assert len(o[n]) == len(ATTESI[n]) == len(nomi)
        diversi = [(n, k, a, b) for k, a, b in zip(nomi, o[n], ATTESI[n]) if not vicini(a, b)]
        assert not diversi, diversi[:5]
    # i casi toccano davvero i rami che dicono di toccare
    A = {n: dict(zip(nomi, v)) for n, v in ATTESI.items()}
    assert A["misto"]["freddo"] > 0 and A["sotto_soglia_75"]["EtaGlob"] < 0.75 and A["sotto_soglia_75"]["E_CHP"] < A["sotto_soglia_75"]["TotEel"] / 1000
    assert 0 < A["economico_gas_caro"]["TotOre"] < A["economico"]["TotOre"] and A["elettrico_spento"]["TotImm"] < 1e-6 < 1 < A["elettrico"]["TotImm"]


@con_node
def test_calendario_e_fasce():
    o = node("""
const out = {};
for (const a of [2023, 2024, 2025, 2026, 2027, 2028]) { const c = M.calendario(a, a >= 2026 ? `${a}-10-04` : null); const s = []; for (let k = 0; k < 8784; k++) if (c.valido[k]) s.push(c.fascia[k] + 1); out[a] = s.join(""); }
console.log(JSON.stringify(out));""")
    sys.path.insert(0, str(RADICE / "fase6-mercati"))
    try:
        from mercati_energia.fasce import festivi
    except ImportError:
        pytest.skip("fase6-mercati non importabile")
    for a, s in o.items():
        a, d, atteso = int(a), dt.date(int(a), 1, 1), []
        while d.year == a:
            fest = d in festivi(a) or d.weekday() == 6
            for h in range(24):
                atteso.append("3" if fest or h < 7 or h >= 23 else "2" if d.weekday() == 5 or h == 7 or h >= 19 else "1")
            d += dt.timedelta(1)
        assert s == "".join(atteso), a


@con_node
def test_bilanci_orari():
    """In ogni ora: P + prelievo = carico + immissione; calore prodotto = utile (al netto di carico e scarico) + dissipato."""
    p = caso_sintetico()
    tutte = {"R1": dict(attiva=True, QuotaAlta=0.5, QuotaFumi=0.45, QuotaBassa=0.05, TAlta=82, TFumi=115, TBassa=50, Mandata=80, Ritorno=60, BassaInclusa="No"),
             "R3": dict(attiva=True, Ritorno=74, PerditaPerK=0.01, Condensazione="No"), "R5": dict(attiva=True, CostoKWh=0, SegueAccumulo="Sì", Isteresi=0.2, PotAccumulo=300),
             "R6": dict(attiva=True, PortataAria=22, PotenzaSpecifica=0.25, Pompe=2), "C1": dict(attiva=True, PotImmMax=60),
             "T1": dict(attiva=True, TorreEl=0.025, Acqua=1.7, Spurgo=0.3, PrezzoAcqua=2, Manutenzione=10, FrigoAdAcqua="No"),
             "T3": dict(attiva=True, Priorita="assorbitore", NelCarico="Sì", CaricoMinimo=0.3, FattoreSottoMinimo=0.9), "D14": dict(attiva=True, Unita=2, SpazioM2=0),
             "FV": dict(attiva=True, Serie=[max(0, 200 - 40 * abs(k % 24 - 12)) for k in range(8784)]), "D6": dict(attiva=True)}
    casi = [{**p, "Codici": [[c] * 3] * 12, "opz": o, "Scala": 0.6} for c in (1, 2, 3, 4, 6) for o in ({}, tutte)]
    o = node("""
const out = [];
for (const p of ing) {
  const r = M.esegui(p, { dettaglio: true, dimensionamento: false }), O = r.ore, A = r.matrice, t = (n) => A[n].reduce((a, b) => a + b, 0);
  let el = 0, th = 0, cal = 0, acc = 0, neg = 0, imm = 0, s = 0;
  for (let k = 0; k < 8784; k++) {
    if (!r.calendario.valido[k]) continue;
    el = Math.max(el, Math.abs(O.Pel[k] - O.auto[k] - O.imm[k]));
    th = Math.max(th, Math.abs(O.Pt[k] + O.scarica[k] - O.utile[k] - O.carica[k] - O.diss[k]));
    const disp = k ? s * (1 - ing[0].PerdAcc) : 0; acc = Math.max(acc, Math.abs(O.soc[k] - (disp + O.carica[k] - O.scarica[k]))); s = O.soc[k];
    for (const n of ["Pel", "Pt", "utile", "diss", "caldaie", "auto", "imm", "prel", "soc", "carica", "scarica"]) neg = Math.min(neg, O[n][k]);
    imm = Math.max(imm, O.imm[k]);
  }
  const rete = t("Pel") + t("autoFV") + t("prel") - t("imm") - (t("el") - t("el_risp") + t("torre") + t("aux"));
  const calore = t("util") + t("scarica") + t("caldaie") - t("th");
  out.push({ el, th, acc, neg, imm, rete: rete / t("el"), calore: calore / t("th"), ore: (r.cause || []).reduce((a, c) => a + c.ore, 0), on: r.TotOre });
}
console.log(JSON.stringify(out));""", casi)
    for i, x in enumerate(o):
        assert x["el"] < 1e-9 and x["th"] < 1e-9 and x["acc"] < 1e-9 and x["neg"] > -1e-9, x
        assert abs(x["rete"]) < 1e-12 and abs(x["calore"]) < 1e-12 and x["on"] > 0, x
        if i % 2:
            assert x["imm"] <= 60 + 1e-9 and x["ore"] == 8784


# ---------------------------------------------------------------------------------------------- caso piatto e opzioni
ORE = 8760


def piatto(**k):
    """Carichi costanti: 100 kW elettrici e 60 kW termici per 8.760 ore; motore da 80 kWe con ηel = ηth = 40 % a ogni
    carico (80 kWt, 200 kW di gas), a piena potenza. In ogni ora: 80 autoconsumati, 20 dalla rete, 60 utili, 20 dissipati."""
    giorni = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    p = dict(NORME)
    p.update(Anno=2025, EtaCaldaie=0.9, PCI=10.0, AnnoCostruzione=2025, AnnoEsercizio=2026, PGcald=0.5, PGchp=0.4, PrezzoTEE=0, Tasso=0.0, Durata=10, VitaOre=1e6, CO2gas=2.0, TepEl=0.187,
             CatTermico="c", CatFrigo="c", CatElettrico="c", Categorie=["c"], Prof_termico=[[1, 1, 1]] * 24, Prof_frigo=[[1, 1, 1]] * 24, Prof_elettrico=[[1, 1, 1]] * 24,
             Tensione="< 0,45 kV", ZonaClima="Zona A", TipoRecupero="Acqua calda", IVAdet="Sì", SelCO2="rete", FattoriCO2={"rete": 0.2},
             PrezzoAcqF=[0.2, 0.2, 0.2], PrezzoCesF=[0.08, 0.08, 0.08], AccGasTh=0.0, AccGasEl=0.0, AccEl1=0.0, AccEl2=0.0, AccElFisso=0.0,
             GasFattM=[60 * 24 * g / 0.9 / 10 for g in giorni], ElMis=[100.0] * ORE, ElFattMF=[[0, 0, 0]] * 12, FrigoMese=[0] * 12,
             Mod=dict(kWe=80.0, el=[0.4] * 3, th=[0.4] * 3, xmin=0.5, eurkwe=1000.0, manut=10.0, orerev=0), Codici=[[4] * 3] * 12, ScaleDim=[0.5, 1.0])
    p.update(k)
    return p


def prova(casi, **opzioni):
    """Lista di (modifiche, opz) sul caso piatto → risultati di esegui (senza gli scenari pesanti)."""
    ing = []
    for mod, opz in casi:
        ing.append({**piatto(**mod), "opz": {c: {"attiva": True, **v} for c, v in opz.items()}})
    return node("""console.log(JSON.stringify(ing.map((p) => { try { const r = M.esegui(p, { dimensionamento: false });
  r.t = Object.fromEntries(Object.entries(r.matrice).map(([k, v]) => [k, Array.from(v).reduce((a, b) => a + b, 0)])); return r; } catch (e) { return { errore: e.message, mancanti: e.mancanti }; } })));""", ing)


def uno(opz, **mod):
    r = prova([(mod, opz)])[0]
    assert "errore" not in r, r.get("errore")
    return r


def av(r, codice):
    return next(a for a in r["avvisi"] if a["codice"] == codice)


q = pytest.approx


@con_node
def test_caso_piatto_a_mano():
    r = uno({})
    assert (r["TotEel"], r["TotAuto"], r["TotPrel"], r["TotUtile"], r["TotDissip"]) == (q(80 * ORE), q(80 * ORE), q(20 * ORE), q(60 * ORE), q(20 * ORE))
    # risparmio: 80 kWh × 0,20 + gas di caldaia 60/0,9/10 × 0,5 − gas 200/10 × 0,4 − manutenzione 0,8 → €/ora
    ora = 16 + 60 / 9 * 0.5 - 8 - 0.8
    assert r["Risparmio"] == q(ora * ORE) and r["InvTot"] == q(80000) and r["VAN"] == q(10 * ora * ORE - 80000)
    # rendimento globale 70 %: C = 1, E_CHP = 60; F_CHP = 200 − 20/0,4 = 150
    assert r["E_CHP"] == q(60 * 8.76) and r["F_CHP"] == q(150 * 8.76)
    assert r["PES"] == q(1 - 1 / (0.4 / 0.92 + 0.4 / ((0.53 + 0.00369) * 0.851)))
    assert r["opzioniAttive"] == []


@con_node
def test_opzioni_spente_e_neutre():
    neutre = {
        "C1": dict(PotImmMax=1e9), "C8": dict(PrezzoCO2=0, GiaNelGas="No", Base="chp"), "C10": dict(QuotaVenduta=0, QuotaAmmortamento=0), "C13": dict(Quota=0, Tasso=0.02, Anni=5),
        "D14": dict(Unita=1, SpazioM2=0), "E1": dict(Officina=0, Dogane=0, Verifiche=0, PraticaCAR=0, Misuratori=0),
        "R1": dict(QuotaAlta=0.5, QuotaFumi=0.45, QuotaBassa=0.05, TAlta=88, TFumi=115, TBassa=75, Mandata=70, Ritorno=50, BassaInclusa="Sì"),
        "R2": dict(Splittato="sì", QuotaIntercooler=0.08, TMaxSenzaSplit=59, Mandata=80, Ritorno=60), "R3": dict(Ritorno=65, PerditaPerK=0.01, Condensazione="No"),
        "R4": dict(OrigineCarico="bollette", QuotaPerdite=0.1, MisuraCalore="centrale"), "R5": dict(CostoKWh=0, Volumi=[1]), "R6": dict(PortataAria=22, PotenzaSpecifica=0, Pompe=0),
        "X3": {}, "X4": dict(EtaCaldaieOn=0.92), "X5": dict(FattoreEl=1, FattoreTh=1),
        "T1": dict(TorreEl=0, Acqua=0, Spurgo=0, PrezzoAcqua=0, Manutenzione=0, FrigoAdAcqua="No"), "T2": dict(TRecupero=90, COPminimo=0.45),
        "T3": dict(CaricoMinimo=0, FattoreSottoMinimo=1), "X2": dict(Tipo="libero", EER=3.4), "FV": dict(Serie=[0] * 8784),
        "D1": {}, "D2": {}, "D3": {}, "D4": {}, "D6": {}, "D8": {}, "D11": {}, "D12": dict(EtaSistema=0.46), "C2": {}, "C3": {}, "E3": {},
        "E4": dict(OreFatte=1, OreLimite=2, CostoRevisione=0, OreDopoRevisione=1, AnniTEEresidui=0), "L6": dict(EtaSistema=0.46), "L7": {}, "T4": dict(CostoAssorbitore=0, Quote=[0]),
    }
    o = node("""
const { neutre, p, chiavi } = ing, fuori = Object.keys(M.OPZIONI).filter((k) => !(k in neutre)), base = M.esegui(p, { dimensionamento: false }), diff = {};
for (const [k, v] of Object.entries(neutre)) {
  const r = M.esegui({ ...p, opz: { [k]: { attiva: true, ...v } } }, { dimensionamento: false });
  // spenta: gli stessi valori, ma senza «attiva»
  const s = M.esegui({ ...p, opz: { [k]: v } }, { dimensionamento: false });
  diff[k] = [r, s].map((y) => Math.max(...chiavi.map((c) => (typeof base[c] !== "number" ? (base[c] === y[c] ? 0 : 1) : Math.abs(base[c] - y[c]) / Math.max(1e-9, Math.abs(base[c]))))));
}
console.log(JSON.stringify({ fuori, diff, attive: base.opzioniAttive }));""", dict(neutre=neutre, p={**caso_sintetico()}, chiavi=CHIAVI))
    assert o["attive"] == [] and o["fuori"] == ["MARGINE"]
    for k, (accesa, spenta) in o["diff"].items():
        assert spenta == 0 and accesa < 1e-9, (k, accesa, spenta)


@con_node
def test_ingressi_obbligatori_e_prezzi():
    p = piatto()
    del p["PGchp"], p["PrezzoCesF"], p["PrezzoTEE"]
    o = node("""
const out = {}, prova = (f) => { try { return f(); } catch (e) { return { errore: e.message, mancanti: e.mancanti }; } };
out.gas = prova(() => M.esegui(ing.p));
const p2 = { ...ing.p, PGchp: 0.4 };
const r = prova(() => M.esegui(p2, { dimensionamento: false }));
out.vuoti = [r.R_Imm, r.ValoreTEE, r.CB, r.avvisi.map((a) => a.codice)];
const senza = { ...p2 }; delete senza.PrezzoAcqF; out.acquisto = prova(() => M.esegui(senza));
out.opzioni = Object.fromEntries(Object.keys(M.OPZIONI).map((k) => [k, prova(() => M.opzione({ opz: { [k]: { attiva: true } } }, k)).mancanti || []]));
out.piatti = M.opzione({ R4: "Sì", R4_OrigineCarico: "bollette", R4_QuotaPerdite: 0.1, R4_MisuraCalore: "utenze" }, "R4");
console.log(JSON.stringify(out));""", dict(p=p))
    assert o["gas"]["mancanti"] == ["PGchp"] and o["acquisto"]["mancanti"] == ["PrezzoAcqMF"]
    assert o["vuoti"][0] == 0 and o["vuoti"][1] == 0 and o["vuoti"][2] > 0 and {"X1", "C5"} <= set(o["vuoti"][3])
    m = o["opzioni"]
    assert any("PrezzoCO2" in x for x in m["C8"]) and any("PotImmMax" in x for x in m["C1"]) and any("PotenzaSpecifica" in x for x in m["R6"]) and any("PrezzoAcqua" in x for x in m["T1"])
    assert o["piatti"]["QuotaPerdite"] == 0.1 and o["piatti"]["PerditaFissa"] == 0
    for f in ("chp_calcolo.js", "car_calcolo.js", "chp_consumi.js"):
        codice = "\n".join(r for r in (SITO / f).read_text(encoding="utf-8").splitlines() if not r.lstrip().startswith("//"))
        assert not re.search(r"(?i)\b(pun|psv|igi|ttf|gme|eex)\b", codice) and "localStorage" not in codice and "fetch(" not in codice


@con_node
def test_nomi_del_foglio():
    """Gli ingressi scritti con i nomi definiti del foglio danno lo stesso risultato dei nomi del motore."""
    p = caso_sintetico()
    o = node("""
const { p } = ing, MODI = M.MODI, col = (v) => v.map((x) => [x]), f = { ...p, ...ing.extra };
for (const k of ["RefEl", "RefTh", "CorrClima", "PerdUE", "MappaDM", "PerdDM", "K", "Dom", "GG", "PrezzoAcqMF", "PrezzoCesMF", "Codici", "Mod", "DB", "FattoriCO2", "CO2rete"]) delete f[k];
const t = Object.keys(p.PerdUE), db = Object.entries(p.DB), g = (h) => db.map(([, d]) => [h(d)]);
Object.assign(f, { RefElAnni: col(p.RefEl.map((x) => x[0])), RefElVal: col(p.RefEl.map((x) => x[1])), RefThAnni: col(p.RefTh[0]), RefThVal: p.RefTh[1], ZoneClima: col(Object.keys(p.CorrClima)), CorrClima: col(Object.values(p.CorrClima)),
  ElencoTensioni: col(t), PerdUEimm: col(t.map((x) => p.PerdUE[x][0])), PerdUEaut: col(t.map((x) => p.PerdUE[x][1])), MappaDM: col(t.map((x) => p.MappaDM[x])), PerdDMimm: col(p.PerdDM.map((x) => x[0])), PerdDMaut: col(p.PerdDM.map((x) => x[1])),
  K_da: col(p.K.map((x) => x[0])), K_a: col(p.K.map((x) => x[1])), K_val: col(p.K.map((x) => x[2])), DomDa: col(p.Dom.map((x) => x[0])), DomA: col(p.Dom.map((x) => x[1])), DomAliq: col(p.Dom.map((x) => x[2])),
  GradiGiorno: col(p.GG), PrezzoAcqMese: p.PrezzoAcqMF, PrezzoCesMese: p.PrezzoCesMF, ElencoRegimi: [["altro"], ["mio"]], RegimeScelto: "mio", UsaPers: "No", RegimiTab: [Array(36).fill("Fermo"), p.Codici.flat().map((c) => MODI[c - 1])],
  ElencoModelli: col(db.map(([n]) => n)), ModelloScelto: "A", DB_kWe: g((d) => d.kWe), DB_el50: g((d) => d.el[0]), DB_el75: g((d) => d.el[1]), DB_el100: g((d) => d.el[2]), DB_th50: g((d) => d.th[0]), DB_th75: g((d) => d.th[1]), DB_th100: g((d) => d.th[2]),
  DB_min: g((d) => d.xmin), DB_eurkwe: g((d) => d.eurkwe), DB_manut: g((d) => d.manut), DB_orerev: g((d) => d.orerev), ElencoCO2: col(Object.keys(p.FattoriCO2)), FattoriCO2: col(Object.values(p.FattoriCO2)) });
const v = (r) => ing.chiavi.map((k) => r[k]), nd = { dimensionamento: false }, c1 = { ...p, opz: { C1: { attiva: true, PotImmMax: 60 } } };
console.log(JSON.stringify([v(M.esegui(p, nd)), v(M.esegui(f, nd)), v(M.esegui({ ...f, UsaPers: "Sì", MatricePers: Array(12).fill(Array(3).fill("Fermo")) }, nd)), v(M.esegui(c1, nd)), v(M.esegui({ ...f, C1: "Sì", LimImmissione: 60 }, nd)),
  M.esegui({ ...p, Tasso4: 0.05, CrescEl4: 0, CrescGas4: 0, PotCaldaie: 1 }, nd)].map((x) => (Array.isArray(x) ? x : { n: x.VAN_scenari.length, av: x.avvisi.map((a) => a.codice) }))));""", dict(p=p, extra={}, chiavi=CHIAVI))
    assert o[0] == o[1] and o[2][CHIAVI.index("TotOre")] == 0 and o[3] == o[4] != o[0]
    assert o[5]["n"] == 4 and "CALDAIE" in o[5]["av"]


@con_node
def test_opzioni_regolazione():
    # C1: carico 50, limite 20 kW → il motore si ferma a 70; limite 0 con carico 30 → 30 < 40 (minimo) → spento
    r = uno({"C1": dict(PotImmMax=20, CostoConnessione=5000), "D6": {}}, ElMis=[50.0] * ORE)
    assert r["TotEel"] == q(70 * ORE) and r["TotImm"] == q(20 * ORE) and r["InvTot"] == q(85000) and r["cause"][6]["ore"] == ORE
    r = uno({"C1": dict(PotImmMax=0), "D6": {}}, ElMis=[30.0] * ORE)
    assert r["TotEel"] == 0 and r["cause"][3]["ore"] == ORE
    # D6: inseguimento termico, 60 kWt su 80 → limitato dal calore; con 30 kWt (< 40) → spento per il calore
    assert uno({"D6": {}}, Codici=[[3] * 3] * 12)["cause"][7]["ore"] == ORE
    r = uno({"D6": {}}, Codici=[[3] * 3] * 12, MoltTh=0.5, FermoOre=[10] + [0] * 11)
    assert r["cause"][4]["ore"] == ORE - 10 and r["cause"][1]["ore"] == 10 and sum(c["ore"] for c in r["cause"]) == ORE
    # MARGINE: con elettricità a 0,02 €/kWh l'ora a piena potenza perde (1,6 + 3,33 − 8,8 < 0) → sempre spento
    r = uno({"MARGINE": {}, "D6": {}}, PrezzoAcqF=[0.02] * 3)
    assert r["TotOre"] == 0 and r["cause"][2]["ore"] == ORE and r["Risparmio"] == q(0)
    # D14: due unità da 40 kWe (minimo 20) con 60 kWt: due al 75 %; con 30 kWt una sola al 75 % dove l'unica da 80 sta spenta
    due = dict(Mod=dict(kWe=40.0, el=[0.4] * 3, th=[0.4] * 3, xmin=0.5, eurkwe=1000.0, manut=10.0, orerev=0), Codici=[[3] * 3] * 12)
    o14 = {"D14": dict(Unita=2, SpazioM2=30, CostoUnitaGrande=70000), "D6": {}}
    r = uno(o14, **due)
    assert r["TotEel"] == q(60 * ORE) and r["TotAvvii"] == 2 and r["Pel_n"] == 80 and r["InvTot"] == q(2 * 40000 + 30 * 1000) and av(r, "D14")["livello"] == "giallo"
    r = uno(o14, **due, MoltTh=0.5)
    assert r["TotEel"] == q(30 * ORE) and r["TotAvvii"] == 1 and r["OreUnita"] == q(ORE / 2)


@con_node
def test_opzioni_calore():
    # R1: mandata 80, ritorno 60. Alta a 80 °C: (75−60)/20 = 0,75; fumi 1; bassa a 60: 0 → 0,5·0,75 + 0,45 = 0,825 → 66 kWt usabili
    r1 = dict(QuotaAlta=0.5, QuotaFumi=0.45, QuotaBassa=0.05, TAlta=80, TFumi=115, TBassa=60, Mandata=80, Ritorno=60, BassaInclusa="Sì")
    r = uno({"R1": r1}, MoltTh=2)
    assert r["TotUtile"] == q(66 * ORE) and r["TotDissip"] == q(14 * ORE)
    # in inseguimento termico il motore sale per compensare: 49,5 kWt utili → 60 kWt prodotti → 60 kWe
    assert uno({"R1": r1}, MoltTh=49.5 / 60, Codici=[[3] * 3] * 12)["TotEel"] == q(60 * ORE)
    # R2 da sola: senza split e mandata 80 → −8 %. Con R1 la stessa quota si conta una volta sola, alla sua temperatura (58−5 < 60 → 0)
    r2 = dict(Splittato="no", QuotaIntercooler=0.08, TMaxSenzaSplit=58, Mandata=80, Ritorno=60)
    assert uno({"R2": r2}, MoltTh=2)["TotUtile"] == q(80 * 0.92 * ORE)
    assert uno({"R2": {**r2, "Mandata": 65}}, MoltTh=2)["TotUtile"] == q(80 * ORE)
    assert uno({"R1": r1, "R2": r2}, MoltTh=2)["TotUtile"] == q(80 * (0.42 * 0.75 + 0.45) * ORE)
    # R3: ritorno 75 → −5 %; a condensazione con ritorno 30 → +10 % di calore prodotto
    assert uno({"R3": dict(Ritorno=75, PerditaPerK=0.01, Condensazione="No")}, MoltTh=2)["TotUtile"] == q(76 * ORE)
    r = uno({"R3": dict(Ritorno=30, PerditaPerK=0.01, Condensazione="Sì", Bonus30=0.1)}, MoltTh=2)
    assert r["TotUtile"] == q(88 * ORE) and r["TotPth"] == q(88 * ORE)
    # R1 e R3: la riduzione tocca solo la quota alta
    assert uno({"R1": r1, "R3": dict(Ritorno=80, PerditaPerK=0.01, Condensazione="No")}, MoltTh=2)["TotUtile"] == q(80 * (0.5 * 0.75 * 0.9 + 0.45) * ORE)
    # X5: ηe 0,38 e ηt 0,38 → gas 80/0,38, calore invariato (80 kWt); X4: 60 kWt di carico su 120, resto a 0,8
    r = uno({"X5": dict(FattoreEl=0.95, FattoreTh=0.95)})
    assert r["TotComb"] == q(80 / 0.38 * ORE) and r["TotPth"] == q(80 * ORE)
    r = uno({"X4": dict(EtaCaldaieOn=0.8)}, MoltTh=2)
    assert r["GasPre"] == q(120 / 9 * ORE) and r["GasPost"] == q(40 / 8 * ORE)
    # R6: 22 × 80 kWt × 0,25 / 1000 + 1,56 = 2 kW: carico a 102, prelievo 22; niente accisa sugli ausiliari
    r = uno({"R6": dict(PortataAria=22, PotenzaSpecifica=0.25, Pompe=1.56)}, AccEl1=0.01)
    assert r["TotPrel"] == q(22 * ORE) and r["C_AccPost"] == q(r["C_AccPre"])


@con_node
def test_opzioni_rete_e_accumulo():
    # R4 (a): dalle bollette il carico non cambia; per il PES il calore alle utenze è (60 − 5)·0,9 = 49,5
    base = uno({})
    r = uno({"R4": dict(OrigineCarico="bollette", QuotaPerdite=0.1, PerditaFissa=100, DeltaT=50, MisuraCalore="utenze"), "L6": dict(EtaSistema=0.46)})
    assert r["TotCaricoTh"] == q(base["TotCaricoTh"]) and r["Risparmio"] == q(base["Risparmio"], rel=1e-12)      # qui i certificati valgono 0 €
    assert r["EtaGlob"] == q((80 + 49.5) / 200) and r["E_CHP"] == q(49.5 * 8.76)
    # L6: tutto il calore è cogenerato; fP = (200 − 80/0,46)/49,5
    assert r["rete"]["quotaCogenerata"] == q(1) and r["rete"]["fPnren"] == q((200 - 80 / 0.46) / 49.5) and r["rete"]["fPren"] == 0
    # R4 (b): fabbisogno 49,5 alle utenze → carico 60; il gas delle bollette non si usa e non si somma
    fab = dict(OrigineCarico="fabbisogno", QuotaPerdite=0.1, PerditaFissa=100, DeltaT=50, MisuraCalore="utenze")
    r2 = uno({"R4": {**fab, "FabbisognoTh": [49.5] * ORE}})
    assert r2["TotCaricoTh"] == q(60 * ORE) and r2["EtaGlob"] == q(r["EtaGlob"])
    assert "contiene già le perdite" in prova([({}, {"R4": fab})])[0]["errore"]
    # R5: carico termico 40 e 120 a metà giornata; il dissipato delle ore basse riempie l'accumulo e lo si usa nelle alte
    alt = dict(Prof_termico=[[1, 1, 1] if h < 12 else [3, 3, 3] for h in range(24)], MoltTh=80 / 60, CapAcc=480)
    r = uno({"R5": dict(CostoKWh=10, Volumi=[0, 0.5, 1])}, **alt)
    assert [v["dissipato"] for v in r["volumi"]] == q([40 * 12 * 365 / 1000, 240 * 365 / 1000, 0], abs=1e-9) and r["InvTot"] == q(80000 + 4800)
    assert r["volumi"][1]["VAN"] == q(10 * r["volumi"][1]["risparmio"] - 80000 - 2400)
    # potenza dell'accumulo 10 kW: ne carica 120 al giorno; scarica vietata in F1 → meno calore recuperato
    r = uno({"R5": dict(CostoKWh=0, PotAccumulo=10, Volumi=[1])}, **alt)
    assert r["t"]["carica"] == q(120 * 365) and r["t"]["scarica"] == q(120 * 365)
    assert uno({"R5": dict(CostoKWh=0, CaricaF1="Sì", Volumi=[1])}, **alt)["t"]["scarica"] < 480 * 365 * 0.99
    # caldaia in alternativa: nelle 12 ore con carico sopra gli 80 kWt il motore si ferma
    assert uno({"R5": dict(CostoKWh=0, Caldaia="alternativa", Volumi=[1])}, **{**alt, "CapAcc": 1e-6})["TotOre"] == 12 * 365
    # segue l'accumulo: carico 30 kWt (sotto il minimo di 40), prima sempre spento; ora lavora a cicli e con l'isteresi fa meno avviamenti
    basso = dict(MoltTh=0.5, CapAcc=400, Codici=[[3] * 3] * 12)
    a, b = (uno({"R5": dict(CostoKWh=0, SegueAccumulo="Sì", Isteresi=i, Volumi=[1])}, **basso) for i in (0, 0.2))
    assert uno({}, **basso)["TotOre"] == 0 and a["TotOre"] > 0 and b["TotDissip"] == q(0, abs=1e-6)
    assert b["TotAvvii"] < a["TotAvvii"] and b["TotUtile"] == q(30 * ORE, rel=0.01)


FREDDO = dict(FrigoMese=[26 * 24 * g for g in [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]], PotAss=13.0, COPass=0.65, EERfrigo=4.0)


@con_node
def test_opzioni_freddo():
    # base: 20 kWt in eccesso × 0,65 = 13 kWf (potenza e fabbisogno 26 bastano) → −3,25 kW elettrici, niente dissipazione
    r = uno({}, **FREDDO)
    assert r["TotFreddo"] == q(13 * ORE) and r["TotPrel"] == q((20 - 3.25) * ORE) and r["TotDissip"] == q(0, abs=1e-6)
    # T1: smaltito 13 + 20 = 33 kW: torre 0,825 kW, acqua 33 × 1,7 × 1,3 / 1000 m³ × 2 €, 13 kWf × 30 €
    t1 = dict(TorreEl=0.025, Acqua=1.7, Spurgo=0.3, PrezzoAcqua=2, Manutenzione=30, FrigoAdAcqua="No")
    x = uno({"T1": t1}, **FREDDO)
    assert x["TotPrel"] == q((20 - 3.25 + 0.825) * ORE) and x["C_Acqua"] == q(33 * 1.7 * 1.3 / 1000 * 2 * ORE) and x["C_ManAss"] == q(390)
    assert r["Risparmio"] - x["Risparmio"] == q(0.825 * 0.2 * ORE + x["C_Acqua"] + 390 - r["ValoreTEE"] + x["ValoreTEE"])
    # frigo evitato ad acqua: si toglie la sua torre, 13 × 1,25 = 16,25 kW smaltiti
    assert uno({"T1": {**t1, "FrigoAdAcqua": "Sì"}}, **FREDDO)["TotPrel"] == q((20 - 3.25 + 0.025 * (33 - 16.25)) * ORE)
    # T2: a 84 °C COP = 0,45 + 0,2 × 4/8 = 0,55 → 11 kWf; a 79 °C fermo; doppio effetto solo sul 45 % dei fumi (36 kWt, ne bastano 10,8)
    t2 = dict(TRecupero=84, COPminimo=0.45)
    x = uno({"T2": t2}, **FREDDO)
    assert x["TotFreddo"] == q(11 * ORE) and [d["freddo"] for d in x["copDegradato"]] == q([11 * 0.95 * 8.76, 11 * 0.9 * 8.76])
    x = uno({"T2": {**t2, "TRecupero": 79}}, **FREDDO)
    assert x["TotFreddo"] == 0 and av(x, "T2")["livello"] == "rosso"
    assert uno({"T2": {**t2, "DoppioEffetto": "Sì", "COPdoppio": 1.2, "QuotaFumi": 0.1}}, **{**FREDDO, "PotAss": 26.0})["TotFreddo"] == q(8 * 1.2 * ORE)
    # T3: priorità all'assorbitore: 20 kWt a lui comunque, alle utenze 60; con 30 kWf chiesti ne prende 46 e alle utenze restano 34
    x = uno({"T3": dict(Priorita="assorbitore", CaricoMinimo=0, FattoreSottoMinimo=1)}, **{**FREDDO, "PotAss": 26.0})
    assert x["TotFreddo"] == q(26 * ORE) and x["t"]["util"] == q(40 * ORE) and x["TotCaldaie"] == q(20 * ORE) and x["PotAssProposta"] == q(0.5 * 80 * 0.65)
    # sotto il 30 % del carico (13 su 60 kWf) il COP scende a 0,9 × 0,65
    x = uno({"T3": dict(CaricoMinimo=0.3, FattoreSottoMinimo=0.9)}, **{**FREDDO, "PotAss": 60.0})
    assert x["TotFreddo"] == q(20 * 0.585 * ORE)
    # l'assorbitore nel calore da inseguire: 60 + 13/0,65 = 80 → piena potenza invece di 60
    assert uno({"T3": dict(NelCarico="Sì", CaricoMinimo=0, FattoreSottoMinimo=1)}, **{**FREDDO, "Codici": [[3] * 3] * 12})["TotEel"] == q(80 * ORE)
    # X2: EER per tipo di frigorifero; 6,5 fa scattare gli avvisi
    assert uno({"X2": dict(Tipo="vite ad acqua")}, **FREDDO)["TotPrel"] == q((20 - 13 / 5) * ORE)
    x = uno({"X2": dict(Tipo="centrifugo", EER=6.5)}, **FREDDO)
    assert x["TotPrel"] == q((20 - 2) * ORE) and sum(a["codice"] == "X2" for a in x["avvisi"]) == 2
    # T4: taglie × assorbitori; con quota 0,25 → 0,25 × 80 × 0,65 = 13 kWf e l'investimento sale di 13 × 400
    x = uno({"T4": dict(CostoAssorbitore=400, Quote=[0, 0.25])}, **{**FREDDO, "PotAss": 0})
    g = {(y["scala"], y["quota"]): y for y in x["trigenerazione"]}
    assert len(g) == 4 and g[1, 0.25]["kWf"] == q(13) and g[1, 0]["freddo"] == 0 and g[1, 0.25]["estate"]["dissipato"] == q(0, abs=1e-9)
    assert g[1, 0.25]["VAN"] - g[1, 0]["VAN"] == q(10 * (g[1, 0.25]["risparmio"] - g[1, 0]["risparmio"]) - 5200)


@con_node
def test_opzioni_economia():
    base = uno({})
    R, ora_gas = base["Risparmio"], 20.0                       # 20 Sm³/h del cogeneratore; caldaie evitate 6,667
    # C8: 20 Sm³ × 2 kg × 50 €/t = 2 €/h dal 2028; il primo anno è il 2026 → 8 anni su 10
    r = uno({"C8": dict(PrezzoCO2=50, GiaNelGas="No", Base="chp")})
    assert r["Risparmio"] == q(R) and base["VAN"] - r["VAN"] == q(8 * 2 * ORE)
    r = uno({"C8": dict(PrezzoCO2=50, GiaNelGas="No", Base="differenza", AnnoInizio=2026)})
    assert R - r["Risparmio"] == q((ora_gas - 60 / 9) * 2 * 0.05 * ORE) and base["VAN"] - r["VAN"] == q(10 * (R - r["Risparmio"]))
    assert uno({"C8": dict(PrezzoCO2=50, GiaNelGas="Sì", Base="chp", AnnoInizio=2026)})["VAN"] == q(base["VAN"])
    # C10: metà del calore (30 kWh/h) venduta a 0,5/(0,9·10) + 0,01; il gas evitato di quella parte non è del titolare
    c10 = dict(QuotaVenduta=0.5, QuotaAmmortamento=10)
    r = uno({"C10": c10})
    assert r["RicavoCalore"] == q(30 * ORE * (0.5 / 9 + 0.01)) and r["Risparmio"] - R == q(30 * ORE * 0.01)
    r = uno({"C10": {**c10, "MinimoContratto": 400}})
    assert r["CaloreFatturato"] == 400000 and r["Risparmio"] - R == q(400000 * (0.5 / 9 + 0.01) - 30 * ORE * 0.5 / 9)
    # C13: metà a tasso 0 in 5 anni con tasso di sconto nullo → stesso VAN, esborso dimezzato; al 5 % gli interessi della rata costante
    r = uno({"C13": dict(Quota=0.5, Tasso=0, Anni=5)})
    assert r["VAN"] == q(base["VAN"]) and r["scenari"][0]["flussi"][0] == q(-40000) and r["Finanziamento"]["rata"] == q(8000)
    r = uno({"C13": dict(Quota=0.5, Tasso=0.05, Anni=5)})
    rata = 40000 * 0.05 / (1 - 1.05 ** -5)
    assert r["Finanziamento"]["rata"] == q(rata) and base["VAN"] - r["VAN"] == q(5 * rata - 40000)
    # E1: costi annui e misuratori; ciò che manca è segnalato; «già nel contratto» → 0
    r = uno({"E1": dict(Officina=300, Dogane=200, Misuratori=1500)})
    assert R - r["Risparmio"] == q(500) and r["InvTot"] == q(81500) and "Verifiche, PraticaCAR" in av(r, "E1")["testo"]
    assert uno({"E1": dict(Officina=300, CompresiNelContratto="Sì")})["Risparmio"] == q(R)
    # X3: micro (< 50 kWe) mai sotto 1.000 €; sopra, vuota è un errore; curva €/MWhe con la taglia
    micro = dict(Mod=dict(kWe=40.0, el=[0.4] * 3, th=[0.4] * 3, xmin=0.5, eurkwe=1000.0, manut=10.0, orerev=0), SogliaMicroKW=50)
    assert uno({"X3": {}}, **micro)["C_Man"] == q(40 * 8.76 * 10 + 1000)
    e = prova([(dict(SogliaMicroKW=50), {"X3": {}})])[0]
    assert e["mancanti"] == ["ManutFissa"]
    assert uno({"X3": dict(Curva=[[40, 20], [160, 10]])}, ManutFissa=100)["C_Man"] == q(80 * 8.76 * 15 + 100)


@con_node
def test_opzioni_scenari():
    base = uno({})
    R = base["Risparmio"]
    # C2 a funzionamento fisso: S_el −20 %, materia gas +20 %; pareggio 1 − R/S_el. Il modo 4 non guarda i prezzi
    r = uno({"C2": {}})["forbice"]
    atteso = R - 0.2 * base["S_el"] + 0.2 * base["S_gas"]
    assert r["funzionamentoFisso"]["risparmio"] == q(atteso) and r["regolazioneRifatta"]["risparmio"] == q(atteso) and not r["regolazioneCambia"]
    assert r["pareggioFisso"] == q(1 - R / base["S_el"]) and r["rapportoOggi"] == q(0.5)
    # economico: seguendo il calore (60 kWe) il margine dell'ora si annulla a (6 + 0,6 − 3,333)/60 €/kWh; a 0,05 è spento.
    # Con 0,1 €/h di costi fissi il pareggio annuo sta più su
    eco = dict(Codici=[[6] * 3] * 12, ManutFissa=876)
    f = uno({"C2": dict(VarEl=-0.75, VarGas=0)}, **eco)["forbice"]
    soglia = (6.6 - 60 / 18) / 60 / 0.2
    assert f["regolazioneCambia"] and f["funzionamentoFisso"]["ore"] == ORE and f["regolazioneRifatta"]["ore"] == 0 and f["regolazioneRifatta"]["risparmio"] == q(-876)
    assert f["pareggioRifatto"] == q(soglia + 0.1 / 12, rel=1e-6) and f["regolazioneRifatta"]["costo"] < f["funzionamentoFisso"]["costo"]
    assert uno({"C2": {}}, Codici=[[6] * 3] * 12)["forbice"]["pareggioRifatto"] is None
    # E3: disponibilità k → k·R; fermo definitivo all'anno 6 → 6 anni di flussi
    s = uno({"E3": {}})["scenariFermo"]
    assert [x["risparmio"] for x in s] == q([0.95 * R, 0.85 * R, 0.95 * R, 0.85 * R])
    assert [x["VAN"] for x in s] == q([9.5 * R - 80000, 8.5 * R - 80000, 5.7 * R - 80000, 5.1 * R - 80000])
    # E4: restano 17.520 ore = 2 anni; con la revisione altri 6 → 8 anni; dismettere costa 3.000
    r = uno({"E4": dict(OreFatte=42480, OreLimite=60000, CostoRevisione=50000, OreDopoRevisione=52560, AnniTEEresidui=0, CostoDismissione=3000)})
    assert [x["VAN"] for x in r["esistente"]] == q([2 * R, 8 * R - 50000, -3000]) and r["esistenteMigliore"] == "revisionare"


@con_node
def test_opzioni_controlli():
    r = uno({"D1": {}, "D2": {}, "D3": {}, "D4": {}, "D8": {}, "D11": {}, "D12": dict(EtaSistema=0.46), "C3": {}, "L7": {}})
    liv = {a["codice"]: (a["livello"], a["valore"]) for a in r["avvisi"]}
    assert liv["D1"] == ("verde", ORE) and av(r, "D1")["gasPerKWe"] == q(20 * ORE / 80) and liv["D2"] == ("verde", 12) and liv["D2e"] == ("verde", 1)
    assert liv["D3"] == ("giallo", q(60)) and av(r, "D3")["rapporto"] == q(80 / 60) and liv["D4"][0] == "verde"
    assert liv["D8"] == ("verde", q(60 * 8.76 / 80)) and liv["D11"] == ("giallo", q(0.25))
    assert r["primariaAnnua"] == q((80 / 0.46 + 60 / 0.9 - 200) * 8.76) and r["primariaMensile"][1] == q((80 / 0.46 + 60 / 0.9 - 200) * 0.672)
    m = r["costoMarginale"]
    assert m["elettricita"][0][0] == q(0.2) and m["calore"][0][0] == q(0) and m["prezzoEvitato"][5][2] == q(0.2)
    assert m["kWhProdotto"][0][0] == q((8 + 0.8 - 60 / 18) / 80)
    # senza dissipazione e con le caldaie accese il calore in più costa gas di caldaia
    assert uno({"C3": {}}, MoltTh=2)["costoMarginale"]["calore"][0][0] == q(0.5 / 9)
    t = r["tepEntranti"]
    assert t["prima"] == q((60 / 0.9 * 0.086 + 100 * 0.187) * 8.76) and t["dopo"] == q((200 * 0.086 + 20 * 0.187) * 8.76) and t["TJdopo"] == q(220 * ORE * 3.6e-6)
    # soglie: poche ore, taglia oltre il carico di base in inseguimento elettrico, immissione oltre il 30 %
    fermo = dict(Codici=[[4] * 3] * 4 + [[5] * 3] * 8)
    r = uno({"D1": {}, "D2": {}, "D8": {}}, **fermo)
    assert av(r, "D1")["livello"] == "rosso" and av(r, "D2")["valore"] == 4 and av(r, "D2e")["livello"] == "giallo" and av(r, "D8")["livello"] == "giallo"
    assert av(uno({"D1": {}}, Codici=[[4] * 3] * 6 + [[5] * 3] * 6), "D1")["livello"] == "giallo"
    assert av(uno({"D4": {}}, Codici=[[2] * 3] * 12, ElMis=[70.0] * ORE), "D4")["livello"] == "giallo"
    assert av(uno({"D4": {}}, ElMis=[50.0] * ORE), "D4")["quotaImmessa"] == q(30 / 80)


@con_node
def test_fotovoltaico():
    fv = [50.0 if 8 <= k % 24 < 18 else 0.0 for k in range(ORE)]
    r = uno({"FV": dict(Serie=fv)})
    n = 10 * 365                                               # ore con 50 kW di FV: restano 50 kW, il motore ne immette 30
    assert r["TotImm"] == q(30 * n) and r["TotAuto"] == q(80 * (ORE - n) + 50 * n) and r["TotPrel"] == q(20 * (ORE - n))
    assert r["C_ElPre"] == q((100 * ORE - 50 * n) * 0.2) and r["QuotaImm"] == q(30 * n / (80 * ORE))
    # limite d'immissione 10 kW e FV da 130: il FV si taglia a 110 anche prima del cogeneratore, che resta spento
    r = uno({"FV": dict(Serie=[130.0] * ORE), "C1": dict(PotImmMax=10)})
    assert r["TotEel"] == 0 and r["t"]["fvPerso"] == q(20 * ORE) and r["Risparmio"] == q(0, abs=1e-6)


# ---------------------------------------------------------------------------------------------- norme
def test_parametri_json():
    d = json.loads(PARAMETRI.read_text(encoding="utf-8"))
    chiavi = [x["chiave"] for x in d["parametri"]]
    assert len(chiavi) == len(set(chiavi)) and {x["stato"] for x in d["parametri"]} == {"verificato sul testo", "da verificare"}
    for x in d["parametri"]:
        assert x["atto"] and x["verificato_il"] and (x["url"] or x["stato"] == "da verificare"), x["chiave"]
    assert d["differenze"] and all(y["chiave"] in chiavi for y in d["differenze"])


@con_node
def test_norme_e_accise():
    o = node("""
const p = { ...norme, AnnoCostruzione: 2025, AnnoEsercizio: 2026, Tensione: "< 0,45 kV", ZonaClima: "Zona A", TipoRecupero: "Acqua calda" };
const a = { ...p, CorrClima: { "Zona A": 0 } };
console.log(JSON.stringify({
  norme, esempio: CAR.refE(a, 0.15).valore, vecchia: [CAR.refE({ ...p, AnnoCostruzione: 2010 }, 0).base, CAR.refH({ ...p, AnnoCostruzione: 2010 })], nuova15: CAR.refE({ ...p, AnnoCostruzione: 2015, AnnoEsercizio: 2025 }, 0).base,
  K: [0.5, 1, 2, 3, 20].map((x) => CAR.kMedio(norme.K, x)), Kunico: CAR.kMedio(norme.K, 3, "unico"),
  quota: [CAR.quotaChp(42, 33, 100, 1, 0.75), CAR.quotaChp(42, 32, 100, 0.75, 0.75)],
  gas: CAR.accisaGas(norme, 1000, 260), dom: CAR.accisaGasDomestica(norme.Dom, 2000), el: [100000, 500000, 1300000].map((x) => CAR.accisaElettricaMese(norme, x)),
  co2: CAR.co2Specifica(40, 40, 100, 212.7) }));""")
    for k, v in NORME.items():
        assert json.loads(json.dumps(o["norme"][k])) == json.loads(json.dumps(v)), k
    assert o["esempio"] == q(0.454, abs=5e-4)                   # esempio del Reg. 2015/2402, all. IV
    # unità del 2010 nel 2026: riferimenti di un'unità di 10 anni (2016)
    assert o["vecchia"] == [0.53, 0.92] and o["nuova15"] == 0.525
    assert o["K"] == q([1.4, 1.4, 1.35, 4 / 3, (1.4 + 9 * 1.3 + 10 * 1.2) / 20]) and o["Kunico"] == 1.3
    s, t = o["quota"]
    assert s["E_CHP"] == 42 and s["F_CHP"] == 100 and t["E_CHP"] == q(24) and t["F_CHP"] == q(100 - 18 / 0.42)
    assert o["gas"]["euro"] == q(220 * 0.000135 + 40 * 0.012498) and o["dom"] == q(120 * 0.044 + 360 * 0.175 + 1080 * 0.17 + 440 * 0.186)
    assert o["el"] == q([1250, 2500 + 2250, 2500 + 4820]) and o["co2"] == q(265.875)


@con_node
def test_budget_di_dissipazione():
    o = node("""
const p = { ...norme, AnnoCostruzione: 2025, AnnoEsercizio: 2026, Tensione: ">= 12 - < 50 kV", ZonaClima: "Zona A", TipoRecupero: "Acqua calda" };
const re = CAR.refE(p, 0).valore, d = { E: 4200, H: 4000, F: 10000, etaE: 0.42, etaT: 0.43, RefE: re, RefH: 0.92, sogliaPES: 0.1 };
const b = CAR.budget({ ...d, potenzaKW: 1000 }), r = CAR.budget({ ...d, r: 0.3 });
const fissa = CAR.budgetBisezione({ ...d, refEdi: () => re }), varia = CAR.budgetBisezione({ ...d, sogliaGlob: 0.3, qImm: 1, refEdi: (E, I) => CAR.refE(p, I / E).valore });
const fissaP = CAR.budgetBisezione({ ...d, sogliaGlob: 0.3, refEdi: () => re }), chiusaP = CAR.budget({ ...d, sogliaGlob: 0.3 });
console.log(JSON.stringify({ re, b, r, fissa, varia, fissaP, chiusaP, sotto: CAR.budget({ ...d, H: 3000 }), ore: CAR.budget({ ...d, potenzaKW: 1000, oreRimaste: 500 }), dis: CAR.budget({ ...d, potenzaKW: 1000, oreRimaste: 2000, dissipatoreKW: 200 }) }));""")
    b = o["b"]
    assert b["margineGlob"] == q(700) and b["oreInPiu"]["MWhe"] == q(700 / (0.75 / 0.42 - 1)) and b["oreInPiu"]["dissipati"] == q(912.1212, abs=1e-3)
    assert b["oreInPiu"]["limite"] == "rendimento globale" and b["oreInPiu"]["limiti"]["PES"] == q(3102, abs=1) and b["caloreSostituito"]["dissipati"] == q(700)
    x = b["oreInPiu"]["MWhe"]                                  # riprova: rendimento globale esattamente 75 %
    assert (4200 + x + 4000) / (10000 + x / 0.42) == q(0.75) and b["oreInPiu"]["ore"] == q(x)
    x = o["r"]["oreInPiu"]["MWhe"]
    assert (8200 + x + 0.3 * x * 43 / 42) / (10000 + x / 0.42) == q(0.75) and o["r"]["oreInPiu"]["dissipati"] == q(0.7 * x * 43 / 42)
    y = b["oreInPiu"]["limiti"]["PES"]                         # riprova del PES 10 %
    assert 1 - (10000 + y / 0.42) / ((4200 + y) / o["re"] + 4000 / 0.92) == q(0.1)
    assert o["fissa"]["oreInPiu"]["MWhe"] == q(b["oreInPiu"]["MWhe"]) and o["fissaP"]["oreInPiu"]["MWhe"] == q(o["chiusaP"]["oreInPiu"]["MWhe"])
    # con l'elettricità in più tutta immessa RefE sale e il margine del PES si riduce
    x = o["varia"]["oreInPiu"]["MWhe"]
    qi = x / (4200 + x)
    assert x < o["fissaP"]["oreInPiu"]["MWhe"]
    assert 1 - (10000 + x / 0.42) / ((4200 + x) / (0.53369 * (0.935 * qi + 0.914 * (1 - qi))) + 4000 / 0.92) == q(0.1, abs=1e-6)
    assert o["sotto"]["oreInPiu"]["MWhe"] == 0 and o["sotto"]["superatoDi"] == q(300)
    assert o["ore"]["oreInPiu"]["limite"] == "ore rimaste" and o["ore"]["oreInPiu"]["MWhe"] == 500
    assert o["dis"]["oreInPiu"]["limite"] == "dissipatore" and o["dis"]["oreInPiu"]["dissipati"] == q(400)


@con_node
def test_tempi():
    """Limiti larghi: servono solo ad accorgersi di un rallentamento grave."""
    o = node("""
const p = M.prepara(ing); M.esegui(p); const t = (f) => { const a = performance.now(); f(); return performance.now() - a; };
console.log(JSON.stringify([t(() => M.esegui(p, { dimensionamento: false })), t(() => M.esegui({ ...p, ScaleDim: [0.2, 0.4, 0.6, 0.8, 0.9, 1, 1.1, 1.2, 1.4, 1.6] }))]));""", caso_sintetico())
    assert o[0] < 1000 and o[1] < 6000
