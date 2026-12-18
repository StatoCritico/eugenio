"""Portate EFAS v5 historical → `portate_efas.sqlite` (§ 2.2 del contratto, agente C, 18/12/2026).

Fonte: «River discharge and related historical data from the European Flood Awareness System» (dataset
`efas-historical` del Copernicus CEMS Early Warning Data Store, EWDS, https://ewds.climate.copernicus.eu), versione 5.0:
rianalisi idrologica LISFLOOD dal 1/1/1992, griglia regolare di 1 minuto d'arco (~1,4 km), passo di 6 ore, licenza
«CEMS-FLOODS datasets licence» (uso, ridistribuzione e prodotti derivati ammessi con l'attribuzione
«Contains modified Copernicus Emergency Management Service information [anno]»).

Come lavora (sull'host, nel venv della fase 19, in tmux):

1. scarica il dato statico dell'area a monte (m²) per il riquadro dell'Italia e sceglie le **celle di fiume**
   (area a monte ≥ `soglia_area_efas_km2`);
2. **un anno alla volta** scarica la portata a 6 ore (NetCDF), ne fa le medie giornaliere nelle sole celle di fiume e
   salva un riassunto dell'anno (`anno_AAAA.npz`: portate superate per 10…365 giorni, somme mensili, somma annua);
   subito dopo **cancella il NetCDF** dell'anno. Se si ferma, ripartendo salta gli anni già riassunti (ripresa);
3. alla fine unisce gli anni: portata media, 12 medie mensili, **curva di durata media annua** (per ogni durata la media
   sugli anni della portata superata in quell'anno) e scrive l'archivio; poi cancella i riassunti (sul server restano
   solo i percentili).

La chiave EWDS si legge dalla variabile d'ambiente `EWDS_KEY` (nel `.env` dell'host) o da `~/.cdsapirc`: **mai** nel
codice, nei test o nei documenti.

    python -m idro.efas costruisci [--anni 1992-2025] [--tmp /srv/lavoro/idro_tmp/efas] [--dati /srv/energia/dati/idro]
    python -m idro.efas stato      [--tmp …]
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import logging
import os
import shutil
import sys
import time
from pathlib import Path

import numpy as np

from .portate import DATI, GIORNI_DURATA, TEMPORANEI, regole, scrivi_celle

log = logging.getLogger("idro.efas")

FONTE = {"id": "efas", "nome": "EFAS v5.0 historical (Copernicus CEMS, EWDS)",
         "fonte": "Copernicus Emergency Management Service – European Flood Awareness System (JRC/ECMWF)",
         "url": "https://ewds.climate.copernicus.eu/datasets/efas-historical",
         "doi": "10.24381/cds.e3458969",
         "licenza": "CEMS-FLOODS datasets licence (https://ewds.climate.copernicus.eu/licences/cems-floods)",
         "mostrabile": "true"}


def attribuzione(anno: int | None = None) -> str:
    return f"Contains modified Copernicus Emergency Management Service information {anno or dt.date.today().year}"


# ------------------------------------------------------------------------------------------------------ richieste

def _base(p: dict) -> dict:
    return {"system_version": [p["system_version"]], "model_levels": p["model_levels"],
            "data_format": p["data_format"], "download_format": p["download_format"], "area": list(p["area"])}


def richiesta_statica(p: dict) -> dict:
    """Richiesta del dato statico dell'area a monte. Nei vincoli del modulo EWDS (constraints.json, verificato il
    18/12/2026) i dati ausiliari `upstream_area` ed `elevation` non hanno anno, mese, giorno né ora: se si mandano
    la richiesta non corrisponde a nessuna combinazione ammessa."""
    return {**_base(p), "variable": [p["variabile_area_monte"]]}


def richieste_anno(p: dict, anno: int) -> list[tuple[str, dict]]:
    """[(nome_file, richiesta)] di un anno: una sola richiesta, o dodici se `richiesta_per_mese`."""
    giorni = [f"{g:02d}" for g in range(1, 32)]
    mesi = [[f"{m:02d}"] for m in range(1, 13)] if p.get("richiesta_per_mese") else [[f"{m:02d}" for m in range(1, 13)]]
    out = []
    for mm in mesi:
        nome = f"efas_{anno}.nc" if len(mm) == 12 else f"efas_{anno}_{mm[0]}.nc"
        out.append((nome, {**_base(p), "variable": [p["variabile"]], "hyear": [str(anno)], "hmonth": mm,
                           "hday": giorni, "time": list(p["ore"])}))
    return out


def client_ewds(p: dict):
    """Client cdsapi puntato a EWDS. Chiave da EWDS_KEY o, se manca, da ~/.cdsapirc (che deve puntare a EWDS)."""
    import cdsapi
    chiave = os.environ.get("EWDS_KEY", "").strip()
    if chiave:
        return cdsapi.Client(url=p["ewds_url"], key=chiave, quiet=True)
    rc = Path(os.environ.get("CDSAPI_RC", Path.home() / ".cdsapirc"))
    if not rc.exists():
        raise SystemExit("manca la chiave EWDS: mettere EWDS_KEY nel .env dell'host o creare ~/.cdsapirc (README)")
    if "ewds.climate.copernicus.eu" not in rc.read_text(encoding="utf-8"):
        raise SystemExit(f"{rc} non punta a EWDS: la riga url deve essere {p['ewds_url']}")
    return cdsapi.Client(quiet=True)


def _estrai_zip(dest: Path) -> list[Path]:
    """Se `dest` è uno zip (EWDS consegna in zip quando la richiesta produce più file, o con download_format «zip»)
    ne estrae i NetCDF accanto, come `<nome>_z00.nc`, `<nome>_z01.nc`…, e cancella lo zip. Altrimenti [dest]."""
    import zipfile
    if not zipfile.is_zipfile(dest):
        return [dest]
    out = []
    with zipfile.ZipFile(dest) as z:
        nomi = sorted(n for n in z.namelist() if n.lower().endswith((".nc", ".nc4", ".netcdf")))
        if not nomi:
            raise ValueError(f"{dest.name}: zip senza NetCDF ({z.namelist()[:5]})")
        for i, n in enumerate(nomi):
            f = dest.with_name(f"{dest.stem}_z{i:02d}.nc")
            tmp = f.with_suffix(".nc.part")
            with z.open(n) as sorgente, open(tmp, "wb") as uscita:
                while blocco := sorgente.read(1 << 20):
                    uscita.write(blocco)
            os.replace(tmp, f)
            out.append(f)
    dest.unlink()
    return out


def _scarica_nc(client, p: dict, richiesta: dict, dest: Path) -> list[Path]:
    """Scarica e restituisce i NetCDF (uno, o quelli dello zip). Ripresa: file già estratti o già scaricati."""
    estratti = sorted(dest.parent.glob(f"{dest.stem}_z[0-9][0-9].nc"))
    if estratti and not dest.exists():
        return estratti
    return _estrai_zip(_scarica(client, p, richiesta, dest))


def _scarica(client, p: dict, richiesta: dict, dest: Path, tentativi: int = 3) -> Path:
    """Scarica in `dest` (prima in .part, poi rinomina: un file intero o niente)."""
    if dest.exists():
        return dest
    part = dest.with_suffix(dest.suffix + ".part")
    for i in range(1, tentativi + 1):
        try:
            part.unlink(missing_ok=True)
            client.retrieve(p["dataset"], richiesta, str(part))
            os.replace(part, dest)
            return dest
        except Exception as e:   # noqa: BLE001 – rete, coda EWDS: si riprova
            log.warning("scarico di %s fallito (tentativo %d/%d): %s", dest.name, i, tentativi, e)
            if i == tentativi:
                raise
            time.sleep(60 * i)
    return dest


# ------------------------------------------------------------------------------------------------- lettura NetCDF

_NOMI_LAT = ("latitude", "lat", "y")
_NOMI_LON = ("longitude", "lon", "x")
_NOMI_TEMPO = ("valid_time", "time")


def _apri(percorso: Path):
    import netCDF4
    ds = netCDF4.Dataset(percorso)
    ds.set_auto_mask(True)
    return ds


def _coord(ds, nomi) -> str:
    for n in nomi:
        if n in ds.variables:
            return n
    raise ValueError(f"coordinata {nomi} non trovata in {list(ds.variables)}")


def _variabile_dati(ds, escludi: set[str]) -> str:
    """Prima variabile con le dimensioni di latitudine e longitudine che non sia una coordinata."""
    lat, lon = _coord(ds, _NOMI_LAT), _coord(ds, _NOMI_LON)
    dlat, dlon = ds.variables[lat].dimensions[-1], ds.variables[lon].dimensions[-1]
    for n, v in ds.variables.items():
        if n in escludi or n in (lat, lon) or n in _NOMI_TEMPO:
            continue
        if dlat in v.dimensions and dlon in v.dimensions:
            return n
    raise ValueError(f"nessuna variabile su griglia in {list(ds.variables)}")


def leggi_area_monte(percorso: Path) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(lat 1D, lon 1D, area a monte 2D in km²) dal NetCDF statico (in m² secondo la documentazione EFAS)."""
    ds = _apri(percorso)
    try:
        lat = np.asarray(ds.variables[_coord(ds, _NOMI_LAT)][:], dtype="f8")
        lon = np.asarray(ds.variables[_coord(ds, _NOMI_LON)][:], dtype="f8")
        v = ds.variables[_variabile_dati(ds, set())]
        a = np.ma.filled(np.ma.asarray(v[:]).astype("f8"), np.nan)
        a = a.reshape(a.shape[-2:]) if a.ndim > 2 else a
        unita = str(getattr(v, "units", "")).replace(" ", "").lower()
    finally:
        ds.close()
    if "km" in unita:
        return lat, lon, a
    if unita in ("m2", "m**2", "m^2", "metres**2", "meters**2") or np.nanmax(a) > 1e7:
        return lat, lon, a / 1e6
    return lat, lon, a


