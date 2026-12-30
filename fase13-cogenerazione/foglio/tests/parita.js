"use strict";
// Calcola un caso con il motore della pagina e stampa i risultati da confrontare con il foglio. Uso: node parita.js caso.json
const fs = require("fs"), path = require("path"), S = path.join(__dirname, "..", "..", "..", "fase5-sito", "sito");
const leggi = (f) => JSON.parse(fs.readFileSync(f, "utf8"));
const CAR = require(path.join(S, "car_calcolo.js")); globalThis.EUGENIO_CAR = CAR;
const M = require(path.join(S, "chp_calcolo.js"));
const cat = leggi(path.join(S, "dati/chp/campi.json")), norme = CAR.tabelle(leggi(path.join(S, "dati/chp/parametri_chp.json"))), c = leggi(process.argv[2]);
const modelli = M.modelliDa(leggi(path.join(S, "dati/chp/modelli.json")));
const ing = M.daCatalogo(cat, { ...c.campi, ...c.tabelle }, c.serie, { modelli });
for (const r of c.modelli || []) if (r && r[0]) { const m = { kWe: r[1], el: r.slice(2, 5), th: r.slice(5, 8), xmin: r[8], eurkwe: r[9], manut: r[10], orerev: r[11] }; ing.DB[r[0]] = m; if (r[0] === ing.ModelloScelto) ing.Mod = m; }
const { p, out: o } = M.analizza(ing, norme), r = {};
for (const k of ("TotCaricoEl TotCaricoTh TotEel TotPth TotUtile TotComb TotDissip TotAuto TotImm TotPrel TotCaldaie TotOre TotAvvii TotGasCHP OreEq EtaGlob E_CHP F_CHP RefE RefH PES RISP Kcoef CB CAR C_Pre C_Post Risparmio S_el S_gas S_om S_tee "
  + "InvTot LCOE SparkSpread TepRisparmiati CO2Risparmiata PBatt PBsempl InvSuRisp RispDomestico RispAltraIVA CO2pareggio MaxCaldaie GasPost CO2spec").split(" ")) r[k] = o[k];
["", "_2", "_3", "_4"].forEach((s, i) => { r[`VAN${s}`] = o.VAN_scenari[i]; r[`TIR${s}`] = o.TIR_scenari[i]; });
const I = o.indicatori; Object.assign(r, { MIRR_base: I.MIRR, IndiceProfitto: I.IndiceProfitto, BeneficiCosti: I.BeneficiCosti, RenditaAnnua: I.RenditaAnnua, ROI_base: I.ROI, TIRprima: I.TIRprimaDebito });
if (I.LLCR !== null) r.LLCR_base = I.LLCR;
r.ForbiceRisparmio = o.forbice.funzionamentoFisso.risparmio; r.ForbiceVAN = o.forbice.funzionamentoFisso.VAN;
o.scenariFermo.forEach((x, i) => { r[`FermoRisp_${i + 1}`] = x.risparmio; r[`FermoVAN_${i + 1}`] = x.VAN; r[`FermoPB_${i + 1}`] = x.PBatt; });
r.CO2conTermo = o.CO2termo; r.PrezzoCesUso = p.PrezzoCesF; r.PGcaldUso = p.PGcald;
r.SensRisparmio = o.sensibilita.risparmio; r.SensVAN = o.sensibilita.VAN;
for (const [q, s] of [["targa", o.targa], ["prudente", o.prudente]]) for (const k of ["OreEq", "TotEel", "TotUtile", "TotDissip", "EtaGlob", "PES", "CAR", "CB", "Risparmio", "VAN", "TIR"]) r[`${k}_${q === "targa" ? "targa" : "prud"}`] = ["TotEel", "TotUtile", "TotDissip"].includes(k) ? s[k] / 1000 : s[k];
r.accese = M.PRUDENZA.filter((x) => ing[x.campo] === "Sì").length;
console.log(JSON.stringify(r));
