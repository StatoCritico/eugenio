// node esegui.js <cartella del sito> <file con {valori, serie}>  → risultati della pagina in JSON (senza le 8.760 ore, solo gli indici chiesti)
const fs = require("fs"), A = require(process.argv[2] + "/fv_autoconsumo_calcolo.js");
const x = JSON.parse(fs.readFileSync(process.argv[3], "utf8")), t0 = process.hrtime.bigint();
const r = A.calcola(x), t1 = process.hrtime.bigint(), c = A.confronti(x), t2 = process.hrtime.bigint();
let err = 0, minimo = 0;
const o = r.ore, eta = Math.sqrt((x.valori.rendimento_batteria ?? 90) / 100);
for (let h = 0; h < 8760; h++) {
  for (const k of ["produzione", "consumo", "autoconsumo", "immissione", "prelievo", "soc", "tagliata"]) minimo = Math.min(minimo, o[k][h]);
  // chiusure di ogni ora (FORMULE.md, C3)
  err = Math.max(err, Math.abs(o.produzione[h] + o.recuperata[h] - o.diretto[h] - o.scaldacqua[h] - o.in_batteria[h] - o.immissione[h] - o.tagliata_limite[h]),
    Math.abs(o.consumo[h] - o.autoconsumo[h] - o.prelievo[h]), h ? Math.abs(o.soc[h] - o.soc[h - 1] - o.in_batteria[h] * eta + o.da_batteria[h] / eta) : 0);
}
r.ore = Object.fromEntries(["produzione", "consumo", "autoconsumo", "immissione", "prelievo", "soc"].map((k) => [k, x.indici.map((i) => o[k][i])]));
console.log(JSON.stringify({ r, c, chiusura: err, minimo, ms: [Number(t1 - t0) / 1e6, Number(t2 - t1) / 1e6] }));