def celle_fiume(lat: np.ndarray, lon: np.ndarray, area: np.ndarray, soglia_km2: float) -> dict:
    """Celle con area a monte ≥ soglia: indici di riga e colonna, coordinate e area (km²)."""
    iy, ix = np.nonzero(np.nan_to_num(area, nan=0.0) >= soglia_km2)
    return {"lat": lat[iy], "lon": lon[ix], "area": area[iy, ix]}


def _indici(asse: np.ndarray, valori: np.ndarray) -> np.ndarray:
    """Indice sull'asse regolare `asse` del valore più vicino; errore se è oltre mezza cella (griglie diverse)."""
    passo = float(asse[1] - asse[0]) if len(asse) > 1 else 1.0
    i = np.rint((valori - asse[0]) / passo).astype(int)
    if (i < 0).any() or (i >= len(asse)).any() or (np.abs(asse[np.clip(i, 0, len(asse) - 1)] - valori) > abs(passo) / 2 + 1e-9).any():
        raise ValueError("le celle di fiume non cadono sulla griglia delle portate (riquadro o griglia cambiati?)")
    return i


def _tempi(ds, var) -> np.ndarray:
    """Date (datetime64[D]) di ciascun campo della variabile, appiattite come i suoi primi indici."""
    import netCDF4
    n_campi = int(np.prod(var.shape[:-2]))
    for nome in _NOMI_TEMPO:
        if nome in ds.variables:
            t = ds.variables[nome]
            vals = np.asarray(t[:]).reshape(-1)
            if vals.size != n_campi:
                continue
            date = netCDF4.num2date(vals, t.units, getattr(t, "calendar", "standard"),
                                    only_use_cftime_datetimes=False, only_use_python_datetimes=True)
            return np.array([np.datetime64(d.replace(tzinfo=None), "D") for d in date])
    raise ValueError("tempo dei campi non trovato nel NetCDF")


