"use strict";
// Parità recuperatori.js ↔ aria/recuperatori.py: legge i casi (JSON, primo argomento) e scrive i risultati del sito. Per tests/test_recuperatori.py.
const fs = require("fs"), path = require("path");
const SITO = path.resolve(__dirname, "..", "..", "fase5-sito", "sito");
const P = require(path.join(SITO, "psicro.js")), G = require(path.join(SITO, "gruppi_ore.js")), R = require(path.join(SITO, "recuperatori.js")), F = require(path.join(SITO, "aria_freecooling.js"));
const C = JSON.parse(fs.readFileSync(process.argv[2], "utf8")), f32 = (v) => Float32Array.from(v.map((q) => (q === null ? NaN : q)));
const t = f32(C.serie.t), ur = f32(C.serie.ur), p = C.serie.p, V = P.vettori(t, ur, p), serie = { inizio: C.serie.inizio, n: t.length, t, ur }, K = G.campiOrari(serie);
const d = { t, x: V.x, h: V.h, p, mese: K.mese, ora: K.ora, dow: K.dow, anni: G.anniSerie(serie) };
const out = { x: Array.from(V.x), h: Array.from(V.h), mese: Array.from(K.mese), ora: Array.from(K.ora), dow: Array.from(K.dow), anni: d.anni,
  casi: C.opzioni.map((o) => R.confronta(d, o)),
  freecooling: C.freecooling.map((o) => F.riassumi(F.calcola(t, V.x, V.h, p, o), Array.from(t.keys()), d.anni, K.mese)),
  economia: C.economia.map(([q, e]) => R.economia(q, e)), regolamento: C.regolamento.map((q) => R.regolamento(q)) };
process.stdout.write(JSON.stringify(out, (k, v) => (typeof v === "number" && !Number.isFinite(v) ? null : v)));
