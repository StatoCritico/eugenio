// Aiuto per le prove delle pagine «Pompe di calore»: serie meteo sintetica deterministica e controllo dei risultati.
//   node pdc_node.js <file pdc_*.js> …   prova ogni calcolo con i valori di partenza e con i limiti dei campi; stampa JSON degli errori
const path = require("path"), SITO = path.join(__dirname, "..", "sito");
const G = require(path.join(SITO, "gruppi_ore.js")) && (globalThis.EUGENIO_GRUPPI_ORE || require(path.join(SITO, "gruppi_ore.js"))), P = require(path.join(SITO, "psicro.js")), PAG = require(path.join(SITO, "pdc_pagina.js"));
function serie(media = 14, escursione = 10, ore = 8760, inizio = Date.UTC(2025, 0, 1)) {
  const t = new Float32Array(ore), ur = new Float32Array(ore);
  for (let i = 0; i < ore; i++) { const g = i / 24, h = (i + 1) % 24; t[i] = media - escursione * Math.cos(2 * Math.PI * (g - 15) / 365.25) + 4 * Math.sin(2 * Math.PI * (h - 9) / 24) + 3 * Math.sin(g * 1.7) + 1.5 * Math.sin(g * 0.37); ur[i] = Math.max(20, Math.min(100, 72 - 14 * Math.sin(2 * Math.PI * (h - 9) / 24) + 12 * Math.cos(2 * Math.PI * g / 365.25) + 10 * Math.sin(g * 0.9))); }
  const p = P.pressione(120); return { t, ur, n: ore, inizio, passo_h: 1, p, pressione_pa: p, quota_m: 120, comune: "Prova", istat: "000000", fonte: "serie sintetica", licenza: "—", sintetica: true };
}
function contesto(...a) { const s = serie(...a), ore = G.campiOrari(s); return { serie: s, serieReale: s, ore, oreReali: ore, anni: s.n / 8760, comune: "Prova", zona: "E" }; }
function guasti(r, dove = "") {                       // NaN, undefined e testi rotti ovunque nel risultato
  const e = [], giro = (x, k) => { if (typeof x === "number") { if (Number.isNaN(x) || x === -Infinity) e.push(`${dove}${k}: ${x}`); } else if (typeof x === "string") { if (/NaN|undefined|Infinity|\[object|null/.test(x)) e.push(`${dove}${k}: «${x}»`); } else if (x === undefined) e.push(`${dove}${k}: undefined`); else if (ArrayBuffer.isView(x)) { if (k.includes("grafici")) return; for (let i = 0; i < x.length; i++) if (Number.isNaN(x[i])) { e.push(`${dove}${k}[${i}]: NaN`); break; } } else if (x && typeof x === "object") for (const [a, b] of Object.entries(x)) { if (e.length > 5) return; if (b === undefined && ["nota", "u", "dec", "grave", "errore"].includes(a)) continue; giro(b, `${k}.${a}`); } };
  if (!r || typeof r !== "object") return [`${dove}nessun risultato`]; giro(r, ""); return e;
}
function provaTutto(s, ctx) {
  const e = [], v0 = PAG.valori(s), prova = (v, nome, erroreOk) => { try { const c = (typeof s.clima === "function" ? s.clima(v) : s.clima) ? ctx : null, r = s.calcola(JSON.parse(JSON.stringify(v)), c); if (r && r.errore) { if (!erroreOk) e.push(`${nome}: errore «${r.errore}»`); } else { e.push(...guasti(r, `${nome} `)); if (r && !(r.cifre || []).length && !(r.tabelle || []).length) e.push(`${nome}: niente cifre né tabelle`); } } catch (x) { e.push(`${nome}: eccezione ${x.message} ${String(x.stack).split("\n")[1] || ""}`); } };
  const d = PAG.controlla(s, v0); if (d.length) e.push(`valori di partenza non validi: ${d.map((x) => x.testo).join(" ")}`);
  prova(v0, "partenza", false);
  for (const q of PAG.campiDi(s)) {
    if (q.tipo === "num") { for (const x of [q.min, q.max, ...(q.facoltativo ? [null, (q.min + q.max) / 2] : [])]) prova({ ...v0, [q.k]: x }, `${q.k}=${x}`, true); }
    else if (q.tipo === "scelta") for (const [x] of q.voci) { const v = { ...v0, [q.k]: x }; prova(v, `${q.k}=${x}`, true); if (q.voci.length <= 8) for (const z of PAG.campiDi(s)) if (z !== q && z.tipo === "scelta" && z.voci.length <= 6) for (const [y] of z.voci) prova({ ...v, [z.k]: y }, `${q.k}=${x},${z.k}=${y}`, true); }
    else if (q.tipo === "casella") prova({ ...v0, [q.k]: !q.val }, `${q.k}=${!q.val}`, true);
    else if (q.tipo === "righe") { prova({ ...v0, [q.k]: [] }, `${q.k} vuote`, true); prova({ ...v0, [q.k]: v0[q.k].slice(0, 1) }, `${q.k} una`, true); }
    if (e.length > 12) break;
  }
  return e;
}
const casi = { mite: () => contesto(), caldo: () => contesto(19, 7), freddo: () => contesto(7, 12) };
module.exports = { serie, contesto, guasti, provaTutto, casi, PAG };
if (require.main === module) {
  const out = {};
  for (const f of process.argv.slice(2)) for (const s of require(path.resolve(f)).strumenti || []) {
    const e = []; for (const [nome, c] of Object.entries(casi)) { if (!s.clima && nome !== "mite") continue; const x = provaTutto(s, c()); e.push(...(nome === "mite" ? x : x.filter((y) => !/^partenza: errore/.test(y))).map((y) => `[${nome}] ${y}`)); }
    out[s.id] = { n: s.n, titolo: s.titolo, clima: !!s.clima, campi: PAG.campiDi(s).map((c) => c.k), metodo: (s.metodo || []).length, fonti: (s.fonti || []).length, errori: e.slice(0, 15) };
  }
  console.log(JSON.stringify(out, null, 1));
}
