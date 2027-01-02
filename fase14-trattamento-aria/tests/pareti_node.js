"use strict";
// Parità condensa.js e glaser.js ↔ aria/condensa.py e aria/glaser.py: serie sintetica di ?prova=1 con data di fine fissa,
// casi dal file JSON del primo argomento, risultati in JSON su stdout.
const fs = require("fs"), path = require("path");
const SITO = path.resolve(__dirname, "..", "..", "fase5-sito", "sito");
globalThis.window = globalThis;
globalThis.location = { search: "" };
require(path.join(SITO, "numeri.js"));
require(path.join(SITO, "psicro.js"));
const GO = require(path.join(SITO, "gruppi_ore.js"));
const C = require(path.join(SITO, "condensa.js"));
const G = require(path.join(SITO, "glaser.js"));
require(path.join(SITO, "scelta_aria.js"));
const D = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const s = window.EUGENIO_SCELTA_ARIA.serieProva(D.istat, D.anni, { fine: Date.parse(D.fine) });
const t = s.t.map((v) => v + D.freddo), mese = GO.campiOrari(s).mese, anni = s.n / 8766;
const num = (a) => Array.from(a, (v) => (v === v ? v : null));
const clima = C.climaMensile(t, s.ur, mese);
const out = { serie: { t: num(t), ur: num(s.ur), mese: Array.from(mese), p: s.p, anni }, clima,
  superficie: D.superfici.map((o) => C.superficie(o)), rimedi: D.superfici.map((o) => C.rimedi({ ...o, rsi: 0.25 })),
  rischio: D.interni.map((o) => C.rischio({ t, ur: s.ur, mese, anni, f: 0.62, ...o })),
  ventilazione: C.ventilazione({ t, ur: s.ur, mese, anni, p: s.p, ...D.interni[0] }),
  ricambio: D.ricambi.map((o) => C.ricambio({ ...o, p: s.p })), vapore: C.vapore(D.vapore),
  esempi: Object.fromEntries(Object.keys(G.ESEMPI).map((k) => [k, G.esempio(k)])), glaser: [], superficiale: [] };
for (const k of Object.keys(G.ESEMPI)) for (const o of D.interni) {
  const p = G.parete(G.esempio(k)), a = G.anno(p, G.condizioni(clima, o));
  out.glaser.push({ k, U: p.U, sd: p.sd, a, massa: a.piani.map((q) => G.percentoMassa(p, q)) });
}
for (const o of D.interni) for (const q of D.verifiche) {
  const p = G.parete(G.esempio(q.k)), c = G.condizioni(clima, o), { k, ...z } = q;
  out.superficiale.push(G.superficiale(c, { f: G.fRsi(p, z.rsi), R: p.Rtot - p.rsi, interni: o, ...z }), G.superficiale(c, { f: q.ponte, interni: o, ...z }));
}
{ const p = G.parete(D.doppia); out.doppia = G.anno(p, G.condizioni(clima, D.interni[1])); }
process.stdout.write(JSON.stringify(out));
