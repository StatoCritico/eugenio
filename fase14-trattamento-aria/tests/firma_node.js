"use strict";
// Parità firma_energetica.js ↔ aria/firma.py: legge i casi (JSON, primo argomento), calcola con il modulo del sito e scrive su stdout.
const fs = require("fs"), path = require("path");
const SITO = path.resolve(__dirname, "..", "..", "fase5-sito", "sito");
const F = require(path.join(SITO, "firma_energetica.js")), C = require(path.join(SITO, "curve_locali.js"));
const D = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const nudo = (f) => { if (!f) return null; const { residui, ...r } = f; return { ...r, scarto: residui.reduce((a, x) => a + Math.abs(x), 0) }; };
(async () => {
  const out = { casi: [], calendario: (D.calendario || []).map((d) => F.festivo(d)), t95: (D.gl || []).map((g) => F.t95(g)) };
  for (const c of D.casi) {
    let righe = c.righe, passo = c.passo, letto = null;
    if (c.csv !== undefined) { letto = await C.leggiRighe({ nome: "x.csv", byte: new TextEncoder().encode(c.csv) }, c.lettura || {}); righe = letto.righe; passo = letto.passo; }
    const r = {}, s = F.serieOraria(righe, passo), t = c.meteo ? F.allineaMeteo(s, c.meteo) : null;
    r.righe = c.csv !== undefined ? righe : undefined; r.passo = passo; r.avvisi = letto ? letto.avvisi : [];
    r.serie = { ...s, v: Array.from(s.v) };
    r.coerenza = F.coerenza(s, t, c.coerenza || {});
    let escluse = null;
    if (c.escludi) { escluse = new Uint8Array(s.n); for (const x of r.coerenza) if (c.escludi.includes(x.id)) for (const i of x.ore) escluse[i] = 1; }
    r.firme = (c.firme || []).map((o) => {
      const P = F.periodi(s, t, { ...o.periodi, escluse }), out1 = { scartati: P.scartati, punti: P.punti, gruppi: [] };
      for (const g of [0, 1]) { const q = P.punti.filter((x) => x.g === g); if (!q.length) continue; const f = F.adatta(q, o.modello || {}); out1.gruppi.push({ g, f: nudo(f), lontani: f ? F.lontani(q, f) : [] }); }
      if (o.divisione) {
        const R = F.periodi(s, t, { ...o.periodi, escluse, a: o.divisione }), E = F.periodi(s, t, { ...o.periodi, escluse, da: o.divisione }), per = (X, g) => X.punti.filter((x) => x.g === g);
        const cp = [0, 1].map((g) => ({ F: F.adatta(per(R, g), o.modello || {}), punti: per(E, g) })).filter((x) => x.F);
        out1.confronto = F.confronta(cp); out1.normale = F.consumoNormale(cp);
      }
      return out1;
    });
    if (c.bollette) { const B = F.puntiBollette(c.bollette, c.meteo); r.bollette = { ...B, f: nudo(F.adatta(B.punti)) }; }
    if (c.soglia !== undefined) { const d = F.durata(s.v, c.soglia); r.durata = { ...d, ordinati: Array.from(d.ordinati) }; }
    out.casi.push(r);
  }
  process.stdout.write(JSON.stringify(out, (k, v) => (typeof v === "number" && !Number.isFinite(v) ? null : v)));
})().catch((e) => { console.error(e); process.exit(1); });
