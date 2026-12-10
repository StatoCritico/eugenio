"""Intensità di carbonio oraria delle zone di mercato e flussi tra le zone (10/12/2026, richiesta di Paolo).

Per la pagina «Carichi elettrici nazionali»: per ogni ora, per le sette zone di mercato e per l'Italia,
  - intensità della PRODUZIONE della zona [g CO2/kWh] = Σ (produzione per tipo × fattore del tipo) / Σ produzione, con la
    produzione per tipo della ENTSO-E (A75, archivio di entsoe.py) e i fattori di emissione diretti di ISPRA
    (fattori_emissione.toml);
  - intensità del CONSUMO della zona [g CO2/kWh]: quella dell'elettricità che si consuma nella zona, tenendo conto degli
    scambi con le altre zone e con l'estero (flussi fisici A11), col metodo del «flow-tracing» a mescolamento
    proporzionale (lo stesso principio della metodologia pubblica di Electricity Maps, codice scritto da EuGEnio):
    in ogni nodo l'energia prodotta e quella entrata si mescolano, e tutto quello che esce (consumo locale ed
    esportazioni) ha la stessa intensità. Per ogni nodo i:
        (P_i + Σ_j f_ji) · c_i  =  P_i · e_i  +  Σ_j f_ji · c_j
    P = produzione, e = intensità della produzione, f_ji = flusso netto da j verso i (≥ 0), c = intensità del consumo.
    Un sistema lineare per ora (una decina di nodi): eliminazione di Gauss.
  - Nodi esteri (Francia, Svizzera, Austria, Slovenia, Grecia, Montenegro, Malta, Corsica): la loro «produzione» è
    quello che mandano in Italia al netto di quello che ricevono (se positivo), con l'intensità media annua del paese
    (fattori_emissione.toml, [esteri]); la Corsica fa da nodo di passaggio tra la Sardegna e il Centro-Nord.
  - Italia: produzione = somma sulle zone; consumo = (emissioni della produzione italiana + emissioni importate −
    emissioni esportate) / (produzione + importazioni − esportazioni).

Intensità «diretta»: solo la combustione, niente ciclo di vita (LCA); rinnovabili, idroelettrico (anche da pompaggio),
geotermico e nucleare a zero (come l'inventario nazionale e ISPRA).

Ore valide: la produzione di una zona vale se nell'ora ci sono tutti i tipi di produzione che la zona ha nel mese; il
consumo vale solo se valgono le produzioni di tutte e sette le zone. Un collegamento senza dati nell'ora conta zero e
l'ora finisce in «ore_flussi_incompleti» (nell'indice e nella nota della pagina).

  fattori(base=None) -> dict                    tabella dei fattori (TOML) con la base scelta (netta o lorda)
  traccia(nodi, produzione, intensita, flussi) -> dict[nodo, g/kWh o None]
  intensita_mese(entsoe, am, t0, ore, F=None) -> dict | None
      {"mese", "inizio", "n", "zone": {ZONA: {"prod": [...], "cons": [...]}, "ITA": {...}},
       "flussi": {collegamento: [MW netti interi o None] × n}}  (None se nell'archivio non c'è niente del mese)

Regole (come per la A75, decisione di Paolo del 20/11/2026): solo elaborazioni mostrate nella pagina, niente download;
archivio solo sul server.
"""
from __future__ import annotations

import datetime as dt
import tomllib
from pathlib import Path

from . import entsoe as E

UTC = dt.timezone.utc
ORA = dt.timedelta(hours=1)
FILE_FATTORI = Path(__file__).with_name("fattori_emissione.toml")
ZONE = list(E.EIC)                      # NORD, CNOR, CSUD, SUD, CALA, SICI, SARD
FONTE = ("Elaborazione EuGEnio su dati ENTSO-E/Terna (produzione per tipo A75 e flussi fisici A11 della ENTSO-E "
         "Transparency Platform, trasmessi da Terna) e fattori di emissione ISPRA (Rapporto 430/2026, CC BY 4.0); estero: "
         "EEA (CC BY 4.0) ed Ember (CC BY 4.0)")


