"use strict";
// Riempie il modello pubblicato come fa la pagina (xlsx_compila.js), con un caso qualunque. Uso: node riempi.js caso.json uscita.xlsx
const fs = require("fs"), path = require("path"), S = path.join(__dirname, "..", "..", "..", "fase5-sito", "sito");
const leggi = (f) => JSON.parse(fs.readFileSync(f, "utf8"));
const CAR = require(path.join(S, "car_calcolo.js")); globalThis.EUGENIO_CAR = CAR;
const M = require(path.join(S, "chp_calcolo.js")), X = require(path.join(S, "xlsx_compila.js")), ff = require(path.join(S, "lib/fflate/fflate.js"));
const cat = leggi(path.join(S, "dati/chp/campi.json")), norme = CAR.tabelle(leggi(path.join(S, "dati/chp/parametri_chp.json"))), c = leggi(process.argv[2]);
const lunga = (v, n) => Array.from({ length: n }, (_, i) => (v && typeof v[i] === "number" ? v[i] : null));
const valori = { ...c.campi, ...c.tabelle }, serie = {};
for (const s of cat.excel.campi.filter((x) => x.tipo === "oraria")) serie[s.id] = lunga(c.serie[s.id], s.righe);
const { out } = M.analizza(M.daCatalogo(cat, valori, c.serie, { modelli: M.modelliDa(leggi(path.join(S, "dati/chp/modelli.json"))) }), norme);
const byte = X.compila(ff, fs.readFileSync(path.join(S, "strumenti/CHP_autoconsumo.xlsx")), cat.excel, { valori, serie }, JSON.parse(JSON.stringify(out)), { compilato: "prova", fonti: "dati inventati" });
fs.writeFileSync(process.argv[3], byte);
