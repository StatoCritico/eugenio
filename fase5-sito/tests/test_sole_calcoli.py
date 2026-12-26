"""Calcoli di sole, ombre e irradiazione sui tetti veri (sole_calcoli.js, 26/12/2026), in Node, senza rete né browser.

  - invarianti: irradiazione sul piano orizzontale = radiazione globale; casa isolata a falde = nessuna perdita per ombre; ore di
    sole di un punto libero = tramonto − alba; cielo visto da una parete contro la formula del canyon;
  - confronto con pvlib (si salta se manca): posizione del sole, trasposizione su tetti e facciate, stesso meteo sintetico;
  - rettangolo massimo in una falda, superficie utile, orizzonte scritto a mano.
"""
from __future__ import annotations

import json
import math
import shutil
import subprocess
from pathlib import Path

import pytest

SITO = Path(__file__).resolve().parents[1] / "sito"
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="node non disponibile")
LAT, LON = 44.06, 12.57


def js(codice: str):
    testo = (f"const E = require({json.dumps(str(SITO / 'edifici_calcoli.js'))}), S = require({json.dumps(str(SITO / 'sole_calcoli.js'))});"
             f"const LAT = {LAT}, LON = {LON};\n{codice}")
    r = subprocess.run(["node", "-e", testo], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout)


CASA = """function casa(B, D, g, x = 0, y = 0, id = "c", edificio = "e") { const c = { id, edificio, gronda: 6, buchi: [], ring: [[x, y], [x + B, y], [x + B, y + D], [x, y + D], [x, y]] };
  const r = E.tettoScelto(c, g); return Object.assign(c, { colmo: r.colmo, tetto: r.tipo, falde: r.falde }); }
function perdite(c, altri = []) { const cl = E.climaSintetico(2025, LAT, LON), ost = [c, ...altri].flatMap((q) => S.volumi(q));
  return S.volumi(c).flatMap((v) => S.pezziTetto(v, 3)).map((f) => { const oz = f.pezzi.map((p) => S.liberaPiano(S.orizzonte([p.centro[0], p.centro[1], p.centro[2] + 0.1], ost, 72), f.inclinazione, f.orientamento));
    const r = S.irradiazione(cl, LAT, LON, f.pezzi.map(() => f), oz), t = (k) => r.reduce((s, q, i) => s + q[k] * f.pezzi[i].area, 0);
    return { or: Math.round(f.orientamento), inc: f.inclinazione, area: f.area, perdita: 100 * (1 - t("annuo") / t("libero")) }; }); }
"""


@pytest.mark.parametrize("base, prof", [(12, 10), (40, 14)])
@pytest.mark.parametrize("gradi", [22, 35])
def test_casa_isolata_non_fa_ombra_a_se_stessa(base, prof, gradi):
    """Prima ogni corpo era un prisma alto fino al colmo: una falda sud isolata a 35° perdeva dal 13 al 17 %."""
    r = js(CASA + f"console.log(JSON.stringify(perdite(casa({base}, {prof}, {gradi}))));")
    assert len(r) in (2, 4) and all(abs(f["perdita"]) < 0.01 for f in r), r
    assert all(abs(f["inc"] - gradi) < 0.1 for f in r)
    # superficie inclinata = pianta / cos (a 35°, +22 %)
    assert sum(f["area"] for f in r) == pytest.approx(base * prof / math.cos(math.radians(gradi)), rel=0.005)


def test_vicino_a_sud_fa_ombra_e_a_nord_no():
    r = js(CASA + """const c = casa(12, 10, 30), alto = (y) => ({ id: "v", edificio: "v", gronda: 18, buchi: [], ring: [[-10, y], [22, y], [22, y + 10], [-10, y + 10], [-10, y]] });
      console.log(JSON.stringify([perdite(c, [alto(-18)]), perdite(c, [alto(18)])]));""")
    sud = lambda l: next(f["perdita"] for f in l if f["or"] == 180)     # noqa: E731
    assert sud(r[0]) > 15 and 0 <= sud(r[1]) < 1.5, r                     # a nord si perde solo un po' di cielo


def test_orizzonte_come_prima_per_i_prismi():
    """Per ostacoli senza falde il profilo è lo stesso della funzione di edifici_calcoli.js, direzione per direzione."""
    r = js("""const o = []; for (let i = 0; i < 8; i++) for (let j = 0; j < 8; j++) o.push({ ring: [[i * 22 - 80, j * 22 - 80], [i * 22 - 70, j * 22 - 78], [i * 22 - 71, j * 22 - 68], [i * 22 - 81, j * 22 - 70]], cima: 8 + (i * 3 + j) % 6 });
      let m = 0; for (const p of [[3.13, 5.27, 1], [-20.31, 14.17, 6], [40.41, 2.09, 9.5]]) { const a = E.orizzonte(p, o), b = S.orizzonte(p, o); a.forEach((x, k) => { m = Math.max(m, Math.abs(x - b[k])); }); } console.log(JSON.stringify(m));""")
    assert r < 1e-4