# ----------------------------------------------------------------------------------------------- fattori
def fattori(base: str | None = None, file: Path = FILE_FATTORI) -> dict:
    """Tabella dei fattori: {"base", "letto", "psr": {psrType: voce}, "fonti": {voce: {"nome", "anni": {anno: g/kWh},
    "tabella"}}, "esteri": {nodo: {"nome", "g_kwh", "anno", "fonte", "url"}}}. `base`: "netta" o "lorda" (predefinita
    quella del file)."""
    t = tomllib.loads(Path(file).read_text(encoding="utf-8"))
    base = base or t.get("base", "netta")
    if base not in ("netta", "lorda"):
        raise ValueError(f"base dei fattori sconosciuta: {base!r}")
    fonti = {}
    for k, v in t["fonti"].items():
        anni = {int(a): float(x) for a, x in v[base].items()}
        fonti[k] = {"nome": v["nome"], "anni": anni, "tabella": v.get(f"tabella_{base}", "")}
    psr = dict(t["psr"])
    for p, voce in psr.items():
        if voce not in fonti:
            raise ValueError(f"fattori_emissione.toml: {p} → voce {voce!r} che non c'è in [fonti]")
    esteri = {}
    for k, v in t["esteri"].items():
        if "come" in v:
            continue
        esteri[k] = {"nome": v["nome"], "g_kwh": float(v["g_kwh"]), "anno": int(v["anno"]), "fonte": v["fonte"],
                     "url": v.get("url", "")}
    for k, v in t["esteri"].items():
        if "come" in v:
            esteri[k] = {**esteri[v["come"]], "nome": v["nome"], "come": v["come"]}
    return {"base": base, "letto": t.get("letto", ""), "psr": psr, "fonti": fonti, "esteri": esteri}


def fattore(F: dict, psr: str, anno: int) -> float | None:
    """g CO2/kWh del tipo di produzione A75 nell'anno (anno più vicino della serie); None per i tipi non in tabella
    (per esempio B25, accumuli: non sono produzione)."""
    voce = F["psr"].get(psr)
    if voce is None:
        return None
    anni = F["fonti"][voce]["anni"]
    return anni[min(anni, key=lambda a: (abs(a - anno), -a))]


# ----------------------------------------------------------------------------------------------- flow-tracing
def _risolvi(A: list[list[float]], b: list[float]) -> list[float]:
    """Eliminazione di Gauss con pivot parziale (sistemi piccoli, una decina di incognite)."""
    n = len(b)
    M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(M[r][c]))
        if abs(M[p][c]) < 1e-12:
            raise ZeroDivisionError("sistema singolare")
        M[c], M[p] = M[p], M[c]
        for r in range(c + 1, n):
            k = M[r][c] / M[c][c]
            if k:
                for j in range(c, n + 1):
                    M[r][j] -= k * M[c][j]
    x = [0.0] * n
    for r in range(n - 1, -1, -1):
        x[r] = (M[r][n] - sum(M[r][j] * x[j] for j in range(r + 1, n))) / M[r][r]
    return x


