"use strict";
// Parità batterie_aria.js e aria_verifica.js ↔ aria/batterie.py e aria/verifica.py: legge i casi [{ modulo, f, a: [argomenti] }]
// dal file passato come primo argomento e scrive i risultati in JSON (Infinity e NaN diventano null).
const fs = require("fs"), path = require("path");
const SITO = path.resolve(__dirname, "..", "..", "fase5-sito", "sito");
const moduli = {};
const casi = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
process.stdout.write(JSON.stringify(casi.map((c) => {
  const m = moduli[c.modulo] || (moduli[c.modulo] = require(path.join(SITO, c.modulo)));
  const r = m[c.f](...c.a);
  return r === undefined ? null : r;
})));
