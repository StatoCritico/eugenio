"""Direzioni di flusso D8, riempimento delle depressioni e accumulo (fase 19, agente B).

I cicli caldi stanno in `_d8.c`, compilato da solo al primo uso con gcc in una cartella di copia
(`IDRO_CACHE`, predefinita `~/.cache/eugenio_idro`) e chiamato con ctypes. Senza gcc resta la versione in Python puro
(uguale nei risultati, adatta solo a griglie piccole: le prove la confrontano con quella in C).

Codici delle direzioni: -1 senza dato, 0 uscita, 1 E, 2 SE, 3 S, 4 SO, 5 O, 6 NO, 7 N, 8 NE.
"""
from __future__ import annotations

import ctypes
import hashlib
import heapq
import logging
import math
import os
import shutil
import subprocess
from pathlib import Path

import numpy as np

log = logging.getLogger(__name__)

SORGENTE = Path(__file__).with_name("_d8.c")
DR = np.array([0, 0, 1, 1, 1, 0, -1, -1, -1], dtype=np.int64)
DC = np.array([0, 1, 1, 0, -1, -1, -1, 0, 1], dtype=np.int64)
_lib = None
_provata = False


def _cartella_copia() -> Path:
    return Path(os.environ.get("IDRO_CACHE") or Path.home() / ".cache" / "eugenio_idro")


def libreria():
    """Libreria C compilata (None se gcc manca o la compilazione non riesce: si usa Python)."""
    global _lib, _provata
    if _provata:
        return _lib
    _provata = True
    if os.environ.get("IDRO_SENZA_C"):
        return None
    try:
        codice = SORGENTE.read_bytes()
        firma = hashlib.sha256(codice).hexdigest()[:12]
        so = _cartella_copia() / f"_d8_{firma}.so"
        if not so.exists():
            gcc = shutil.which("gcc") or shutil.which("cc")
            if not gcc:
                log.warning("gcc non trovato: direzioni e accumulo in Python (lento)")
                return None
            so.parent.mkdir(parents=True, exist_ok=True)
            tmp = so.with_name(f".{so.name}.{os.getpid()}")
            subprocess.run([gcc, "-O2", "-shared", "-fPIC", "-o", str(tmp), str(SORGENTE), "-lm"], check=True,
                           capture_output=True)
            os.replace(tmp, so)
        lib = ctypes.CDLL(str(so))
        fp = np.ctypeslib.ndpointer
        lib.riempi_direzioni.argtypes = [ctypes.c_int, ctypes.c_int, fp(np.float32, flags="C"), fp(np.float32, flags="C"),
                                         fp(np.int8, flags="C")]
        lib.riempi_direzioni.restype = ctypes.c_int
        lib.accumula.argtypes = [ctypes.c_int, ctypes.c_int, fp(np.int8, flags="C"), fp(np.float64, flags="C"),
                                 fp(np.float64, flags="C")]
        lib.accumula.restype = ctypes.c_int
        _lib = lib
    except (OSError, subprocess.CalledProcessError) as e:
        log.warning("libreria C non compilata (%s): direzioni e accumulo in Python", e)
        _lib = None
    return _lib