@pytest.mark.parametrize("d", [5, 10, 20])
def test_cielo_visto_da_una_parete_contro_il_canyon(d):
    """Parete alta 9 m con un edificio lungo di pari altezza davanti: (H + d − √(H² + d²)) / H rispetto alla parete libera."""
    r = js(f"""const o = [{{ ring: [[-900, {-d - 10}], [900, {-d - 10}], [900, {-d}], [-900, {-d}]], cima: 9 }}]; let s = 0; const n = 60;
      for (let i = 0; i < n; i++) s += E.cieloVisto(S.orizzonte([0, 0, 9 * (i + 0.5) / n], o, 360, 9999), 90, 180); console.log(s / n);""")
    assert r == pytest.approx((9 + d - math.hypot(9, d)) / 9, abs=0.005)


def test_cielo_visto_casi_limite():
    r = js("""const u = (g) => new Array(72).fill(g); console.log(JSON.stringify([E.cieloVisto(u(0), 35, 120), E.cieloVisto(u(20), 0, 180), E.cieloVisto(u(90), 30, 180), E.cieloVisto([], 30, 180)]));""")
    assert r[0] == 1 and r[1] == pytest.approx(math.cos(math.radians(20)) ** 2, abs=1e-9) and r[2] == pytest.approx(0, abs=1e-9) and r[3] == 1


def test_piano_orizzontale_uguale_alla_globale():
    """Invariante che avrebbe trovato il meteo spostato di ore: su un piano orizzontale libero arriva la radiazione globale."""
    r = js("""const cl = E.climaSintetico(2025, LAT, LON), g = cl.ghi.reduce((a, b) => a + b, 0) / 1000, x = S.irradiazione(cl, LAT, LON, [{ inclinazione: 0, orientamento: 180 }], [null])[0];
      console.log(JSON.stringify([g, x.annuo, x.mensile[11], x.mensile.reduce((a, b) => a + b, 0)]));""")
    assert r[1] == pytest.approx(r[0], rel=0.01) and r[2] > 0 and r[3] == pytest.approx(r[1])


def test_ore_di_sole_di_un_punto_libero():
    r = js("""const f = (m, g) => { const r = S.oreGiorno(LAT, LON, 2026, m, g, new Array(72).fill(0)); return [r.sole, r.possibili, (r.tratti[0][1] - r.tratti[0][0]) / 36e5, r.tratti.length]; };
      const muro = S.oreGiorno(LAT, LON, 2026, 5, 21, Array.from({ length: 72 }, (_, k) => (k >= 36 ? 89 : 0)));
      const nord = S.oreGiorno(LAT, LON, 2026, 11, 21, null, { inclinazione: 90, orientamento: 0 });
      console.log(JSON.stringify([f(11, 21), f(5, 21), muro.sole, nord.sole]));""")
    for sole, possibili, durata, tratti in r[:2]:
        assert sole == possibili == pytest.approx(durata, abs=1e-6) and tratti == 1
    assert 8.6 < r[0][0] < 9.0 and 15.3 < r[1][0] < 15.6       # solstizi a 44°
    assert r[2] == pytest.approx(r[1][0] / 2, abs=0.2)          # muro a ovest: solo il mattino
    assert r[3] == 0                                              # parete nord a dicembre: mai sole diretto


def test_due_estremi_dell_elettronica():
    r = js("""const cl = E.climaSintetico(2025, LAT, LON), p = { inclinazione: 10, orientamento: 180 }, libero = new Array(72).fill(0), ombra = Array.from({ length: 72 }, (_, k) => (k > 18 && k < 36 ? 50 : 0));
      const a = S.dueEstremi(cl, LAT, LON, p, [libero, libero]), b = S.dueEstremi(cl, LAT, LON, p, [libero, libero, ombra]); console.log(JSON.stringify([a.libero, a.media, a.peggiore, b.libero, b.media, b.peggiore]));""")
    assert r[0] == pytest.approx(r[1]) == pytest.approx(r[2])
    assert r[5] < r[4] < r[3] and (r[3] - r[5]) == pytest.approx(3 * (r[3] - r[4]), rel=0.02)     # un punto su tre in ombra


def test_volumi_dai_pezzi_e_volumi_tecnici():
    r = js("""const c = { id: "K", edificio: "E", gronda: 9, buchi: [], ring: [[0, 0], [20, 0], [20, 10], [0, 10]], pezzi: [
        { ring: [[0, 0], [10, 0], [10, 10], [0, 10]], gronda: 6, forma: "piano", volumi: [{ ring: [[2, 2], [4, 2], [4, 4], [2, 4]], base: 6, alto: 8 }] },
        { ring: [[10, 0], [20, 0], [20, 10], [10, 10]], gronda: 9, forma: "monofalda", falde3d: [[[10, 0, 9], [20, 0, 9], [20, 10, 12], [10, 10, 12]]] }] };
      const v = S.volumi(c, 1); console.log(JSON.stringify([v.map((x) => [x.gronda, x.falde.length, !!x.tecnico]), S.quotaTetto(v[2], [15, 5]), S.cima(v[2]), S.pendenza(v[2].falde[0].piano), S.orientamento(v[2].falde[0].piano)]));""")
    assert r[0] == [[7, 0, False], [9, 0, True], [10, 1, False]]
    assert r[1] == pytest.approx(11.5) and r[2] == pytest.approx(13) and r[3] == pytest.approx(math.degrees(math.atan(0.3))) and r[4] == pytest.approx(180)


