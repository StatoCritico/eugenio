"use strict";
// Parità clima_aria.js ↔ aria/clima.py (30/12/2026): serie sintetica di prova del sito con data di fine fissa.
const fs = require("fs"), path = require("path");
const SITO = path.resolve(__dirname, "..", "..", "fase5-sito", "sito");
globalThis.window = globalThis;
globalThis.location = { search: "" };
require(path.join(SITO, "psicro.js"));
const G = require(path.join(SITO, "gruppi_ore.js")), K = require(path.join(SITO, "clima_aria.js"));
require(path.join(SITO, "scelta_aria.js"));
const C = JSON.parse(fs.readFileSync(process.argv[2], "utf8")), S = window.EUGENIO_SCELTA_ARIA;
const s = S.serieProva(C.istat, C.anni, { fine: Date.parse(C.fine) });
const idx = G.filtra(s, C.gruppo), lista = (v) => Array.from(v, (x) => (x === x ? x : null));
const tipo = S.normalizzaAnnoTipo(C.tipo), cp = G.campiOrari(tipo);
let senza = "";
try { S.normalizzaAnnoTipo({ ...C.tipo, ur: undefined }); } catch (e) { senza = `${e.senzaUR} ${e.message}`; }
const fasce = (t) => K.leggiFasce(t);
const out = { serie: { inizio: s.inizio, n: s.n, p: s.p, t: lista(s.t), ur: lista(s.ur) }, indici: Array.from(idx),
  giornate: C.giornate.map((g) => K.giornataTipo(s, g.stagione, g.livello, { giorni: g.giorni, indici: g.gruppo ? idx : null })),
  bin: K.bin(s, null), binGruppo: K.bin(s, idx, { passo: 2, fasce: [[22, 6], [8, 18]] }),
  plausibili: C.coppie.map(([t, u]) => K.plausibile(s, t, u)), avvisi: C.coppie.map(([t, u]) => K.avvisoPlausibile({ ...s, comune: "Prova" }, t, u)),
  brina: { ...K.brinaEsterna(s), indici: null }, brina2: { ...K.brinaEsterna(s, idx, { tMin: 0, tMax: 20, urMin: 70 }), indici: null },
  fasce: [fasce("0-4, 4-8"), fasce("22-6"), fasce("8-12,10-14"), fasce("8-8"), fasce("ciao"), fasce(""), fasce("0-24")],
  tipo: { inizio: tipo.inizio, n: tipo.n, p: tipo.p, annoTipo: tipo.annoTipo, t: lista(tipo.t), ur: lista(tipo.ur), ora0: cp.ora[0], giorno0: cp.mmgg[0], oraLuglio: cp.ora[181 * 24], ultima: [cp.mmgg[8759], cp.ora[8759]] }, senza };
process.stdout.write(JSON.stringify(out, (k, v) => (typeof v === "number" && !Number.isFinite(v) ? null : v)));