# --------------------------------------------------------------------------------------------- versione in Python
def _riempi_py(z: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    nr, nc = z.shape
    vuoto = np.isnan(z)
    riempito = z.copy()
    d = np.where(vuoto, -1, 0).astype(np.int8)
    padre = np.zeros(z.shape, dtype=np.int8)
    visto = np.zeros(z.shape, dtype=bool)
    h: list = []
    seq = 0
    for r in range(nr):
        for c in range(nc):
            if vuoto[r, c]:
                continue
            seme = r in (0, nr - 1) or c in (0, nc - 1)
            if not seme:
                seme = any(vuoto[r + DR[k], c + DC[k]] for k in range(1, 9))
            if seme:
                visto[r, c] = True
                heapq.heappush(h, (float(z[r, c]), float(z[r, c]), seq, r, c))
                seq += 1
    while h:
        v, _zo, _, r, c = heapq.heappop(h)
        for k in range(1, 9):
            rr, cc = r + DR[k], c + DC[k]
            if rr < 0 or cc < 0 or rr >= nr or cc >= nc or visto[rr, cc] or vuoto[rr, cc]:
                continue
            visto[rr, cc] = True
            w = np.float32(max(float(z[rr, cc]), v))
            riempito[rr, cc] = w
            padre[rr, cc] = ((k + 3) % 8) + 1
            heapq.heappush(h, (float(w), float(z[rr, cc]), seq, rr, cc))
            seq += 1
    for r in range(nr):
        for c in range(nc):
            if d[r, c] < 0:
                continue
            zi = riempito[r, c]
            meglio, km = 0.0, 0
            for k in range(1, 9):
                rr, cc = r + DR[k], c + DC[k]
                if rr < 0 or cc < 0 or rr >= nr or cc >= nc or d[rr, cc] < 0:
                    continue
                zj = riempito[rr, cc]
                if not zj < zi:
                    continue
                p = float(zi - zj) / (1.0 if k % 2 else math.sqrt(2.0))
                if p > meglio:
                    meglio, km = p, k
            d[r, c] = km if km else padre[r, c]
    return riempito, d


def _accumula_py(d: np.ndarray, peso: np.ndarray) -> np.ndarray:
    nr, nc = d.shape
    acc = np.where(d < 0, 0.0, peso).astype(np.float64).ravel()
    df = d.ravel()
    entra = np.zeros(nr * nc, dtype=np.int64)
    valle = valle_indici(d).ravel()
    ok = valle >= 0
    np.add.at(entra, valle[ok], 1)
    pila = [i for i in range(nr * nc) if df[i] >= 0 and entra[i] == 0]
    while pila:
        i = pila.pop()
        j = valle[i]
        if j < 0:
            continue
        acc[j] += acc[i]
        entra[j] -= 1
        if entra[j] == 0:
            pila.append(j)
    return acc.reshape(d.shape)


# ------------------------------------------------------------------------------------------------------ interfaccia
def riempi_e_direzioni(z: np.ndarray, usa_c: bool | None = None) -> tuple[np.ndarray, np.ndarray]:
    """(quota riempita float32, direzioni int8) da una griglia di quote float32 con NaN dove manca il dato."""
    z = np.ascontiguousarray(z, dtype=np.float32)
    lib = libreria() if usa_c is not False else None
    if lib is None:
        return _riempi_py(z)
    riempito = np.empty_like(z)
    d = np.empty(z.shape, dtype=np.int8)
    if lib.riempi_direzioni(z.shape[0], z.shape[1], z, riempito, d) != 0:
        raise MemoryError("riempi_direzioni: memoria insufficiente")
    return riempito, d


def accumula(d: np.ndarray, peso: np.ndarray, usa_c: bool | None = None) -> np.ndarray:
    """Somma dei pesi di tutte le celle a monte (cella compresa)."""
    d = np.ascontiguousarray(d, dtype=np.int8)
    peso = np.ascontiguousarray(peso, dtype=np.float64)
    lib = libreria() if usa_c is not False else None
    if lib is None:
        return _accumula_py(d, peso)
    acc = np.empty(d.shape, dtype=np.float64)
    if lib.accumula(d.shape[0], d.shape[1], d, peso, acc) != 0:
        raise MemoryError("accumula: memoria insufficiente")
    return acc


def valle_indici(d: np.ndarray) -> np.ndarray:
    """Indice piatto della cella a valle (-1 se uscita, senza dato o fuori dalla griglia)."""
    nr, nc = d.shape
    r, c = np.indices(d.shape)
    k = np.clip(d.astype(np.int64), 0, 8)
    rr, cc = r + DR[k], c + DC[k]
    ok = (d > 0) & (rr >= 0) & (cc >= 0) & (rr < nr) & (cc < nc)
    out = np.where(ok, rr * nc + cc, -1)
    return out.astype(np.int64)
