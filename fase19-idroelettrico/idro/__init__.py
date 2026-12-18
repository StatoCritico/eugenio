"""Fase 19 – Opportunità idroelettriche (contratto: `fase19-idroelettrico/CONTRATTO.md`).

Pacchetto comune agli agenti della fase: ognuno aggiunge i suoi moduli e la sua sezione di `regole.toml`.
Riga di comando: `python -m idro …` (vedi `__main__.py`).
"""
from __future__ import annotations

import os
import tomllib
from pathlib import Path

CARTELLA = Path(__file__).resolve().parent
REGOLE = CARTELLA / "regole.toml"
FONTI = CARTELLA / "fonti.toml"
# archivi sul server (§ 1 del contratto); sull'host si può cambiare con IDRO_DATI
DATI = Path(os.environ.get("IDRO_DATI") or "/srv/energia/dati/idro")
LAVORO = Path(os.environ.get("IDRO_LAVORO") or "/srv/lavoro/idro_tmp")


def regole(file: Path | None = None) -> dict:
    """Contenuto di regole.toml ({} se manca)."""
    f = Path(file or REGOLE)
    if not f.exists():
        return {}
    return tomllib.loads(f.read_text(encoding="utf-8"))


def sezione(nome: str, file: Path | None = None) -> dict:
    """Una sezione di regole.toml (es. «rete», «salti»)."""
    return dict(regole(file).get(nome, {}))
