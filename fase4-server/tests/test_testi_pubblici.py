"""Relazioni, allegati e file scaricabili citano solo EuGEnio: mai nomi di persone, sigle delle decisioni interne, fasi del
codice, agenti o altri riferimenti a come il servizio è stato costruito. Il controllo guarda i testi di partenza (registro,
allegati, regole, norme), i documenti composti (PDF, Word, tutte le regioni) e i fogli Excel del sito. Nessuna rete.
"""
from __future__ import annotations

import ast
import html
import io
import re
import sys
import tomllib
import zipfile
from pathlib import Path

import pytest

RADICE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(RADICE / "fase18-fv-vincoli" / "tests"))
from test_fv_vincoli import CORPO, ambiente  # noqa: E402,F401 - fixture importata
import test_allegati as TA  # noqa: E402

from fv_vincoli import allegati as AL  # noqa: E402
from fv_vincoli.idonee import REGIONI  # noqa: E402
from servizio import fv_vincoli_relazione as RZ, report as R  # noqa: E402

VIETATO = re.compile(
    r"\b[Dd]ecision[ei] di (?!EuGEnio)[A-Z]|\bPaolo Bianco\b|\b(?:di|da|a) Paolo\b|\bClaude\b|\b[Aa]gente [A-F]\b|\bagente [a-z]+-[a-z]+"
    r"|\b[Dd]ecision[ei] (?:del \d|[DV]\d)|\(D[A-I]\)|[(,] ?(?:D\d{1,2}(?:\.\d)?|V\d|ID\d+)\)|\brisposta \d?[A-C]\b|relazioni AUSL"
    r"|\bda(?:l|llo) workspace\b|\bfase 1?\d del codice\b|\bdella fase \d|\b[Tt]appa \d|foglio originale|dell'originale|pull request|DA_FARE")
F18, F19 = RADICE / "fase18-fv-vincoli" / "fv_vincoli", RADICE / "fase19-idroelettrico" / "idro"
STRUMENTI = RADICE / "fase5-sito" / "sito" / "strumenti"


def _pulito(testo: str, dove: str) -> None:
    trovati = [testo[max(0, m.start() - 60):m.end() + 40] for m in VIETATO.finditer(testo)]
    assert not trovati, f"{dove}: {trovati[:5]}"


def _stringhe(o, dove=""):
    if isinstance(o, dict):
        for k, v in o.items():
            yield from _stringhe(v, f"{dove}.{k}")
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from _stringhe(v, f"{dove}[{v.get('id', i) if isinstance(v, dict) else i}]")
    elif isinstance(o, str):
        yield dove, o


@pytest.mark.parametrize("f", [F18 / "registro.toml", F18 / "allegati.toml", F18 / "regole_idonee.toml", F18 / "norme.toml",
                               F19 / "regole.toml", F19 / "fonti.toml"], ids=lambda f: f"{f.parent.name}/{f.name}")
def test_testi_di_partenza(f):
    for dove, t in _stringhe(tomllib.loads(f.read_text(encoding="utf-8"))):
        _pulito(t, f"{f.name}{dove}")


@pytest.mark.parametrize("f", [*sorted((F18 / "regioni").glob("*.py")), *[F18 / x for x in ("analisi.py", "allegati.py", "avvisi.py", "cumulo.py", "idonee.py", "intorno.py", "concorrenza.py")],
                               F19 / "scouting.py", F19 / "deflusso.py", F19 / "approfondisci.py",
                               *[RADICE / "fase4-server" / "servizio" / x for x in ("report.py", "report_servizi.py", "storici.py", "fv_vincoli_relazione.py", "idro_relazione.py", "anno_tipo.py")]],
                         ids=lambda f: f"{f.parent.name}/{f.name}")
def test_frasi_nel_codice_delle_relazioni(f):
    albero = ast.parse(f.read_text(encoding="utf-8"))
    commenti = {id(n.value) for n in ast.walk(albero) if isinstance(n, ast.Expr)}          # docstring: non finiscono nei file
    for n in ast.walk(albero):
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in commenti and "%s" not in n.value:
            _pulito(n.value, f"{f.name}:{n.lineno}")


def _testo(b: bytes, formato: str) -> str:
    if formato == "pdf":
        from pypdf import PdfReader
        return " ".join(" ".join(p.extract_text() for p in PdfReader(io.BytesIO(b)).pages).split())
    z = zipfile.ZipFile(io.BytesIO(b))
    return " ".join(html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"</w:p>", " ", z.read(n).decode("utf-8")))) for n in z.namelist() if n.endswith(".xml"))


@pytest.mark.parametrize("regione", REGIONI)
def test_allegati_di_ogni_regione_con_tutti_gli_strati(regione):
    """Tutti gli strati della regione «trovati», con la nota del registro: è il caso con più testo possibile."""
    esiti = [TA._e(s["id"], "interferenza", nota=" ".join(filter(None, (s.get("note"), s.get("nota_scelta"), s.get("decisione")))),
                   norma=s.get("norma", "")) for s in TA.REG if s.get("regione") in (None, "", regione)]
    for stato in ("interferenza", "non_disponibile"):
        e = TA._esito(regione, [{**x, "esito": stato} for x in esiti], comune="Prova", agrivoltaico=True, cer=True)
        e["allegati"] = AL.allegati(e, TA.REG)
        for dove, t in _stringhe(e["allegati"]):
            _pulito(t, f"{regione}{dove}")
        assert all(not v.get("rif") for v in e["allegati"]["verifiche"]["voci"])
    # PDF vero degli allegati, a gruppi di strati (tutti insieme non stanno in una riga di tabella)
    for k in range(0, len(esiti), 25):
        e = TA._esito(regione, [{**x, "nota": ""} for x in esiti[k:k + 25]], comune="Prova", agrivoltaico=True, cer=True)
        e["allegati"] = AL.allegati(e, TA.REG)
        _pulito(_testo(R.genera(R.Documento(titolo="Prova", sezioni=RZ.sezioni_allegati(e)), "pdf"), "pdf"), regione)


@pytest.mark.parametrize("formato", ["pdf", "docx"])
def test_relazione_completa(ambiente, formato):  # noqa: F811
    r = ambiente[0].post(f"/api/fv-vincoli/relazione?formato={formato}", json=CORPO)
    assert r.status_code == 200
    t = _testo(r.content, formato)
    assert "EuGEnio" in t
    _pulito(t, formato)


@pytest.mark.parametrize("nome", ["FV_autoconsumo.xlsx", "CHP_autoconsumo.xlsx", "psicro_UTA.xlsx", "progetto_UTA.xlsx"])
def test_fogli_excel_del_sito(nome):
    z = zipfile.ZipFile(STRUMENTI / nome)
    for n in z.namelist():
        if n.endswith((".xml", ".vml")):
            t = re.sub(r"<(f|formula1|formula2|definedName|c:f)\b[^>]*>[^<]*</\1>", "", z.read(n).decode("utf-8"))          # le formule citano celle come D8
            _pulito(html.unescape(" ".join(re.findall(r">([^<>]+)<", t))), f"{nome}/{n}")
    assert "EuGEnio" in z.read("docProps/core.xml").decode("utf-8")