def medie_giornaliere(percorsi: list[Path], celle: dict, blocco: int = 124) -> tuple[np.ndarray, np.ndarray]:
    """(date uniche, matrice giorni × celle delle portate medie giornaliere) dai NetCDF a 6 ore di un anno."""
    somme: dict = {}
    conti: dict = {}
    for percorso in percorsi:
        ds = _apri(percorso)
        try:
            lat = np.asarray(ds.variables[_coord(ds, _NOMI_LAT)][:], dtype="f8")
            lon = np.asarray(ds.variables[_coord(ds, _NOMI_LON)][:], dtype="f8")
            iy, ix = _indici(lat, celle["lat"]), _indici(lon, celle["lon"])
            var = ds.variables[_variabile_dati(ds, set())]
            date = _tempi(ds, var)
            forma = var.shape
            piatta = int(np.prod(forma[:-2]))
            for a in range(0, piatta, blocco):
                b = min(piatta, a + blocco)
                idx = np.unravel_index(np.arange(a, b), forma[:-2]) if len(forma) > 3 else (slice(a, b),)
                if len(forma) > 3:
                    pezzo = np.stack([np.ma.filled(var[tuple(int(j[k]) for j in idx)], np.nan) for k in range(b - a)])
                else:
                    pezzo = np.ma.filled(np.ma.asarray(var[a:b]).astype("f4"), np.nan)
                vals = pezzo[:, iy, ix].astype("f8")
                for k, giorno in enumerate(date[a:b]):
                    r = vals[k]
                    ok = ~np.isnan(r)
                    if giorno not in somme:
                        somme[giorno] = np.zeros(len(iy))
                        conti[giorno] = np.zeros(len(iy), dtype="i4")
                    somme[giorno][ok] += r[ok]
                    conti[giorno][ok] += 1
        finally:
            ds.close()
    giorni = np.array(sorted(somme))
    with np.errstate(invalid="ignore", divide="ignore"):
        q = np.stack([np.where(conti[g] > 0, somme[g] / np.maximum(conti[g], 1), np.nan) for g in giorni])
    return giorni, q.astype("f4")


