"use strict";
// Clima per il trattamento aria (30/12/2026), parte comune SENZA DOM delle pagine aria: giornata tipo di progetto, tabella
// BIN, plausibilità di una coppia T/UR, brina sulla batteria esterna di una pompa di calore, anno tipo.
// Gemello Python: fase14-trattamento-aria/aria/clima.py (prove di parità in tests/test_clima.py).
// Vuole psicro.js e gruppi_ore.js. «serie» è quella di scelta_aria.js: { t, ur (Float32Array), p, inizio (ms UTC), n, … }.
//   giornataTipo(serie, "estate"|"inverno", livello, { giorni: 15, indici }) → { t, x, ur, h: [24], giorniUsati, … }
//   bin(serie, indici|null, { passo: 1, fasce: [[0,4],…] }) → [{ da, a, mese, fascia, ore, t, ur, x (kg/kg), h }]
//   leggiFasce("0-4, 4-8, …") → { fasce, errore, avviso }
//   plausibile(serie, t, ur) → { ok, urMin, urMax, urTipica, ore, fuori }; avvisoPlausibile(serie, t, ur) → testo o ""
//   brinaEsterna(serie, indici|null, { tMin: -5, tMax: 5, urMin: 90 }) → { ore, oreValide, mesi: [12], indici }
//   annoTipo(istat) → Promise della serie dell'anno tipo (scaricata da scelta_aria.js), con annoTipo: true
(function (radice) {
  const nodo = typeof require === "function";
  const P = radice.EUGENIO_PSICRO || (nodo ? require("./psicro.js") : null);
  const G = radice.EUGENIO_GRUPPI_ORE || (nodo ? require("./gruppi_ore.js") : null);
  const FASCE = [[0, 4], [4, 8], [8, 12], [12, 16], [16, 20], [20, 24]];
  const BRINA = { tMin: -5, tMax: 5, urMin: 90 };
  const GIORNI = 15, GIORNI_MINIMI = 5, SCARTO_MAX = 1;       // giornata tipo: quanti giorni, e quanto lontani dal livello (K)
  const ORE_MINIME = 30;                                       // sotto, plausibile() non giudica
  const valida = (v) => v === v;

  function oreValide(serie, V, indici) {
    const n = indici ? indici.length : serie.t.length, out = new Uint32Array(n);
    let k = 0;
    for (let j = 0; j < n; j++) { const i = indici ? indici[j] : j; if (valida(V.x[i])) out[k++] = i; }
    return out.subarray(0, k);
  }

  // Giornata tipo: la T di progetto è il percentile delle ore (stesso metodo di condizioniProgetto: estate 1 = superata
  // nell'1 % delle ore, inverno 99 = superata nel 99 %). Tra i giorni reali con tutte le 24 ore locali si prendono quelli
  // con la massima (d'inverno la minima) più vicina a quella T: al più «giorni», entro 1 K, comunque almeno 5; poi la media
  // di T e di x ora per ora. UR e h sono quelle della coppia media T, x. Con «indici» contano le ore e i giorni del gruppo.
  function giornataTipo(serie, stagione, livello, opz = {}) {
    const inverno = stagione === "inverno", V = P.vettori(serie.t, serie.ur, serie.p), C = G.campiOrari(serie);
    const lv = Number.isFinite(livello) ? livello : inverno ? 99 : 1;
    const scelte = oreValide(serie, V, opz.indici || null);
    if (scelte.length < 24) return null;
    const ord = new Float32Array(scelte.length);
    for (let k = 0; k < ord.length; k++) ord[k] = serie.t[scelte[k]];
    const tProgetto = P.quantile(ord.sort(), 1 - lv / 100);
    const nelGruppo = opz.indici ? new Uint8Array(serie.t.length) : null;
    if (nelGruppo) for (const i of scelte) nelGruppo[i] = 1;
    // giorni locali completi (le due giornate del cambio d'ora hanno 23 o 25 ore e si saltano)
    const candidati = [], n = serie.t.length;
    for (let i = 0; i < n;) {
      const g0 = i, giorno = C.mmgg[i], anno = C.anno[i];
      let ok = true, dentro = !nelGruppo, estremo = inverno ? Infinity : -Infinity;
      while (i < n && C.mmgg[i] === giorno && C.anno[i] === anno) {
        const t = serie.t[i];
        if (!valida(V.x[i]) || C.ora[i] !== i - g0) ok = false;
        if (inverno ? t < estremo : t > estremo) estremo = t;
        if (nelGruppo && nelGruppo[i]) dentro = true;
        i++;
      }
      if (ok && dentro && i - g0 === 24) candidati.push({ i: g0, d: Math.abs(estremo - tProgetto) });
    }
    if (!candidati.length) return null;
    candidati.sort((a, b) => a.d - b.d || a.i - b.i);
    const massimo = Math.max(1, Math.round(opz.giorni || GIORNI));
    const usati = candidati.filter((c, k) => k < massimo && (c.d <= SCARTO_MAX || k < GIORNI_MINIMI));
    const t = new Array(24).fill(0), x = new Array(24).fill(0), ur = [], h = [];
    for (const c of usati) for (let o = 0; o < 24; o++) { t[o] += serie.t[c.i + o] / usati.length; x[o] += V.x[c.i + o] / usati.length; }
    for (let o = 0; o < 24; o++) {
      ur.push(Math.min(100, 100 * P.pwDaX(x[o], serie.p) / P.psat(t[o])));
      h.push(P.entalpia(t[o], x[o]));
    }
    const picco = (v) => v.reduce((m, q, k) => ((inverno ? q < v[m] : q > v[m]) ? k : m), 0);
    const due = (v) => String(v).padStart(2, "0");
    return { stagione: inverno ? "inverno" : "estate", livello: lv, tProgetto, t, x, ur, h, giorniUsati: usati.length,
      giorni: usati.map((c) => c.i).sort((a, b) => a - b).map((i) => `${C.anno[i]}-${due(C.mese[i])}-${due(C.giorno[i])}`),
      scartoMax: usati[usati.length - 1].d, oraPiccoT: picco(t), oraPiccoH: picco(h) };
  }

  // «0-4, 4-8» → fasce [da, a) in ore locali; una fascia può passare la mezzanotte (22-6). Le ore in due fasce sono un errore
  function leggiFasce(testo) {
    const fasce = [], viste = new Uint8Array(24);
    const pezzi = String(testo || "").split(/[,;\n]+/).map((s) => s.trim()).filter(Boolean);
    if (!pezzi.length) return { fasce, errore: "Scrivi almeno una fascia, per esempio 0-4, 4-8.", avviso: "" };
    for (const s of pezzi) {
      const m = /^(\d{1,2})(?::00)?\s*[-–—]\s*(\d{1,2})(?::00)?$/.exec(s);
      if (!m || +m[1] > 23 || +m[2] > 24 || +m[1] === +m[2]) return { fasce: [], errore: `Fascia «${s}» non valida: scrivi ora di inizio e di fine, per esempio 8-12.`, avviso: "" };
      const f = [+m[1], +m[2]];
      for (let o = 0; o < 24; o++) if (nellaFascia(o, f) && viste[o]++) return { fasce: [], errore: `L'ora ${o} sta in due fasce: le fasce non si devono sovrapporre.`, avviso: "" };
      fasce.push(f);
    }
    const fuori = 24 - viste.reduce((a, b) => a + b, 0);
    return { fasce, errore: "", avviso: fuori ? `${fuori} ${fuori === 1 ? "ora del giorno resta fuori" : "ore del giorno restano fuori"} dalle fasce: non ${fuori === 1 ? "entra" : "entrano"} nella tabella.` : "" };
  }
  const nellaFascia = (o, [da, a]) => (da < a ? o >= da && o < a : o >= da || o < a);

  // BIN: classi di T [da, a) di «passo» K × mese × fascia oraria (ora locale), solo le righe con ore; medie coincidenti
  function bin(serie, indici, opz = {}) {
    const passo = opz.passo > 0 ? opz.passo : 1, fasce = opz.fasce && opz.fasce.length ? opz.fasce : FASCE, nf = fasce.length;
    const V = P.vettori(serie.t, serie.ur, serie.p), C = G.campiOrari(serie);
    const diOra = Array.from({ length: 24 }, (_, o) => fasce.findIndex((f) => nellaFascia(o, f)));
    const righe = new Map();
    for (const i of oreValide(serie, V, indici || null)) {
      const f = diOra[C.ora[i]];
      if (f < 0) continue;
      const c = Math.floor(serie.t[i] / passo), k = ((c + 1000) * 13 + C.mese[i]) * nf + f;
      let r = righe.get(k);
      if (!r) righe.set(k, r = { k, c, mese: C.mese[i], fascia: f, ore: 0, t: 0, ur: 0, x: 0, h: 0 });
      r.ore++; r.t += serie.t[i]; r.ur += serie.ur[i]; r.x += V.x[i]; r.h += V.h[i];
    }
    return [...righe.values()].sort((a, b) => a.k - b.k).map((r) => ({ da: r.c * passo, a: (r.c + 1) * passo, mese: r.mese, fascia: r.fascia,
      ore: r.ore, t: r.t / r.ore, ur: r.ur / r.ore, x: r.x / r.ore, h: r.h / r.ore }));
  }
  // somma righe di bin() con la stessa chiave (per esempio r => `${r.da}|${r.fascia}`), medie pesate sulle ore
  function raccogli(righe, chiave) {
    const m = new Map();
    for (const r of righe) {
      const k = chiave(r);
      let q = m.get(k);
      if (!q) m.set(k, q = { da: r.da, a: r.a, mese: r.mese, fascia: r.fascia, ore: 0, t: 0, ur: 0, x: 0, h: 0 });
      q.ore += r.ore;
      for (const v of ["t", "ur", "x", "h"]) q[v] += r[v] * r.ore;
    }
    for (const q of m.values()) for (const v of ["t", "ur", "x", "h"]) q[v] /= q.ore;
    return m;
  }

  // La coppia T/UR si trova nelle ore reali? Campo di UR fra 0,5 % e 99,5 % delle ore entro ±1 °C dalla T; UR tipica = media.
  // ok: null se le ore sono meno di 30 (fuori: true se la T sta anche oltre gli estremi della serie)
  function plausibile(serie, t, ur) {
    const v = [];
    let min = Infinity, max = -Infinity;
    for (let i = 0; i < serie.t.length; i++) {
      const T = serie.t[i], U = serie.ur[i];
      if (!valida(T) || !valida(U)) continue;
      if (T < min) min = T;
      if (T > max) max = T;
      if (Math.abs(T - t) <= 1 + 1e-6) v.push(U);
    }
    const ore = v.length, fuori = t < min || t > max;
    if (ore < ORE_MINIME) return { ok: null, urMin: NaN, urMax: NaN, urTipica: NaN, ore, fuori };
    const o = Float32Array.from(v).sort(), urMin = P.quantile(o, 0.005), urMax = P.quantile(o, 0.995);
    return { ok: ur >= urMin && ur <= urMax, urMin, urMax, urTipica: v.reduce((a, b) => a + b, 0) / ore, ore, fuori };
  }
  const it = (v, d = 0) => { const s = Math.abs(v).toFixed(d).replace(".", ","); return (v < 0 && Number(Math.abs(v).toFixed(d)) ? "−" : "") + s; };
  // frase pronta per le pagine («» se la coppia va bene o mancano i dati). È un avviso: non deve fermare il calcolo
  function avvisoPlausibile(serie, t, ur) {
    if (!serie || !Number.isFinite(t) || !Number.isFinite(ur)) return "";
    const r = plausibile(serie, t, ur), T = it(t, t % 1 ? 1 : 0), dove = serie.comune ? ` di ${serie.comune}` : "";
    if (r.ok === null) return r.fuori ? `Condizione irreale: nella serie${dove} non c'è nessuna ora a ${T} °C. Il calcolo va avanti lo stesso.`
      : `Condizione rara: nella serie${dove} ci sono solo ${r.ore} ore vicino a ${T} °C, troppo poche per dire se l'umidità è realistica.`;
    if (r.ok) return "";
    return `Condizione irreale: a ${T} °C, nelle ore vere${dove}, l'umidità relativa sta fra ${it(r.urMin)} e ${it(r.urMax)} % (in media ${it(r.urTipica)} %), non al ${it(ur, ur % 1 ? 1 : 0)} %. Il calcolo va avanti lo stesso.`;
  }

  // Ore in cui la batteria esterna di una pompa di calore rischia la brina: tMin ≤ T ≤ tMax e UR ≥ urMin (indicatore)
  function brinaEsterna(serie, indici, opz = {}) {
    const z = { ...BRINA, ...opz }, V = P.vettori(serie.t, serie.ur, serie.p), C = G.campiOrari(serie);
    const valide = oreValide(serie, V, indici || null), mesi = new Array(12).fill(0), si = new Uint32Array(valide.length);
    let ore = 0;
    for (const i of valide) {
      if (serie.t[i] < z.tMin || serie.t[i] > z.tMax || serie.ur[i] < z.urMin) continue;
      si[ore++] = i; mesi[C.mese[i] - 1]++;
    }
    return { ...z, ore, oreValide: valide.length, mesi, indici: si.slice(0, ore) };
  }

  function annoTipo(istat) {
    const S = radice.EUGENIO_SCELTA_ARIA;
    return S && S.annoTipo ? S.annoTipo(istat) : Promise.reject(new Error("Anno tipo non disponibile in questa pagina."));
  }

  const API = { FASCE, BRINA, GIORNI, ORE_MINIME, giornataTipo, leggiFasce, nellaFascia, bin, raccogli, plausibile, avvisoPlausibile, brinaEsterna, annoTipo };
  radice.EUGENIO_CLIMA_ARIA = API;
  if (typeof module !== "undefined" && module.exports) module.exports = API;
})(typeof self !== "undefined" ? self : globalThis);
