"use strict";
// Parità destratificazione.js ↔ aria/destratificazione.py: legge i casi (JSON, primo argomento) e scrive i risultati.
const fs = require("fs"), path = require("path");
const D = require(path.resolve(__dirname, "..", "..", "fase5-sito", "sito", "destratificazione.js"));
const C = JSON.parse(fs.readFileSync(process.argv[2], "utf8")), te = C.te.map((v) => (v === null ? NaN : v));
const out = { geometria: D.geometria(C.casi[0].c), misura: D.daMisura(C.misura), macchine: D.MACCHINE, sistemi: Object.fromEntries(Object.entries(D.SISTEMI).map(([k, v]) => [k, v.g])),
  casi: C.casi.map((x) => D.analisi(te, C.mese, C.anni, x.c, x.p, x.strat, x.mac, x.imp, x.eco)) };
process.stdout.write(JSON.stringify(out, (k, v) => (v === Infinity ? "inf" : v)));