def riassunto_anno(giorni: np.ndarray, q: np.ndarray) -> dict:
    """Riassunto di un anno di portate giornaliere (giorni × celle): portate superate per 10…365 giorni
    (rango ⌈d·n/365⌉ nella serie ordinata in modo decrescente, n = giorni dell'anno con dato), somme e conti mensili,
    somma e conto annui."""
    n_celle = q.shape[1]
    mesi = (giorni.astype("datetime64[M]").astype(int) % 12)
    somme_m = np.zeros((12, n_celle))
    conti_m = np.zeros((12, n_celle), dtype="i4")
    for m in range(12):
        sel = q[mesi == m].astype("f8")
        somme_m[m] = np.nansum(sel, axis=0)
        conti_m[m] = np.sum(~np.isnan(sel), axis=0)
    n = np.sum(~np.isnan(q), axis=0)
    ordinata = -np.sort(-np.nan_to_num(q, nan=-np.inf), axis=0)   # decrescente, i NaN in fondo
    durata = np.full((len(GIORNI_DURATA), n_celle), np.nan, dtype="f8")
    for j, d in enumerate(GIORNI_DURATA):
        rango = np.clip(np.ceil(d * n / 365.0).astype(int) - 1, 0, None)
        ok = n > 0
        durata[j, ok] = ordinata[rango[ok], np.nonzero(ok)[0]]
    return {"durata": durata, "somme_m": somme_m, "conti_m": conti_m, "somma": somme_m.sum(axis=0),
            "conto": conti_m.sum(axis=0), "giorni_con_dato": n}


