"use strict";
// Parità progetto_uta.js ↔ aria/progetto.py: legge i casi (JSON, primo argomento) e scrive i risultati su stdout.
const fs = require("fs"), path = require("path");
const U = require(path.resolve(__dirname, "..", "..", "fase5-sito", "sito", "progetto_uta.js"));
const casi = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
// punti come nel gemello Python: [id, stato, portata]; Infinity e NaN non passano dal JSON
process.stdout.write(JSON.stringify(casi.map(([i, giornate]) => {
  const r = U.calcola(i, { batterie: null, giornate });
  const testi = r.errore ? [U.ERRORI[r.errore]] : [r.estate, r.inverno, r.confronto.B].flatMap((s) => s.motivi.map((c) => U.testo(c, r, s)[1])).concat(r.portata.avvisi.map((c) => U.testo(c, r)[1]));
  return { r, testi };
})));