def traccia(nodi: list[str], produzione: dict, intensita: dict, flussi: list[tuple[str, str, float]]) -> dict:
    """Intensità del consumo di ogni nodo (g/kWh) col mescolamento proporzionale. `produzione` e `intensita` per nodo
    (mancanti = 0), `flussi` = [(da, a, MW)] con MW di qualunque segno (negativo = verso contrario; si sommano per
    coppia). Un nodo in cui non entra niente (né produzione né flussi) ha None."""
    ix = {n: i for i, n in enumerate(nodi)}
    netto: dict = {}
    for a, b, v in flussi:
        if v < 0:
            a, b, v = b, a, -v
        if v:
            netto[(a, b)] = netto.get((a, b), 0.0) + v
    n = len(nodi)
    entra = [float(produzione.get(x, 0.0) or 0.0) for x in nodi]
    for (a, b), v in netto.items():
        entra[ix[b]] += v
    A = [[0.0] * n for _ in range(n)]
    rhs = [0.0] * n
    vuoti = set()
    for i, x in enumerate(nodi):
        if entra[i] <= 1e-9:                 # niente entra: c_i non definito, lo si fissa a 0 per risolvere
            A[i][i], rhs[i] = 1.0, 0.0
            vuoti.add(x)
            continue
        A[i][i] = entra[i]
        rhs[i] = float(produzione.get(x, 0.0) or 0.0) * float(intensita.get(x, 0.0) or 0.0)
    for (a, b), v in netto.items():
        if b not in vuoti:
            A[ix[b]][ix[a]] -= v
    c = _risolvi(A, rhs)
    return {x: (None if x in vuoti else c[i]) for i, x in enumerate(nodi)}