def unisci_anni(riassunti: list[dict], min_giorni: int = 300) -> dict:
    """Unisce i riassunti annuali: q_media, mensili (12 × celle), durata media annua (37 × celle).
    Un anno entra nella curva di durata di una cella solo se ha almeno `min_giorni` giorni con dato."""
    somma = sum(r["somma"] for r in riassunti)
    conto = sum(r["conto"] for r in riassunti)
    somme_m = sum(r["somme_m"] for r in riassunti)
    conti_m = sum(r["conti_m"] for r in riassunti)
    dur = np.stack([np.where(r["giorni_con_dato"] >= min_giorni, r["durata"], np.nan) for r in riassunti])
    with np.errstate(invalid="ignore", divide="ignore"):
        q_media = np.where(conto > 0, somma / np.maximum(conto, 1), np.nan)
        mensili = np.where(conti_m > 0, somme_m / np.maximum(conti_m, 1), np.nan)
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            durata = np.nanmean(dur, axis=0)
    return {"q_media": q_media, "mensili": mensili, "durata": durata,
            "anni_validi": np.sum(~np.isnan(dur[:, 0, :]), axis=0)}


# ------------------------------------------------------------------------------------------------- costruzione

def _salva_npz(percorso: Path, **dati) -> None:
    tmp = percorso.with_name(percorso.stem + ".tmp.npz")
    np.savez_compressed(tmp, **dati)
    os.replace(tmp, percorso)


def prepara_celle(client, p: dict, tmp: Path) -> dict:
    """Celle di fiume (riprende `celle.npz` se c'è già)."""
    f = tmp / "celle.npz"
    if f.exists():
        z = np.load(f)
        return {k: z[k] for k in ("lat", "lon", "area")}
    statico = _scarica_nc(client, p, richiesta_statica(p), tmp / "efas_area_monte.nc")[0]
    lat, lon, area = leggi_area_monte(statico)
    celle = celle_fiume(lat, lon, area, float(p["soglia_area_efas_km2"]))
    if len(celle["area"]) == 0:
        raise SystemExit("nessuna cella di fiume nel riquadro: controllare la variabile dell'area a monte")
    _salva_npz(f, **celle)
    log.info("celle di fiume (area a monte ≥ %g km²): %d", p["soglia_area_efas_km2"], len(celle["area"]))
    return celle


def elabora_anno(client, p: dict, tmp: Path, anno: int, celle: dict, conserva: bool = False) -> Path:
    """Scarica (se serve) e riassume un anno; cancella il NetCDF appena salvato il riassunto. Ripresa: se
    `anno_AAAA.npz` c'è già non fa niente."""
    f = tmp / f"anno_{anno}.npz"
    if f.exists():
        log.info("%d già fatto", anno)
        return f
    t0 = time.time()
    nc = [f for nome, ric in richieste_anno(p, anno) for f in _scarica_nc(client, p, ric, tmp / nome)]
    giorni, q = medie_giornaliere(nc, celle)
    r = riassunto_anno(giorni, q)
    _salva_npz(f, **r)
    if not conserva:
        for x in nc:
            x.unlink(missing_ok=True)
    log.info("%d: %d giorni, %.0f s", anno, len(giorni), time.time() - t0)
    return f


def anni_fatti(tmp: Path) -> list[int]:
    return sorted(int(x.stem.split("_")[1]) for x in Path(tmp).glob("anno_*.npz") if not x.stem.endswith(".tmp"))


