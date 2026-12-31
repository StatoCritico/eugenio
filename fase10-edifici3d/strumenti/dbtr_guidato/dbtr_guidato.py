"""Scarico guidato del DBTR dell'Emilia-Romagna (UVL ed EDI) per fogli 1:50.000 – 31/12/2026.

    python dbtr_guidato.py                      apre la pagina locale http://127.0.0.1:8765
    python dbtr_guidato.py --controlla          legge le cartelle, aggiorna lo stato e stampa il riepilogo

La pagina dice quale foglio chiedere, copia il codice negli appunti e apre il Geoportale. **Il modulo del Geoportale lo
compila e lo invia sempre Paolo**: questo programma non contatta mai il portale, non compila campi, non tocca eventuali
controlli «non sono un robot». Riconosce gli zip arrivati (`downloadDBTR_*.zip`), misura quanta parte di ogni foglio e di
ogni comune contengono davvero, li copia in ordine nell'archivio e scrive i comandi `dividi` e `prepara`. Solo libreria
standard (Python 3.10 o più recente). Gli zip originali non si toccano.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import secrets
import shutil
import sqlite3
import struct
import tempfile
import threading
import time
import unicodedata
import webbrowser
import zipfile
import zlib
from collections import Counter, defaultdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

QUI = Path(__file__).resolve().parent
PORTALE = "https://geoportale.regione.emilia-romagna.it/download-data/download-dbtopografico"
SCHEMA_NOME = "downloadDBTR_*.zip"
CELLA_OK = 0.8              # sotto l'80 % delle UVL attese (edizione 2021) di una cella di 1 km si tiene l'elenco, per unirlo
FATTO = 0.95                # foglio o comune fatto con almeno il 95 % delle UVL attese
TRONCATO = 0.9              # un foglio solo arriva al 96–100 % (le celle sul bordo si completano col foglio accanto)
PICCOLO = 200               # fogli con pochissimi edifici (264: 14): la quota non dice nulla
SCOPERTI = ("099030", "099031", "099020")   # senza altezze (o a metà) nell'edizione 2021: Montecopiolo, Sassofeltrio, Verucchio
PARZIALI = ("099025", "099014", "099029", "033004", "037028", "099003", "036027", "099028", "038025")
#           San Leo, Rimini, Montescudo-Monte Colombo, Bettola, Galliera, Coriano, Nonantola, Poggio Torriana, Goro (69–79 %)
CAPOLUOGHI = ("037006", "040012", "040007", "038008", "036023", "033032", "034027", "039014", "035033", "099014")
STRATI = ("V_UVL_GPG", "V_EDI_GPG")
MAX_BYTE = 3 * 10 ** 9      # tetto per un file estratto
_ENV = {1: 32, 2: 48, 3: 48, 4: 64}


class Problema(Exception):
    """Zip che non va, con una spiegazione per la pagina."""


# ------------------------------------------------------------------------------------------------- lettura degli zip
def _membri(zf: zipfile.ZipFile, dest: Path, livello: int = 0) -> None:
    """Estrae in `dest` solo il GeoPackage o gli Shapefile che servono, con il solo nome del file (mai i percorsi)."""
    for m in zf.infolist():
        nome = Path(m.filename.replace("\\", "/")).name
        basso = nome.lower()
        if m.is_dir() or not nome:
            continue
        if basso.endswith(".zip") and livello == 0:
            if m.file_size > MAX_BYTE:
                raise Problema("archivio interno troppo grande")
            with tempfile.TemporaryFile(dir=dest) as t:
                with zf.open(m) as s:
                    shutil.copyfileobj(s, t)
                with zipfile.ZipFile(t) as z2:
                    _membri(z2, dest, 1)
        elif basso == "estraz_procons.gpkg" or (basso.endswith((".shp", ".dbf", ".shx", ".prj", ".cpg")) and basso.startswith("v_")):
            if m.file_size > MAX_BYTE:
                raise Problema("file troppo grande")
            with zf.open(m) as s, open(dest / nome, "wb") as f:
                shutil.copyfileobj(s, f)


def _centri_gpkg(file: Path):
    """[(ID_E dell'edificio, x, y, ID_E della UVL)], {ID_E: COD_COM} degli edifici, codice del sistema di riferimento."""
    con = sqlite3.connect(f"{file.as_uri()}?mode=ro", uri=True)
    try:
        strati = dict(con.execute("SELECT table_name, srs_id FROM gpkg_contents"))
        for s in STRATI:
            if s not in strati:
                raise Problema(f"manca lo strato {s[2:]}: nella richiesta vanno spuntati «Edificio» e «Unità volumetrica»")
        col = con.execute("SELECT column_name FROM gpkg_geometry_columns WHERE table_name = 'V_UVL_GPG'").fetchone()[0]
        uvl = []
        for i, b, u in con.execute(f'SELECT EDI_ID_E, "{col}", ID_E FROM V_UVL_GPG'):
            if b is None or len(b) < 8:
                continue
            n = _ENV.get((b[3] >> 1) & 7, 0)
            if n:
                x0, x1, y0, y1 = struct.unpack_from("<4d" if b[3] & 1 else ">4d", b, 8)
                uvl.append((i, (x0 + x1) / 2, (y0 + y1) / 2, u))
        edi = dict(con.execute("SELECT ID_E, COD_COM FROM V_EDI_GPG"))
        return uvl, edi, strati["V_UVL_GPG"]
    except sqlite3.DatabaseError as e:
        raise Problema(f"GeoPackage rovinato: {e}") from e
    finally:
        con.close()


def _dbf(file: Path, campi: tuple[str, ...]):
    """Righe di un DBF (solo i campi chiesti, testo)."""
    b = file.read_bytes()
    n, testa, lung = struct.unpack_from("<IHH", b, 4)
    pos, p = {}, 1
    for k in range(32, testa - 1, 32):
        if b[k] == 0x0D:
            break
        nome = b[k:k + 11].split(b"\0")[0].decode("latin-1").upper()
        pos[nome] = (p, b[k + 16])
        p += b[k + 16]
    manca = [c for c in campi if c not in pos]
    if manca:
        raise Problema(f"{file.name}: mancano i campi {', '.join(manca)}")
    for r in range(n):
        o = testa + r * lung
        yield tuple(b[o + pos[c][0]:o + sum(pos[c])].decode("utf-8", "replace").strip() for c in campi)


def _centri_shp(cartella: Path):
    f = {p.name.lower(): p for p in cartella.iterdir()}
    for s in STRATI:
        if f"{s.lower()}.shp" not in f or f"{s.lower()}.dbf" not in f:
            raise Problema(f"manca lo strato {s[2:]}: nella richiesta vanno spuntati «Edificio» e «Unità volumetrica»")
    ids = list(_dbf(f["v_uvl_gpg.dbf"], ("EDI_ID_E", "ID_E")))
    b, o, uvl = f["v_uvl_gpg.shp"].read_bytes(), 100, []
    for i, u in ids:
        if o + 12 > len(b):
            break
        parole = struct.unpack_from(">i", b, o + 4)[0]
        if struct.unpack_from("<i", b, o + 8)[0]:
            x0, y0, x1, y1 = struct.unpack_from("<4d", b, o + 12)
            uvl.append((i, (x0 + x1) / 2, (y0 + y1) / 2, u))
        o += 8 + 2 * parole
    return uvl, dict(_dbf(f["v_edi_gpg.dbf"], ("ID_E", "COD_COM"))), None


def leggi_cartella(cartella: Path) -> dict:
    """Contenuto di un'estrazione: UVL per cella di 1 km (EPSG:7791) e codici catastali per cella."""
    cartella = Path(cartella)
    g = cartella / "estraz_procons.gpkg"
    uvl, edi, srs = _centri_gpkg(g) if g.exists() else _centri_shp(cartella)
    if not uvl:
        raise Problema("nessuna unità volumetrica nell'estrazione")
    if srs not in (None, 7791, 25832, 32632) or not all(4.7e5 < x < 8.3e5 and 4.8e6 < y < 5.05e6 for _, x, y, _u in uvl[:200]):
        raise Problema("sistema di coordinate diverso da EPSG:7791: rifare la richiesta con RDN2008 UTM 32N")
    celle, codici, firme = Counter(), defaultdict(Counter), defaultdict(set)
    for i, x, y, u in uvl:
        k = f"{int(x // 1000)}_{int(y // 1000)}"
        celle[k] += 1
        firme[k].add(zlib.crc32(str(u).encode()))
        if edi.get(i):
            codici[k][str(edi[i])] += 1
    return {"uvl": len(uvl), "edifici": len(edi), "celle": dict(celle), "codici": {k: dict(v) for k, v in codici.items()}, "firme": firme}


# ------------------------------------------------------------------------------------------------- stato
def slug(nome: str) -> str:
    t = unicodedata.normalize("NFKD", nome).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


class Lavoro:
    def __init__(self, archivio: Path, cartelle: list[Path], griglia: Path = QUI / "dati" / "griglia_er.json"):
        self.archivio, self.cartelle = Path(archivio), [Path(c) for c in cartelle]
        self.archivio.mkdir(parents=True, exist_ok=True)
        self.g = json.loads(Path(griglia).read_text(encoding="utf-8"))
        self.uvl_attese = {k: sum(n for _, n in v[1]) for k, v in self.g["celle"].items()}
        self.file = self.archivio / "stato.json"
        self.s = {"zip": {}, "inviate": []}
        self.blocco = threading.RLock()
        self.attese: dict[str, tuple] = {}
        if self.file.exists():
            try:
                self.s.update(json.loads(self.file.read_text(encoding="utf-8")))
            except ValueError:
                shutil.copy2(self.file, self.file.with_suffix(".rovinato.json"))

    def salva(self):
        t = self.file.with_suffix(".nuovo")
        t.write_text(json.dumps(self.s, ensure_ascii=False), encoding="utf-8")
        t.replace(self.file)

    # -- zip in arrivo
    def controlla(self, subito: bool = False) -> list[str]:
        """Legge gli zip nuovi. Un file ancora in scarico (dimensione che cambia) aspetta il giro dopo, salvo `subito`."""
        nuovi = []
        with self.blocco:
            for c in self.cartelle:
                if not c.is_dir():
                    continue
                for f in sorted(c.rglob(SCHEMA_NOME)):
                    try:
                        st = f.stat()
                    except OSError:
                        continue
                    if self.archivio.resolve() in f.resolve().parents:
                        continue
                    chiave = f"{re.sub(r' ?[(][0-9]+[)]$', '', f.stem)}:{st.st_size}"       # «… (1).zip» è lo stesso file
                    if chiave in self.s["zip"]:
                        continue
                    firma = (st.st_size, st.st_mtime_ns)
                    if not subito and self.attese.get(str(f)) != firma:
                        self.attese[str(f)] = firma
                        continue
                    self.s["zip"][chiave] = self._registra(f)
                    self.salva()
                    nuovi.append(chiave)
            if nuovi:
                self.comandi()
        return nuovi

    def _registra(self, f: Path) -> dict:
        voce = {"file": f.name, "letto": dt.datetime.now().isoformat(timespec="seconds")}
        num = re.search(r"(\d+)", f.stem)
        dest = self.archivio / "estrazioni" / (num.group(1) if num else slug(f.stem))
        tmp = Path(tempfile.mkdtemp(prefix="_in_arrivo_", dir=self.archivio))
        try:
            with zipfile.ZipFile(f) as z:
                _membri(z, tmp)
            voce.update(leggi_cartella(tmp))
            firme = voce.pop("firme")         # si tengono solo per le celle a metà: servono a unirle col foglio accanto
            voce["meta"] = {k: sorted(firme[k]) for k, n in voce["celle"].items()
                            if k in self.uvl_attese and n < CELLA_OK * self.uvl_attese[k]}
            fogli = Counter()
            for k, n in voce["celle"].items():
                if k in self.g["celle"]:
                    fogli[self.g["celle"][k][0]] += n
            voce["fogli"] = [a for a, _ in fogli.most_common()]
            dest = dest.with_name(f"{dest.name}_foglio-{voce['fogli'][0]}") if voce["fogli"] else dest
            dest.parent.mkdir(exist_ok=True)
            if dest.exists():
                shutil.rmtree(dest)
            tmp.rename(dest)
            voce["cartella"] = dest.relative_to(self.archivio).as_posix()
        except Problema as e:
            voce["problema"] = str(e)
        except (zipfile.BadZipFile, EOFError, OSError, struct.error, KeyError, IndexError) as e:
            voce["problema"] = f"zip incompleto o rovinato ({type(e).__name__}): riscaricarlo dal collegamento dell'email"
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        return voce

    # -- avanzamento
    def coperte(self, zip_=None) -> dict[str, float]:
        """Quota arrivata (0–1) di ogni cella di 1 km. Le metà di estrazioni diverse (celle sul bordo tra due fogli) si
        uniscono per ID_E, così gli edifici ripetuti contano una volta."""
        piene, meta = set(), defaultdict(set)
        for z in self.s["zip"].values() if zip_ is None else [zip_]:
            for k, n in z.get("celle", {}).items():
                if k in self.uvl_attese and n >= CELLA_OK * self.uvl_attese[k]:
                    piene.add(k)
            for k, v in z.get("meta", {}).items():
                meta[k].update(v)
        return {**{k: min(1.0, len(v) / self.uvl_attese[k]) for k, v in meta.items()}, **dict.fromkeys(piene, 1.0)}

    def foglio_dello_zip(self, z: dict) -> tuple[str, float, list[str]] | None:
        """(foglio chiesto, quota arrivata, comuni dove manca di più) se lo zip sembra un foglio intero, per accorgersi
        di un'estrazione troncata; None se è un'estrazione per comune o per area."""
        inviati = {x["foglio"] for x in self.s["inviate"]}
        if not z.get("fogli") or z["fogli"][0] not in inviati:
            return None
        f, ok, tot, avuto, manca = z["fogli"][0], self.coperte(z), 0, 0.0, Counter()
        for k, (g, cc) in self.g["celle"].items():
            if g == f:
                for c, n in cc:
                    tot += n
                    avuto += n * ok.get(k, 0.0)
                    manca[c] += n * (1 - ok.get(k, 0.0))
        return f, avuto / tot, [self.g["comuni"][c][1] for c, n in manca.most_common(4) if n >= 20]

    def avanzamento(self) -> dict:
        ok = self.coperte()
        fo, co, tot_f, tot_c = Counter(), Counter(), Counter(), Counter()
        for k, (f, cc) in self.g["celle"].items():
            for c, n in cc:
                tot_f[f] += n
                tot_c[c] += n
                fo[f] += n * ok.get(k, 0.0)
                co[c] += n * ok.get(k, 0.0)
        st = lambda q: "fatto" if q >= FATTO else "parziale" if q > 0 else "mancante"   # noqa: E731
        com = [{"istat": c[0], "nome": c[1], "uvl": tot_c[i], "quota": round(co[i] / tot_c[i], 3) if tot_c[i] else 0.0}
               for i, c in enumerate(self.g["comuni"])]
        for c in com:
            c["stato"] = st(c["quota"])
        grado = {i: 1 if c[0] in SCOPERTI else 2 if c[0] in PARZIALI else 3 if c[0] in CAPOLUOGHI else 4
                 for i, c in enumerate(self.g["comuni"])}
        inviate = Counter(x["foglio"] for x in self.s["inviate"])
        peso = Counter()                       # UVL attese dei comuni di ogni grado in ogni foglio, per l'ordine
        for f, cc in self.g["celle"].values():
            for c, n in cc:
                peso[f, grado[c]] += n
        fogli = []
        for k, d in self.g["fogli"].items():
            p = min(grado[i] for i in d["comuni"])
            q = fo[k] / tot_f[k] if tot_f[k] else 0.0
            q = 1.0 if q >= 0.5 and tot_f[k] < PICCOLO else q          # pochi edifici, quasi tutti sul bordo
            fogli.append({"foglio": k, "km2": d["km2"], "uvl": d["uvl"], "senza_altezza": d["senza_altezza"], "quota": round(q, 3),
                          "stato": st(q), "inviate": inviate[k], "comuni": [self.g["comuni"][i][1] for i in d["comuni"]],
                          "priorita": p, "peso": d["senza_altezza"] if p == 4 else peso[k, p]})
        fogli.sort(key=lambda x: (x["stato"] == "fatto", x["inviate"] > 0, x["priorita"], -x["peso"]))
        oggi = dt.date.today().isoformat()
        return {"fogli": fogli, "comuni": com, "oggi": sum(x["quando"].startswith(oggi) for x in self.s["inviate"]),
                "limite": self.g["richieste_giorno"], "zip": [self._voce(z) for z in reversed(list(self.s["zip"].values()))],
                "archivio": str(self.archivio), "cartelle": [str(c) for c in self.cartelle]}

    def _voce(self, z: dict) -> dict:
        v = {k: x for k, x in z.items() if k not in ("celle", "codici", "meta")}
        f = self.foglio_dello_zip(z)
        if f:
            v["foglio"], v["quota"] = f[0], round(f[1], 3)
            if f[1] < TRONCATO and self.g["fogli"][f[0]]["uvl"] >= PICCOLO:
                v["avviso"] = (f"foglio {f[0]} arrivato al {f[1]:.0%}: sembra troncato"
                               + (f", manca soprattutto a {', '.join(f[2])}" if f[2] else "") + ". Rifare la richiesta.")
        return v

    def segna_inviata(self, foglio: str, annulla: bool = False):
        if foglio not in self.g["fogli"]:
            raise ValueError("foglio sconosciuto")
        with self.blocco:
            if annulla:
                for i in range(len(self.s["inviate"]) - 1, -1, -1):
                    if self.s["inviate"][i]["foglio"] == foglio:
                        del self.s["inviate"][i]
                        break
            else:
                self.s["inviate"].append({"foglio": foglio, "quando": dt.datetime.now().isoformat(timespec="seconds")})
            self.salva()

    # -- comandi per la fase 10
    def comandi(self) -> Path:
        """comandi_prepara.txt: `dividi` e `prepara` per ogni comune completo, con tutte le estrazioni che lo toccano."""
        a = self.avanzamento()
        nomi = {i: c for i, c in enumerate(self.g["comuni"])}
        princ = {k: max(v[1], key=lambda x: x[1])[0] for k, v in self.g["celle"].items() if v[1]}
        celle_di = defaultdict(set)
        for k, (_, cc) in self.g["celle"].items():
            for c, _n in cc:
                celle_di[c].add(k)
        cod = defaultdict(Counter)            # comune → codice catastale più frequente nelle celle dove è prevalente
        for z in self.s["zip"].values():
            for k, v in z.get("codici", {}).items():
                if k in princ:
                    cod[princ[k]].update(v)
        righe = ["# Scritto da dbtr_guidato.py: comuni completi, pronti per la fase 10 (dalla cartella fase10-edifici3d).",
                 "# DTM: i quadranti DTM5x5_ed2025_*_7791.zip che coprono il comune; ARCHIVIO: la cartella degli archivi.", ""]
        for i, c in nomi.items():
            if a["comuni"][i]["stato"] != "fatto" or not cod[i]:
                continue
            fonti = [z for z in self.s["zip"].values() if z.get("cartella") and celle_di[i] & set(z["celle"])]
            nome, codice = slug(c[1]), cod[i].most_common(1)[0][0]
            gp = [f'"{self._sorgente(z)}"' for z in fonti]
            div = [f'"divisi/{nome}/{Path(z["cartella"]).name}/estraz_procons.gpkg"' for z in fonti]
            righe += [f"# {c[1]} ({c[0]}, {codice})",
                      f"python -m edifici3d dividi --gpkg {' '.join(gp)} --codici {codice} --istat {c[0]} --uscita divisi/{nome}",
                      f"python -m edifici3d prepara --comune {nome} --istat {c[0]} --gpkg {' '.join(div)} --dtm DTM --archivio ARCHIVIO", ""]
        f = self.archivio / "comandi_prepara.txt"
        f.write_text("\n".join(righe), encoding="utf-8")
        with open(self.archivio / "comuni_stato.csv", "w", encoding="utf-8-sig", newline="") as t:
            t.write("istat;comune;uvl_attese;quota;stato\r\n")
            for c in a["comuni"]:
                t.write(f"{c['istat']};{c['nome']};{c['uvl']};{str(c['quota']).replace('.', ',')};{c['stato']}\r\n")
        return f

    def _sorgente(self, z: dict) -> str:
        c = self.archivio / z["cartella"]
        return str(c / "estraz_procons.gpkg" if (c / "estraz_procons.gpkg").exists() else c)


# ------------------------------------------------------------------------------------------------- pagina locale
def servi(lav: Lavoro, porta: int, apri: bool = True):
    gettone = secrets.token_urlsafe(16)

    class H(BaseHTTPRequestHandler):
        def _via(self, codice, corpo, tipo="application/json; charset=utf-8"):
            b = corpo if isinstance(corpo, bytes) else json.dumps(corpo, ensure_ascii=False).encode()
            self.send_response(codice)
            self.send_header("Content-Type", tipo)
            self.send_header("Content-Length", str(len(b)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(b)

        def _host(self):
            return self.headers.get("Host", "") in (f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}")

        def do_GET(self):
            if not self._host():
                return self._via(403, {"errore": "solo da questo computer"})
            if self.path == "/":
                t = (QUI / "pagina.html").read_text(encoding="utf-8").replace("__GETTONE__", gettone).replace("__PORTALE__", PORTALE)
                return self._via(200, t.encode(), "text/html; charset=utf-8")
            if self.path == "/stato":
                with lav.blocco:
                    return self._via(200, lav.avanzamento())
            return self._via(404, {"errore": "non c'è"})

        def do_POST(self):
            if not self._host() or not secrets.compare_digest(self.headers.get("X-Gettone", ""), gettone):
                return self._via(403, {"errore": "richiesta non valida"})
            try:
                d = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 10_000)) or b"{}")
                if self.path == "/inviata":
                    lav.segna_inviata(str(d.get("foglio")), bool(d.get("annulla")))
                elif self.path == "/controlla":
                    lav.controlla(subito=True)
                else:
                    return self._via(404, {"errore": "non c'è"})
            except ValueError as e:
                return self._via(400, {"errore": str(e)})
            return self._via(200, {"ok": True})

        def log_message(self, *a):
            pass

    srv = ThreadingHTTPServer(("127.0.0.1", porta), H)

    def guarda():
        while True:
            try:
                for k in lav.controlla():
                    z = lav.s["zip"][k]
                    print(z["file"], "→", z.get("problema") or f"foglio {', '.join(z['fogli'][:3])}, {z['uvl']} UVL", flush=True)
            except Exception as e:   # noqa: BLE001 - la sorveglianza non deve fermarsi
                print("controllo della cartella non riuscito:", e, flush=True)
            time.sleep(5)

    threading.Thread(target=guarda, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_port}/"
    print(f"Pagina: {url}\nArchivio: {lav.archivio}\nCartelle controllate: {', '.join(map(str, lav.cartelle))}\nPer chiudere: Ctrl+C", flush=True)
    if apri:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


def main(argv=None) -> int:
    casa = Path.home()
    p = argparse.ArgumentParser(description="Scarico guidato del DBTR dell'Emilia-Romagna")
    p.add_argument("--cartella", type=Path, action="append", help="dove arrivano gli zip (ripetibile; predefinita Download)")
    p.add_argument("--archivio", type=Path, default=casa / "Documents" / "claude" / "dbtr_er", help="dove mettere le estrazioni")
    p.add_argument("--porta", type=int, default=8765)
    p.add_argument("--controlla", action="store_true", help="un controllo solo, senza pagina")
    a = p.parse_args(argv)
    lav = Lavoro(a.archivio, a.cartella or [casa / "Downloads"])
    if a.controlla:
        lav.controlla(subito=True)
        lav.comandi()
        s = lav.avanzamento()
        for z in s["zip"]:
            print(z["file"], "→", z.get("problema") or f"{z['uvl']} UVL, fogli {', '.join(z['fogli'][:4])}")
        c = Counter(x["stato"] for x in s["comuni"])
        print("Comuni:", dict(c), "| fogli:", dict(Counter(x["stato"] for x in s["fogli"])))
        return 0
    servi(lav, a.porta)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