# ----------------------------------------------------------------------------------------------- dati orari
def _orarie(righe, t0: dt.datetime, n: int) -> dict:
    """{chiave: [media oraria o None] × n} da righe (istante UTC, chiave, MW); prima si sommano le righe con lo stesso
    istante e la stessa chiave (più serie dello stesso tipo), poi si fa la media dei valori dell'ora."""
    somme: dict = {}
    for t, k, v in righe:
        somme[(t, k)] = somme.get((t, k), 0.0) + v
    acc: dict = {}
    for (t, k), v in somme.items():
        i = int((t - t0) // ORA)
        if 0 <= i < n:
            s = acc.get(k)
            if s is None:
                s = acc[k] = [[0.0, 0] for _ in range(n)]
            s[i][0] += v
            s[i][1] += 1
    return {k: [x / c if c else None for x, c in s] for k, s in acc.items()}


def produzione_zona(entsoe: Path, zona: str, am: str, t0: dt.datetime, n: int, F: dict) -> tuple[list, list] | None:
    """(MW di produzione, g/kWh della produzione) ora per ora di una zona; None per le ore senza tutti i tipi del mese.
    None se nel mese non c'è il file A75 della zona."""
    righe = [(t, p, v) for t, p, v in E.righe_zona(entsoe, zona, am) if p in F["psr"]]
    if not righe:
        return None
    s = _orarie(righe, t0, n)
    P, e = [None] * n, [None] * n
    for i in range(n):
        if any(s[p][i] is None for p in s):
            continue
        anno = (t0 + i * ORA).year
        tot = sum(max(0.0, s[p][i]) for p in s)
        P[i] = tot
        if tot > 0:
            e[i] = sum(max(0.0, s[p][i]) * fattore(F, p, anno) for p in s) / tot
    return P, e


def intensita_mese(entsoe: Path, am: str, t0: dt.datetime, ore: int, F: dict | None = None) -> dict | None:
    """Intensità oraria della produzione e del consumo di zone e Italia e flussi netti per collegamento in un mese
    (`t0` = mezzanotte italiana del primo del mese in UTC, `ore` = ore del mese). None se nell'archivio ENTSO-E non c'è
    né produzione né flussi del mese."""
    F = F or fattori()
    entsoe = Path(entsoe)
    prod = {z: produzione_zona(entsoe, z, am, t0, ore, F) for z in ZONE}
    prod = {z: v for z, v in prod.items() if v is not None}
    flussi = {}
    for cid in E.COLLEGAMENTI:
        righe = E.flussi_collegamento(entsoe, cid, am)
        if righe:
            flussi[cid] = _orarie([(t, "f", v) for t, v in righe], t0, ore)["f"]
    if not prod and not flussi:
        return None
    esteri = sorted({x for da, a, _ in E.COLLEGAMENTI.values() for x in (da, a) if x not in ZONE})
    nodi = ZONE + esteri
    out = {z: {"prod": [None] * ore, "cons": [None] * ore} for z in ZONE + ["ITA"]}
    incompleti = 0
    for i in range(ore):
        for z, (P, e) in prod.items():
            out[z]["prod"][i] = e[i]
        if any(z not in prod or prod[z][0][i] is None for z in ZONE):
            continue                         # consumo solo con la produzione di tutte le zone
        P = {z: prod[z][0][i] for z in ZONE}
        e = {z: prod[z][1][i] or 0.0 for z in ZONE}
        archi, manca = [], False
        for cid, (da, a, _) in E.COLLEGAMENTI.items():
            v = flussi.get(cid, [None] * ore)[i]
            if v is None:
                manca = True
                continue
            archi.append((da, a, v))
        incompleti += manca
        # nodi esteri: produzione = esportazione netta verso l'Italia (se positiva), con l'intensità del paese
        bil = {x: 0.0 for x in esteri}
        for da, a, v in archi:
            if da in bil:
                bil[da] += v
            if a in bil:
                bil[a] -= v
        for x in esteri:
            P[x] = max(0.0, bil[x])
            e[x] = F["esteri"][x]["g_kwh"]
        c = traccia(nodi, P, e, archi)
        for z in ZONE:
            out[z]["cons"][i] = c[z]
        # Italia: produzione e consumo
        ptot = sum(P[z] for z in ZONE)
        out["ITA"]["prod"][i] = sum(P[z] * e[z] for z in ZONE) / ptot if ptot > 0 else None
        emi, ene = sum(P[z] * e[z] for z in ZONE), ptot
        for da, a, v in archi:
            if v < 0:
                da, a, v = a, da, -v
            if da not in ZONE and a in ZONE:          # importazione
                emi += v * (c[da] if c[da] is not None else e[da]); ene += v
            elif da in ZONE and a not in ZONE:        # esportazione
                emi -= v * (c[da] or 0.0); ene -= v
        out["ITA"]["cons"][i] = emi / ene if ene > 0 else None
    # mese in corso: si taglia dopo l'ultima ora con un valore
    pieni = [i for i in range(ore) if any(v[k][i] is not None for v in out.values() for k in v)
             or any(s[i] is not None for s in flussi.values())]
    n = pieni[-1] + 1 if pieni else 0
    if not n:
        return None
    out = {z: {k: s[:n] for k, s in v.items()} for z, v in out.items()}
    flussi = {cid: s[:n] for cid, s in flussi.items()}
    intero = lambda s: [None if v is None else int(round(v)) for v in s]       # noqa: E731
    return {"mese": am, "inizio": t0.strftime("%Y-%m-%dT%H:%M:%SZ"), "n": n,
            "zone": {z: {k: intero(s) for k, s in v.items()} for z, v in out.items()},
            "flussi": {cid: intero(s) for cid, s in flussi.items()},
            "ore_flussi_incompleti": incompleti}


def indice(F: dict | None = None) -> dict:
    """Parte dell'indice della pagina: fonte, fattori usati (per la nota), paesi esteri, collegamenti e nodi."""
    F = F or fattori()
    usati = sorted(set(F["psr"].values()), key=list(F["fonti"]).index)
    return {
        "fonte": FONTE,
        "base": F["base"],
        "fattori": [{"id": k, "nome": F["fonti"][k]["nome"], "tabella": F["fonti"][k]["tabella"],
                     "g_kwh": F["fonti"][k]["anni"][max(F["fonti"][k]["anni"])],
                     "anno": max(F["fonti"][k]["anni"])} for k in usati],
        "esteri": [{"id": k, **v} for k, v in F["esteri"].items()],
        "collegamenti": [{"id": cid, "da": da, "a": a} for cid, (da, a, _) in E.COLLEGAMENTI.items()],
        "fonte_flussi": E.FONTE_FLUSSI,
    }
