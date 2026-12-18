"""Le cartelle copiate dai Dockerfile sono tutte copiate sul server da aggiorna_da_github.sh."""
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "aggiorna_da_github.sh"
def test_cartelle_del_dockerfile_copiate_dallo_script():
    """Ogni cartella di fase che un Dockerfile copia deve essere tra le CARTELLE dello script (18/12: la v2026.12.18
    si è fermata perché fase19-idroelettrico non veniva copiata sul server)."""
    import re
    radice = SCRIPT.parents[1]
    testo = SCRIPT.read_text(encoding="utf-8")
    elenco = re.search(r"^CARTELLE=\((.*?)\)", testo, re.S | re.M).group(1).split()
    usate = set()
    for dockerfile in radice.glob("fase*/**/Dockerfile"):
        for riga in dockerfile.read_text(encoding="utf-8").splitlines():
            if riga.strip().startswith("COPY"):
                usate.update(re.findall(r"\b(fase\d+-[\w-]+)/", riga))
    usate.discard("fase5-sito")              # lo script copia a parte fase5-sito/novita.toml
    mancanti = sorted(usate - set(elenco))
    assert not mancanti, f"cartelle copiate dai Dockerfile ma non dallo script: {mancanti}"