def test_rettangolo_dentro_e_area_utile():
    r = js("""const tri = [[0, 0], [20, 0], [10, 10]], q = S.rettangoloDentro(tri, [1, 0], [0, 1], 0.5), L = S.rettangoloDentro([[0, 0], [30, 0], [30, 10], [10, 10], [10, 30], [0, 30]], [1, 0], [0, 1], 0.5);
      console.log(JSON.stringify([E.area(q), q.every((p) => E.dentro(p, tri)), E.area(L), S.areaUtile([[0, 0], [20, 0], [20, 10], [0, 10]], 0.5), S.rettangoloDentro([[0, 0], [1.5, 0], [1.5, 1.5], [0, 1.5]], [1, 0], [0, 1], 0.5)]));""")
    assert 35 < r[0] <= 43 and r[1] and r[2] == pytest.approx(29 * 9, rel=0.05) and r[3] == pytest.approx(19 * 9, rel=0.02) and r[4] is None


def test_orizzonte_scritto_a_mano():
    r = js("""const prova = (t) => { try { return S.leggiOrizzonte(t); } catch (e) { return e.message; } };
      const h = S.daPunti(S.leggiOrizzonte("350:10; 10:20"), 36);
      console.log(JSON.stringify([prova("90:12,5, 180:3"), prova("sud 12"), prova("90:95"), prova(""), h[0], S.daPunti(S.leggiOrizzonte(S.scriviOrizzonte(h)), 36).every((x, i) => Math.abs(x - h[i]) < 0.06)]));""")
    assert r[0] == [[90, 12.5], [180, 3]] and "azimut:altezza" in r[1] and "0 e 89" in r[2] and r[3] == [] and r[4] == pytest.approx(15) and r[5]


def test_sole_e_irradiazione_contro_pvlib():
    """Posizione del sole entro 0,05° e irradiazione annua entro il 2 % su tetti e facciate, con lo stesso meteo."""
    pvlib, pd = pytest.importorskip("pvlib"), pytest.importorskip("pandas")
    piani = [(30, 180), (22, 90), (35, 0), (90, 180), (90, 90), (90, 270), (90, 0)]
    r = js(f"""const cl = E.climaSintetico(2025, LAT, LON), p = {json.dumps(piani)}.map(([i, o]) => ({{ inclinazione: i, orientamento: o }}));
      console.log(JSON.stringify({{ ghi: cl.ghi, dhi: cl.dhi, irr: S.irradiazione(cl, LAT, LON, p, null).map((x) => x.annuo),
        sole: [[2026, 11, 21, 11], [2026, 5, 21, 6], [2026, 2, 21, 15]].map((d) => {{ const s = E.sole(new Date(Date.UTC(...d)), LAT, LON); return [s.azimut, s.altezza]; }}) }}));""")
    t = pd.DatetimeIndex([pd.Timestamp(2026, 12, 21, 11, tz="UTC"), pd.Timestamp(2026, 6, 21, 6, tz="UTC"), pd.Timestamp(2026, 3, 21, 15, tz="UTC")])
    sp = pvlib.solarposition.get_solarposition(t, LAT, LON)
    for (az, al), (_, x) in zip(r["sole"], sp.iterrows()):
        assert az == pytest.approx(x.azimuth, abs=0.05) and al == pytest.approx(x.apparent_elevation, abs=0.05)
    ore = pd.date_range("2025-01-01", periods=len(r["ghi"]), freq="h", tz="UTC") - pd.Timedelta(minutes=30)
    s = pvlib.solarposition.get_solarposition(ore, LAT, LON)
    ghi, dhi = pd.Series(r["ghi"], ore, dtype=float), pd.Series(r["dhi"], ore, dtype=float)
    cz = pvlib.tools.cosd(s.apparent_zenith)
    dni = ((ghi - dhi) / cz).where(cz > 0.087, 0).clip(0, 1100)
    extra, am = pvlib.irradiance.get_extra_radiation(ore), pvlib.atmosphere.get_relative_airmass(s.apparent_zenith)
    for (i, o), mio in zip(piani, r["irr"]):
        g = pvlib.irradiance.get_total_irradiance(i, o, s.apparent_zenith, s.azimuth, dni, ghi, dhi, dni_extra=extra, airmass=am, albedo=0.2, model="perez")
        assert mio == pytest.approx(g.poa_global.fillna(0).sum() / 1000, rel=0.02), (i, o)