def scrivi_archivio(tmp: Path, anni: list[int], dest: Path, p: dict) -> int:
    z = np.load(tmp / "celle.npz")
    celle = {k: z[k] for k in ("lat", "lon", "area")}
    riassunti = []
    for a in anni:
        with np.load(tmp / f"anno_{a}.npz") as y:
            riassunti.append({k: y[k] for k in y.files})
    u = unisci_anni(riassunti)
    etichetta = f"{min(anni)}-{max(anni)}"

    def righe():
        for i in range(len(celle["area"])):
            if np.isnan(u["q_media"][i]):
                continue
            dur = u["durata"][:, i]
            men = u["mensili"][:, i]
            yield {"lon": float(celle["lon"][i]), "lat": float(celle["lat"][i]),
                   "area_ups_km2": float(celle["area"][i]), "q_media": float(u["q_media"][i]),
                   "durata": None if np.isnan(dur).all() else dur.tolist(),
                   "mensili": None if np.isnan(men).all() else men.tolist(), "anni": etichetta}

    info = {**FONTE, "attribuzione": attribuzione(), "edizione": f"EFAS {p['system_version']}",
            "anni": etichetta, "n_anni": len(anni), "soglia_area_km2": p["soglia_area_efas_km2"],
            "curva": p.get("curva", "media_annua"), "giorni_durata": json.dumps(list(GIORNI_DURATA)),
            "riquadro": json.dumps(p["area"])}
    return scrivi_celle(dest, info, righe())


def costruisci(anni: list[int], tmp: Path, dati: Path, client=None, r: dict | None = None,
               conserva: bool = False) -> Path:
    """Tutto il percorso, con ripresa. `client`: un oggetto con `retrieve(dataset, richiesta, destinazione)`
    (predefinito il client cdsapi verso EWDS; nelle prove un finto client che scrive NetCDF sintetici)."""
    p = (r or regole())["portate"]
    tmp = Path(tmp)
    tmp.mkdir(parents=True, exist_ok=True)
    client = client or client_ewds(p)
    celle = prepara_celle(client, p, tmp)
    for a in anni:
        elabora_anno(client, p, tmp, a, celle, conserva)
    fatti = [a for a in anni if a in anni_fatti(tmp)]
    if not fatti:
        raise SystemExit("nessun anno riassunto: niente da scrivere")
    dest = Path(dati) / "portate_efas.sqlite"
    n = scrivi_archivio(tmp, fatti, dest, p)
    log.info("scritto %s: %d celle, anni %d-%d", dest, n, min(fatti), max(fatti))
    if not conserva:
        shutil.rmtree(tmp, ignore_errors=True)
    return dest


def _anni(testo: str | None, p: dict) -> list[int]:
    if not testo:
        return list(range(int(p["anno_inizio"]), int(p["anno_fine"]) + 1))
    a, _, b = testo.partition("-")
    return list(range(int(a), int(b or a) + 1))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m idro.efas", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("costruisci", help="scarica un anno alla volta (con ripresa) e scrive portate_efas.sqlite")
    c.add_argument("--anni", help="es. 1992-2025 (predefiniti in regole.toml, sezione [portate])")
    c.add_argument("--tmp", type=Path, default=TEMPORANEI / "efas")
    c.add_argument("--dati", type=Path, default=DATI)
    c.add_argument("--conserva", action="store_true", help="non cancellare NetCDF e riassunti (solo per controlli)")
    s = sub.add_parser("stato", help="anni già riassunti nella cartella temporanea")
    s.add_argument("--tmp", type=Path, default=TEMPORANEI / "efas")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", stream=sys.stdout)
    p = regole()["portate"]
    if a.cmd == "stato":
        fatti = anni_fatti(a.tmp)
        tutti = _anni(None, p)
        print(f"anni fatti: {len(fatti)} di {len(tutti)}; mancano: {[x for x in tutti if x not in fatti]}")
        return 0
    costruisci(_anni(a.anni, p), a.tmp, a.dati, conserva=a.conserva)
    return 0


def aggiungi_comandi(sub) -> None:
    """`python -m idro efas costruisci [--anni 1992-2025] [--tmp …] [--dati …] | efas stato [--tmp …]`: stessi argomenti di `python -m idro.efas`."""
    import argparse
    p = sub.add_parser("efas", help="portate EFAS v5 (scarico con ripresa, curve di durata)",
                       add_help=False)
    p.add_argument("argomenti", nargs=argparse.REMAINDER)
    p.set_defaults(funzione=lambda a: (main(a.argomenti), None)[1])


if __name__ == "__main__":
    raise SystemExit(main())
