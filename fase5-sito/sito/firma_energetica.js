"use strict";
// Firma energetica con la temperatura esterna, a periodo scelto (ora, giorno, settimana, mese). Calcolo SENZA DOM:
// lo usano edificio_firma.js (pagina «Consumi, firma energetica e priorità») e le prove in node.
// Gemello Python: fase14-trattamento-aria/aria/firma.py (stesse funzioni, stessi nomi, stessi numeri).
// La firma mensile contro i gradi giorno resta in edifici_calcoli.js (firma) e non cambia.
//
// Unità: consumi nell'unità del vettore (kWh o Smc), potenze medie in unità all'ora (kW o Smc/h), T in °C, istanti in ms UTC.
//
//  serieOraria(righe, passo)            righe di EUGENIO_CURVE.leggiRighe → { inizio, n, v (NaN = manca), … e i conteggi dei difetti }
//  allineaMeteo(serie, { inizio, t })   T dell'ora in cui comincia ogni valore (NaN dove manca)
//  coerenza(serie, t, { bollette, … })  controlli dei dati: [{ id, esito, dati, ore, escludibile }]
//  periodi(serie, t, opz)               un punto per periodo: potenza media e T media sulle stesse ore
//  adatta(punti, { modello, th, tc })   modelli a 1, 2 o 3 tratti ai minimi quadrati, scelta automatica, intervalli al 95 %
//  lontani(punti, F)                    punti lontani dalla firma (segnati, mai tolti qui)
//  confronta(coppie)                    consumo atteso dal riferimento contro reale nel periodo in esame, con l'incertezza
//  consumoNormale(coppie)               consumo di un anno con il clima di più anni, con l'incertezza
//  durata(v, soglia)                    curva di durata e ore sopra una soglia
//
// Modelli (y = potenza media del periodo, T = temperatura esterna media):
//   costante  y = b                     retta   y = b + s·T                   (un tratto)
//   risc      y = b + sh·max(0, Th − T)      raffr   y = b + sc·max(0, T − Tc)       (due tratti)
//   entrambi  y = b + sh·max(0, Th − T) + sc·max(0, T − Tc), Th ≤ Tc                 (tre tratti)
// Le T di cambio si cercano a griglia (0,1 °C, poi 0,01 °C) con i minimi quadrati esatti a ogni passo; le pendenze di risc,
// raffr ed entrambi sono positive. Scelta automatica: BIC con il numero efficace di punti, ridotto per la correlazione ρ dei
// residui fra periodi vicini (AR(1)); la stessa correlazione allarga gli errori standard.
(function (radice) {
  const ORA = 3600000, GIORNO = 86400000;
  const MODELLI = ["costante", "retta", "risc", "raffr", "entrambi"];
  const MINIMI = { costante: 3, retta: 4, risc: 6, raffr: 6, entrambi: 9 };      // punti necessari
  const fin = Number.isFinite;

  // ------------------------------------------------------------------ calendario italiano
  const ultimaDomenica = (a, m0) => { const d = new Date(Date.UTC(a, m0 + 1, 0)); return d.getUTCDate() - d.getUTCDay(); };
  const cambi = new Map();
  const cambiDi = (a) => { if (!cambi.has(a)) cambi.set(a, [Date.UTC(a, 2, ultimaDomenica(a, 2), 1), Date.UTC(a, 9, ultimaDomenica(a, 9), 1)]); return cambi.get(a); };
  const scarto = (ms) => { const c = cambiDi(new Date(ms).getUTCFullYear()); return ms >= c[0] && ms < c[1] ? 2 : 1; };
  // ora civile → istante; null se non esiste (marzo); l'ora doppia di ottobre è la prima, o la seconda se `seconda`
  function daCivile(a, mese, g, min, seconda = false) {
    const w = Date.UTC(a, mese - 1, g, 0, min), u2 = w - 2 * ORA, u1 = w - ORA, e2 = scarto(u2) === 2, e1 = scarto(u1) === 1;
    return e1 && e2 ? (seconda ? u1 : u2) : e2 ? u2 : e1 ? u1 : null;
  }
  const doppia = (a, mese, g, min) => { const w = Date.UTC(a, mese - 1, g, 0, min); return scarto(w - 2 * ORA) === 2 && scarto(w - ORA) === 1; };
  function pasqua(a) {
    const b = a % 19, c = Math.floor(a / 100), d = a % 100, e = c >> 2, f = c % 4, g = Math.floor((8 * c + 13) / 25), j = (19 * b + c - e - g + 15) % 30;
    const l = (32 + 2 * f + 2 * (d >> 2) - j - (d % 4)) % 7, q = Math.floor((b + 11 * j + 22 * l) / 451), m = j + l - 7 * q + 114;
    return Date.UTC(a, Math.floor(m / 31) - 1, (m % 31) + 1) / GIORNO;
  }
  const FISSE = ["1-1", "1-6", "4-25", "5-1", "6-2", "8-15", "11-1", "12-8", "12-25", "12-26"];
  const pasque = new Map();
  // d = giorni dal 1/1/1970; domeniche e feste nazionali (4 ottobre dal 2026)
  function festivo(d) {
    if ((d + 4) % 7 === 0) return true;
    const x = new Date(d * GIORNO), a = x.getUTCFullYear(), k = `${x.getUTCMonth() + 1}-${x.getUTCDate()}`;
    if (!pasque.has(a)) pasque.set(a, pasqua(a));
    return FISSE.includes(k) || d === pasque.get(a) + 1 || (a >= 2026 && k === "10-4");
  }
  const sabato = (d) => (d + 4) % 7 === 6;
  const giornoLocale = (ms) => Math.floor((ms + scarto(ms) * ORA) / GIORNO);
  const oraLocale = (ms) => Math.floor((ms + scarto(ms) * ORA) / ORA) % 24;

  // ------------------------------------------------------------------ dalle righe del file alle ore
  function serieOraria(righe, passo) {
    const per = 60 / passo, visti = new Map(), out = { passo, doppi: 0, diversi: [], negativi: [], inesistenti: 0, sdoppiate: 0, parziali: 0, senza_valore: 0 };
    // giorni di ottobre scritti con 25 ore di fila (ora 25): valgono le ore dall'inizio del giorno
    const lunghi = new Set();
    for (const x of righe) if (x.ms === undefined && x.piega && x.min >= 1380) lunghi.add(Date.UTC(x.a, x.mese - 1, x.g));
    const singole = new Map();                          // ora doppia di ottobre scritta una volta sola: a → istante
    for (const x of righe) {
      let ms = x.ms, due = false;
      if (ms === undefined) {
        const g0 = Date.UTC(x.a, x.mese - 1, x.g);
        if (lunghi.has(g0)) ms = g0 - 2 * ORA + (x.piega ? 1440 : x.min) * 60000;
        else {
          ms = daCivile(x.a, x.mese, x.g, x.min, !!x.piega);
          if (ms === null) { if (x.kwh) out.inesistenti++; continue; }
          due = doppia(x.a, x.mese, x.g, x.min);
        }
      }
      let y = visti.get(ms);
      if (y && due && !x.piega) { ms += ORA; y = visti.get(ms); singole.delete(ms - ORA); }       // seconda volta: ora solare
      else if (due) { if (x.piega) singole.delete(ms - ORA); else singole.set(ms, true); }
      const k = x.kwh === null || x.kwh === undefined || !fin(x.kwh) ? NaN : x.kwh;
      if (!y) { visti.set(ms, { k }); continue; }
      const c = cambiDi(new Date(ms).getUTCFullYear())[1], ottobre = x.ms === undefined && giornoLocale(ms) === giornoLocale(c);
      if (ottobre && !due && (!k || !y.k)) { y.k = (y.k || 0) + (k || 0); continue; }               // due righe per il giorno del cambio
      out.doppi++;
      if (fin(k) && fin(y.k) && Math.abs(k - y.k) > 1e-9) out.diversi.push(Math.floor(ms / ORA));
      if (fin(k)) y.k = k;
    }
    if (!visti.size) return null;
    let min = Infinity, max = -Infinity;
    for (const ms of visti.keys()) { if (ms < min) min = ms; if (ms > max) max = ms; }
    const h0 = Math.floor(min / ORA), n = Math.floor(max / ORA) - h0 + 1, somma = new Float64Array(n), conta = new Uint8Array(n);
    for (const [ms, y] of visti) { const i = Math.floor(ms / ORA) - h0; if (fin(y.k)) { somma[i] += y.k; conta[i]++; if (y.k < 0 && out.negativi[out.negativi.length - 1] !== i) out.negativi.push(i); } else out.senza_valore++; }
    const v = new Float64Array(n).fill(NaN);
    for (let i = 0; i < n; i++) if (conta[i] >= per) v[i] = somma[i]; else if (conta[i]) out.parziali++;
    // una sola ora 02-03 a ottobre: se vale circa il doppio delle vicine è la somma delle due
    for (const a of new Set([...singole.keys()].map((ms) => Math.floor(ms / ORA) - h0))) {
      const p = v[a - 1], d = v[a + 2];
      if (a + 1 < n && !fin(v[a + 1]) && fin(v[a]) && v[a] > 0 && v[a] >= 1.5 * Math.max(fin(p) ? p : 0, fin(d) ? d : 0)) { v[a] /= 2; v[a + 1] = v[a]; out.sdoppiate++; }
    }
    out.negativi = [...new Set(out.negativi)].sort((a, b) => a - b);
    out.diversi = [...new Set(out.diversi)].map((h) => h - h0).sort((a, b) => a - b);
    return { inizio: h0 * ORA, n, v, ...out, conOra: righe.some((x) => x.ms !== undefined) };
  }
  function allineaMeteo(s, m) {
    const t = new Float64Array(s.n).fill(NaN), d = Math.round((s.inizio - m.inizio) / ORA);
    for (let i = 0; i < s.n; i++) { const j = i + d; if (j >= 0 && j < m.t.length && m.t[j] !== null && fin(m.t[j])) t[i] = m.t[j]; }
    return t;
  }

  // ------------------------------------------------------------------ statistica di base
  // quantile lineare di un vettore ordinato
  function quantile(o, q) { const p = q * (o.length - 1), i = Math.floor(p); return i + 1 < o.length ? o[i] + (p - i) * (o[i + 1] - o[i]) : o[i]; }
  const ordina = (a) => Float64Array.from(a).sort();
  function lnGamma(x) {
    const c = [76.18009172947146, -86.50532032941677, 24.01409824083091, -1.231739572450155, 0.1208650973866179e-2, -0.5395239384953e-5];
    let y = x, s = 1.000000000190015; const t = x + 5.5 - (x + 0.5) * Math.log(x + 5.5);
    for (const k of c) s += k / ++y;
    return -t + Math.log(2.5066282746310005 * s / x);
  }
  function betaInc(a, b, x) {                              // beta incompleta regolarizzata (frazione continua)
    if (x <= 0) return 0; if (x >= 1) return 1;
    const f = Math.exp(lnGamma(a + b) - lnGamma(a) - lnGamma(b) + a * Math.log(x) + b * Math.log(1 - x));
    const cf = (a, b, x) => {
      let c = 1, d = 1 - (a + b) * x / (a + 1); d = 1 / (Math.abs(d) < 1e-300 ? 1e-300 : d); let h = d;
      for (let m = 1; m <= 500; m++) {
        for (const n of [m * (b - m) * x / ((a + 2 * m - 1) * (a + 2 * m)), -(a + m) * (a + b + m) * x / ((a + 2 * m) * (a + 2 * m + 1))]) {
          d = 1 + n * d; d = 1 / (Math.abs(d) < 1e-300 ? 1e-300 : d); c = 1 + n / c; if (Math.abs(c) < 1e-300) c = 1e-300; h *= d * c;
          if (n < 0 && Math.abs(d * c - 1) < 1e-14) return h;
        }
      }
      return h;
    };
    return x < (a + 1) / (a + b + 2) ? f * cf(a, b, x) / a : 1 - f * cf(b, a, 1 - x) / b;
  }
  // t di Student: valore con probabilità 95 % fra −t e +t
  function t95(gl) {
    let a = 1.9, b = 13;
    for (let i = 0; i < 60; i++) { const m = (a + b) / 2; if (betaInc(gl / 2, 0.5, gl / (gl + m * m)) > 0.05) a = m; else b = m; }
    return (a + b) / 2;
  }
  function inversa(M) {
    const n = M.length, A = M.map((r, i) => [...r, ...r.map((_, j) => (i === j ? 1 : 0))]);
    for (let i = 0; i < n; i++) {
      let p = i; for (let k = i + 1; k < n; k++) if (Math.abs(A[k][i]) > Math.abs(A[p][i])) p = k;
      if (Math.abs(A[p][i]) < 1e-12) return null;
      [A[i], A[p]] = [A[p], A[i]];
      const d = A[i][i]; for (let j = 0; j < 2 * n; j++) A[i][j] /= d;
      for (let k = 0; k < n; k++) if (k !== i) { const f = A[k][i]; if (f) for (let j = 0; j < 2 * n; j++) A[k][j] -= f * A[i][j]; }
    }
    return A.map((r) => r.slice(n));
  }

  // ------------------------------------------------------------------ controlli dei dati
  // esito: "ok" | "attenzione" | "non_verificabile"; ore = posizioni nella serie da escludere se l'utente lo chiede
  function serieConsecutive(n, vero, minimo) {
    const out = []; let da = -1;
    for (let i = 0; i <= n; i++) { const x = i < n && vero(i); if (x && da < 0) da = i; if (!x && da >= 0) { if (i - da >= minimo) out.push([da, i - 1]); da = -1; } }
    return out;
  }
  const espandi = (tratti) => tratti.flatMap(([a, b]) => Array.from({ length: b - a + 1 }, (_, k) => a + k));

  // salti di livello stabili: due settimane prima e dopo, quantili 10, 50 e 90 % delle ore tutti nello stesso rapporto 4 o 1.000.
  // Un cambio di unità non tocca la forma della giornata: anche le 24 ore, una per una, devono cambiare di quel rapporto (31/12/2026: un ospedale che
  // a Natale spegne i carichi del giorno aveva i tre quantili a un quarto, ma ore da un sesto a tre quarti)
  function salti(s) {
    const { v, n } = s, D0 = giornoLocale(s.inizio), nd = giornoLocale(s.inizio + (n - 1) * ORA) - D0 + 1, giorni = Array.from({ length: nd }, () => []), ore = Array.from({ length: nd }, () => []), prima = new Array(nd).fill(-1);
    for (let i = 0; i < n; i++) { const d = giornoLocale(s.inizio + i * ORA) - D0; if (prima[d] < 0) prima[d] = i; if (fin(v[i])) { giorni[d].push(v[i]); ore[d].push(oraLocale(s.inizio + i * ORA)); } }
    const quant = (a, b) => { const x = []; for (let d = a; d < b; d++) for (const y of giorni[d]) x.push(y); if (x.length < 120) return null; const o = ordina(x); return [0.1, 0.5, 0.9].map((q) => quantile(o, q)); };
    const mediane = (a, b) => { const x = Array.from({ length: 24 }, () => []); for (let d = a; d < b; d++) giorni[d].forEach((y, k) => x[ore[d][k]].push(y)); return x.map((o) => (o.length ? quantile(ordina(o), 0.5) : 0)); };
    const stessaForma = (d, f) => {
      const A = mediane(Math.max(0, d - 14), d), B = mediane(d, Math.min(nd, d + 14)), e = [];
      for (let h = 0; h < 24; h++) if (A[h] > 0 && B[h] > 0) e.push(Math.abs(Math.log(B[h] / A[h] / f)));
      return e.length < 6 || quantile(ordina(e), 0.5) < 0.2;
    };
    const prova = (d) => {
      if (d < 7 || nd - d < 7) return null;
      const A = quant(Math.max(0, d - 14), d), B = quant(d, Math.min(nd, d + 14)); if (!A || !B) return null;
      const r = [0, 1, 2].filter((k) => A[k] > 0 && B[k] > 0).map((k) => Math.log(B[k] / A[k])); if (r.length < 2) return null;
      for (const [f, tol] of [[4, 0.12], [0.25, 0.12], [1000, 0.25], [0.001, 0.25]]) { const e = r.map((x) => Math.abs(x - Math.log(f))); if (Math.max(...e) < tol) return !stessaForma(d, f) ? null : { f, e: e.reduce((a, b) => a + b, 0) }; }
      return null;
    };
    const out = [];
    for (let d = 7; d <= nd - 7; d++) {
      let m = prova(d); if (!m) continue;
      let dove = d; for (let k = d + 1; k < d + 14; k++) { const x = prova(k); if (x && x.f === m.f && x.e < m.e) { m = x; dove = k; } }
      out.push({ i: prima[dove], fattore: m.f }); d = dove + 13;
    }
    return out;
  }
  // sfasamento del profilo medio dei giorni feriali ai cambi d'ora: di quante ore si sposta, in ora italiana
  function spostamenti(s, salta) {
    const { v, n } = s, fine = s.inizio + n * ORA, out = [];
    const profilo = (da, a) => {
      const S = new Float64Array(24), C = new Float64Array(24);
      for (let ms = Math.max(da, s.inizio); ms < Math.min(a, fine); ms += ORA) { const i = Math.round((ms - s.inizio) / ORA), d = giornoLocale(ms); if (!fin(v[i]) || salta.has(i) || festivo(d) || sabato(d)) continue; const h = oraLocale(ms); S[h] += v[i]; C[h]++; }
      if (C.some((c) => c < 8)) return null;
      const m = Array.from(S, (x, h) => x / C[h]), d = m.map((x, h) => x - m[(h + 23) % 24]), q = Math.sqrt(d.reduce((a, x) => a + x * x, 0));
      return q > 1e-9 * Math.max(...m.map(Math.abs)) ? d.map((x) => x / q) : null;        // differenze fra ore vicine: contano gli orari, non il livello
    };
    for (let a = new Date(s.inizio).getUTCFullYear(); a <= new Date(fine).getUTCFullYear(); a++) cambiDi(a).forEach((c, k) => {
      const P = profilo(c - 28 * GIORNO, c), Q = profilo(c, c + 28 * GIORNO); if (!P || !Q) return;
      const r = [-2, -1, 0, 1, 2].map((l) => P.reduce((x, p, h) => x + p * Q[(h + l + 24) % 24], 0));
      let m = 2; r.forEach((x, j) => { if (x > r[m] + 1e-12) m = j; });
      const netto = m !== 2 && r[m] > 0.85 && r[m] - r[2] > 0.1;
      out.push({ anno: a, quando: k ? "ottobre" : "marzo", ore: netto ? m - 2 : 0, r0: r[2], r: r[m] });
    });
    return out;
  }

  function coerenza(s, t, opz = {}) {
    const { v, n } = s, out = [], minZeri = opz.zeri || 24, minFermi = opz.fermi || 48;
    const metti = (id, esito, dati, ore = []) => out.push({ id, esito, dati, ore, escludibile: ore.length > 0 });
    const valide = v.reduce((c, x) => c + fin(x), 0), sis = (ok) => (ok ? "ok" : "attenzione");
    const buchi = serieConsecutive(n, (i) => !fin(v[i]), 1);
    metti("mancanti", sis(!buchi.length), { ore: n - valide, tratti: buchi.length, massimo: buchi.reduce((m, [a, b]) => Math.max(m, b - a + 1), 0), parziali: s.parziali, valide, elenco: [...buchi].sort((x, y) => (y[1] - y[0]) - (x[1] - x[0]) || x[0] - y[0]).slice(0, 5) });
    metti("doppioni", sis(!s.doppi && !s.inesistenti), { doppi: s.doppi, diversi: s.diversi.length, sdoppiate: s.sdoppiate, inesistenti: s.inesistenti }, s.diversi);
    metti("negativi", sis(!s.negativi.length), { ore: s.negativi.length }, s.negativi);
    const zeri = serieConsecutive(n, (i) => Math.abs(v[i]) < 1e-9, minZeri), oz = espandi(zeri);
    metti("zeri", sis(!zeri.length), { ore: oz.length, tratti: zeri.length, minimo: minZeri, massimo: zeri.reduce((m, [a, b]) => Math.max(m, b - a + 1), 0), elenco: [...zeri].sort((x, y) => (y[1] - y[0]) - (x[1] - x[0]) || x[0] - y[0]).slice(0, 5) }, oz);
    const fermi = []; let da = 0;
    for (let i = 1; i <= n; i++) if (i === n || !(v[i] === v[da])) { if (i - da >= minFermi && fin(v[da]) && Math.abs(v[da]) >= 1e-9) fermi.push([da, i - 1]); da = i; }
    metti("fermi", sis(!fermi.length), { ore: espandi(fermi).length, tratti: fermi.length, minimo: minFermi, elenco: fermi.slice(0, 5) }, espandi(fermi));
    // unità
    const J = salti(s), livelli = [[0, 1]];
    for (const x of J) livelli.push([x.i, livelli[livelli.length - 1][1] * x.fattore]);
    const conta = new Map(), tratto = livelli.map(([i, f], k) => { const b = k + 1 < livelli.length ? livelli[k + 1][0] : n; conta.set(f, (conta.get(f) || 0) + b - i); return [i, b - 1, f]; });
    const buono = [...conta].reduce((m, x) => (x[1] > m[1] ? x : m))[0], fuori = J.length ? espandi(tratto.filter((x) => x[2] !== buono).map(([a, b]) => [a, b])).filter((i) => fin(v[i])) : [];
    metti("unita", sis(!J.length), { salti: J }, fuori);
    // valori anomali: sopra il 99° percentile di più di tre volte la distanza fra 99° percentile e mediana (tratti con altra unità a parte)
    const f = new Set(fuori), base = [], picchi = [];
    for (let i = 0; i < n; i++) if (fin(v[i]) && Math.abs(v[i]) >= 1e-9 && v[i] > 0 && !f.has(i)) base.push(v[i]);
    let limite = null;
    if (base.length >= 100) { const o = ordina(base), p99 = quantile(o, 0.99); limite = Math.max(p99 + 3 * (p99 - quantile(o, 0.5)), 1.5 * p99); for (let i = 0; i < n; i++) if (v[i] > limite && !f.has(i)) picchi.push(i); }
    metti("anomali", limite === null ? "non_verificabile" : sis(!picchi.length), { ore: picchi.length, limite, massimo: picchi.reduce((m, i) => Math.max(m, v[i]), 0) }, picchi);
    // ora
    const C = spostamenti(s, new Set(picchi)), voti = C.filter((x) => x.ore).map((x) => (x.quando === "marzo" ? x.ore : -x.ore)), concordi = voti.length > 0 && voti.every((x) => x === voti[0]) && voti.length * 2 >= C.length;
    metti("ora", !C.length ? "non_verificabile" : sis(!concordi), { cambi: C, ore: concordi ? voti[0] : 0 });
    // bollette: { mese "AAAA-MM", consumo } nella stessa unità della curva; solo i mesi con tutte le ore (al più 1 % mancanti)
    const B = opz.bollette || [], mesi = new Map();
    if (B.length && opz.stessaUnita !== false) {
      for (const x of periodi(s, null, { periodo: "mese", copertura: 0.99 }).punti) mesi.set(x.k, x.y * x.attese);
      const r = B.map((b) => ({ mese: b.mese, bolletta: b.consumo, curva: mesi.get(+b.mese.slice(0, 4) * 12 + +b.mese.slice(5, 7) - 1) })).filter((x) => x.curva !== undefined && fin(x.bolletta));
      const tc = r.reduce((a, x) => a + x.curva, 0), tb = r.reduce((a, x) => a + x.bolletta, 0), q = tb > 0 ? tc / tb : null, tol = opz.tolleranza || 0.03;
      const fattore = q === null || q <= 0 ? null : [4, 0.25, 1000, 0.001].find((k) => Math.abs(q / k - 1) < 0.1) || null;
      metti("bollette", q === null ? "non_verificabile" : sis(Math.abs(q - 1) <= tol && r.every((x) => Math.abs(x.curva - x.bolletta) <= 0.05 * Math.max(Math.abs(x.bolletta), 0.02 * tb))), { mesi: r, curva: tc, totale: tb, rapporto: q, fattore });
    } else metti("bollette", "non_verificabile", { mesi: [], rapporto: null, fattore: null, unita: B.length > 0 });
    // meteo e stagioni
    if (t) { const senza = []; for (let i = 0; i < n; i++) if (fin(v[i]) && !fin(t[i])) senza.push(i); metti("meteo", sis(!senza.length), { ore: senza.length, valide }); } else metti("meteo", "non_verificabile", { ore: null, valide });
    const visti = new Set(); for (let i = 0; i < n; i += 24) if (fin(v[i])) visti.add(new Date(s.inizio + i * ORA + scarto(s.inizio + i * ORA) * ORA).getUTCMonth());
    metti("stagioni", sis(visti.size === 12), { mesi: visti.size, giorni: n / 24 });
    return out;
  }

  // ------------------------------------------------------------------ punti della firma
  // opz: { periodo: "ora"|"giorno"|"settimana"|"mese", giorni: "insieme"|"separati"|"feriali"|"festivi", sabato: "feriale"|"festivo",
  //        copertura (0–1), escluse: Uint8Array|null, da, a (ms, facoltativi) }
  // → { punti: [{ k, g (0 feriale o insieme, 1 festivo), da, ore, attese, e, t, y }], scartati }   t = null senza meteo
  function chiave(periodo, i, ms, d) {
    if (periodo === "ora") return i;
    if (periodo === "giorno") return d;
    if (periodo === "settimana") return Math.floor((d + 3) / 7);       // dal lunedì
    const x = new Date(d * GIORNO); return x.getUTCFullYear() * 12 + x.getUTCMonth();
  }
  function periodi(s, t, opz = {}) {
    const periodo = opz.periodo || "settimana", modo = opz.giorni || "insieme", cop = opz.copertura === undefined ? 0.9 : opz.copertura, fuori = periodo === "ora" ? 0 : periodo === "mese" ? 32 * 24 : 8 * 24;
    const h0 = s.inizio / ORA, gruppi = new Map(), per = [];
    for (let i = -fuori; i < s.n + fuori; i++) {
      const ms = s.inizio + i * ORA, d = giornoLocale(ms), f = festivo(d) || (opz.sabato === "festivo" && sabato(d)), g = modo === "insieme" ? 0 : f ? 1 : 0;
      if ((modo === "feriali" && f) || (modo === "festivi" && !f)) continue;
      const k = chiave(periodo, h0 + i, ms, d), id = 2 * k + g;
      let x = gruppi.get(id); if (!x) { x = { k, g, da: ms, ore: 0, attese: 0, e: 0, st: 0 }; gruppi.set(id, x); per.push(x); }
      x.attese++;
      if (i < 0 || i >= s.n || !fin(s.v[i]) || (t && !fin(t[i])) || (opz.escluse && opz.escluse[i]) || (opz.da !== undefined && ms < opz.da) || (opz.a !== undefined && ms >= opz.a)) continue;
      x.ore++; x.e += s.v[i]; if (t) x.st += t[i];
    }
    const punti = []; let scartati = 0;
    for (const x of per) {
      if (!x.ore) continue;
      if (x.ore < cop * x.attese) { scartati++; continue; }
      punti.push({ k: x.k, g: x.g, da: x.da, ore: x.ore, attese: x.attese, e: x.e, t: t ? x.st / x.ore : null, y: x.e / x.ore });
    }
    return { punti, scartati };
  }
  // consumi mensili delle bollette: potenza media = consumo / ore del mese; T media del mese dal meteo { inizio, t }
  function puntiBollette(mesi, m, opz = {}) {
    const out = []; let scartati = 0;
    for (const b of mesi) {
      const a = +b.mese.slice(0, 4), me = +b.mese.slice(5, 7), da = daCivile(a, me, 1, 0), fine = daCivile(me === 12 ? a + 1 : a, me === 12 ? 1 : me + 1, 1, 0), attese = Math.round((fine - da) / ORA);
      let S = 0, c = 0; for (let j = Math.round((da - m.inizio) / ORA), h = 0; h < attese; h++, j++) if (j >= 0 && j < m.t.length && m.t[j] !== null && fin(m.t[j])) { S += m.t[j]; c++; }
      if (c < (opz.copertura === undefined ? 0.9 : opz.copertura) * attese || !fin(b.consumo)) { scartati++; continue; }
      out.push({ k: a * 12 + me - 1, g: 0, da, ore: attese, attese, e: b.consumo, t: S / c, y: b.consumo / attese });
    }
    return { punti: out.sort((x, y) => x.k - y.k), scartati };
  }

  // ------------------------------------------------------------------ modelli a tratti
  function valore(F, T) {
    let y = F.base;
    if (F.modello === "retta") y += F.s * T;
    if (F.sh !== null && T < F.th) y += F.sh * (F.th - T);
    if (F.sc !== null && T > F.tc) y += F.sc * (T - F.tc);
    return y;
  }
  // derivate della firma rispetto ai parametri stimati, nell'ordine di F.nomi
  function derivate(F, T) {
    return F.nomi.map((p) => (p === "base" ? 1 : p === "s" ? T : p === "sh" ? Math.max(0, F.th - T) : p === "sc" ? Math.max(0, T - F.tc) : p === "th" ? (T < F.th ? F.sh : 0) : T > F.tc ? -F.sc : 0));
  }
  // peso facoltativo dei punti (w, in media 1): periodi di lettura di durata diversa; senza, tutti uguali
  const peso = (p) => (p.w > 0 ? p.w : 1);
  function preparazione(punti) {
    const o = [...punti].sort((a, b) => a.t - b.t || a.k - b.k || a.g - b.g), n = o.length, w = o.map(peso), my = o.reduce((s, p, i) => s + w[i] * p.y, 0) / n;
    const T = o.map((p) => p.t), cum = [0, 1, 2, 3, 4].map(() => new Float64Array(n + 1)); let syy = 0;
    for (let i = 0; i < n; i++) { const y = o[i].y - my, x = T[i], q = w[i]; cum[0][i + 1] = cum[0][i] + q * x; cum[1][i + 1] = cum[1][i] + q * x * x; cum[2][i + 1] = cum[2][i] + q * y; cum[3][i + 1] = cum[3][i] + q * x * y; cum[4][i + 1] = cum[4][i] + q; syy += q * y * y; }
    const sotto = (v) => { let a = 0, b = n; while (a < b) { const m = (a + b) >> 1; if (T[m] < v) a = m + 1; else b = m; } return a; };          // quanti < v
    const finoA = (v) => { let a = 0, b = n; while (a < b) { const m = (a + b) >> 1; if (T[m] <= v) a = m + 1; else b = m; } return a; };        // quanti ≤ v
    // somme di x = max(0, Th − T) e di x = max(0, T − Tc): [quanti, Σx, Σx², Σxy]
    const H = (Th) => { const i = sotto(Th), q = cum[4][i], a = cum[0][i], b = cum[1][i]; return [i, Th * q - a, Th * Th * q - 2 * Th * a + b, Th * cum[2][i] - cum[3][i]]; };
    const C = (Tc) => { const i = finoA(Tc), m = cum[4][n] - cum[4][i], a = cum[0][n] - cum[0][i], b = cum[1][n] - cum[1][i]; return [n - i, a - Tc * m, b - 2 * Tc * a + Tc * Tc * m, cum[3][n] - cum[3][i] - Tc * (cum[2][n] - cum[2][i])]; };
    return { o, n, my, T, syy, H, C, minimo: Math.max(3, Math.ceil(0.05 * n)) };
  }
  // minimi quadrati con le T di cambio date → { sse, base, s, sh, sc } o null se le pendenze non sono positive o i punti pochi
  function conSoglie(P, modello, th, tc, liberi) {
    const { n, my, syy } = P, m = liberi ? P.minimo : 1;
    if (modello === "entrambi") {
      if (th > tc) return null;
      const h = P.H(th), c = P.C(tc); if (h[0] < m || c[0] < m) return null;
      const a = h[2] - h[1] * h[1] / n, b = c[2] - c[1] * c[1] / n, d = -h[1] * c[1] / n, D = a * b - d * d; if (D <= 1e-9 * a * b) return null;
      const sh = (h[3] * b - c[3] * d) / D, sc = (c[3] * a - h[3] * d) / D; if (sh <= 0 || sc <= 0) return null;
      return { sse: syy - sh * h[3] - sc * c[3], base: my - (sh * h[1] + sc * c[1]) / n, s: null, sh, sc };
    }
    const x = modello === "risc" ? P.H(th) : P.C(tc); if (x[0] < m || (liberi && n - x[0] < m)) return null;
    const a = x[2] - x[1] * x[1] / n; if (a <= 1e-12) return null;
    const b = x[3] / a; if (b <= 0) return null;
    return { sse: syy - b * x[3], base: my - b * x[1] / n, s: null, sh: modello === "risc" ? b : null, sc: modello === "raffr" ? b : null };
  }
  const meglio = (a, b) => a && (!b || a.sse < b.sse * (1 - 1e-12) - 1e-300);
  function cerca(P, modello, fh, fc) {                     // fh, fc = T di cambio fissate dall'utente o null
    const lo = P.T[0], hi = P.T[P.n - 1]; let m = null;
    const prova = (th, tc, lib) => { const r = conSoglie(P, modello, th, tc, lib); if (meglio(r, m)) m = { ...r, th, tc }; };
    if (modello !== "entrambi") {
      const fisso = modello === "risc" ? fh : fc, p = (x, l) => (modello === "risc" ? prova(x, null, l) : prova(null, x, l));
      if (fisso !== null) { p(fisso, false); return m; }
      for (let i = Math.ceil(lo * 10); i <= Math.floor(hi * 10); i++) p(i / 10, true);
      if (!m) return null;
      const c = Math.round((modello === "risc" ? m.th : m.tc) * 100); for (let i = c - 9; i <= c + 9; i++) p(i / 100, true);
      return m;
    }
    const lib = fh === null && fc === null;
    const griglia = (div, ch, cc, r) => {
      const I = (f, c) => { if (f !== null) return [f]; const a = c === null ? Math.ceil(lo * div) : Math.round(c * div) - r, b = c === null ? Math.floor(hi * div) : Math.round(c * div) + r, v = []; for (let i = a; i <= b; i++) v.push(i / div); return v; };
      const A = I(fh, ch), B = I(fc, cc); for (const x of A) for (const y of B) if (x <= y) prova(x, y, lib);
    };
    griglia(2, null, null, 0); if (!m) return null;
    griglia(10, m.th, m.tc, 5); griglia(100, m.th, m.tc, 10);
    return m;
  }
  function correlazione(punti, r) {
    // residui di periodi vicini (chiavi consecutive dello stesso gruppo)
    // allarga = varianza di una media con quella correlazione (AR(1)) su sequenze lunghe in media L periodi, rispetto a punti indipendenti
    const n = punti.length, d = new Map(punti.map((p, i) => [2 * p.k + p.g, r[i]])); let s = 0, c = 0, q = 0;
    punti.forEach((p, i) => { const x = d.get(2 * (p.k - 1) + p.g); q += r[i] * r[i]; if (x !== undefined) { s += x * r[i]; c++; } });
    const rho = c < 3 || q <= 0 ? 0 : Math.min(0.99, Math.max(0, (s / c) / (q / n))), L = n / Math.max(1, n - c);
    return { rho, allarga: Math.max(1, 1 + 2 * rho / (1 - rho) - 2 * rho * (1 - Math.pow(rho, L)) / (L * (1 - rho) * (1 - rho))) };
  }
  function completa(P, punti, modello, m, fh, fc) {
    const F = { modello, base: m.base, s: m.s, sh: m.sh, sc: m.sc, th: m.sh === null ? null : m.th, tc: m.sc === null ? null : m.tc, n: P.n };
    F.nomi = ["base", ...(modello === "retta" ? ["s"] : []), ...(F.sh !== null ? ["sh"] : []), ...(F.sc !== null ? ["sc"] : []), ...(F.sh !== null && fh === null ? ["th"] : []), ...(F.sc !== null && fc === null ? ["tc"] : [])];
    F.k = F.nomi.length;
    const r = punti.map((p) => p.y - valore(F, p.t));
    F.sse = r.reduce((s, x, i) => s + peso(punti[i]) * x * x, 0); F.media = P.my; F.r2 = P.syy > 0 ? Math.max(0, 1 - F.sse / P.syy) : 0; Object.assign(F, correlazione(punti, r)); F.residui = r;
    return F;
  }
  function unModello(P, punti, modello, fh, fc) {
    if (P.n < MINIMI[modello]) return null;
    let m;
    if (modello === "costante") m = { base: P.my, s: null, sh: null, sc: null };
    else if (modello === "retta") {
      const x = P.C(P.T[0] - 1), a = x[2] - x[1] * x[1] / P.n; if (a <= 1e-12) return null;
      const s = x[3] / a; m = { base: P.my - s * x[1] / P.n - s * (P.T[0] - 1), s, sh: null, sc: null };
    } else m = cerca(P, modello, fh, fc);
    return m ? completa(P, punti, modello, m, fh, fc) : null;
  }
  // → { modello, base, s, sh, sc, th, tc, r2, cv, rmse, n, k, rho, nEff, gl, t95, cov, ic: { parametro: ± }, prove: [{ modello, bic, r2, cv }], … }
  function adatta(punti, opz = {}) {
    const fh = fin(opz.th) ? opz.th : null, fc = fin(opz.tc) ? opz.tc : null, scelto = opz.modello || "auto";
    if (punti.length < 3) return null;
    if (punti.some((p) => p.w > 0)) { const m = punti.reduce((s, p) => s + peso(p), 0) / punti.length; punti = punti.map((p) => ({ ...p, w: peso(p) / m })); }
    const P = preparazione(punti), F = new Map();
    for (const k of scelto === "auto" ? MODELLI : [scelto]) { const f = unModello(P, punti, k, fh, fc); if (f) F.set(k, f); }
    if (!F.size) return null;
    const tutti = [...F.values()], migliore = tutti.reduce((a, b) => (b.sse < a.sse ? b : a)), nE = Math.max(migliore.k + 2, P.n / migliore.allarga);
    for (const f of tutti) f.bic = nE * Math.log(Math.max(f.sse, 1e-12 * P.syy, 1e-300) / P.n) + f.k * Math.log(nE);
    const f = tutti.reduce((a, b) => (b.bic < a.bic - 1e-9 ? b : a));
    for (const g of tutti) { g.rmse = Math.sqrt(g.sse / Math.max(1, g.n - g.k)); g.cv = g.media ? g.rmse / Math.abs(g.media) : null; }
    // covarianza dei parametri (linearizzata nelle T di cambio), allargata per la correlazione dei residui
    f.nEff = f.n / f.allarga; f.gl = Math.max(1, f.n - f.k); f.t95 = t95(f.gl);
    const J = punti.map((p) => derivate(f, p.t)), M = f.nomi.map((_, i) => f.nomi.map((_, j) => J.reduce((s, r, h) => s + peso(punti[h]) * r[i] * r[j], 0))), I = inversa(M), s2 = f.rmse * f.rmse * f.allarga;
    f.cov = I ? I.map((r) => r.map((x) => x * s2)) : null;
    f.ic = {}; f.nomi.forEach((p, i) => { f.ic[p] = f.cov && f.cov[i][i] >= 0 ? f.t95 * Math.sqrt(f.cov[i][i]) : null; });
    f.scelta = scelto === "auto" ? "automatica" : "utente"; f.prove = tutti.map((g) => ({ modello: g.modello, bic: g.bic, r2: g.r2, cv: g.cv }));
    return f;
  }
  // punti lontani: residuo oltre 3,5 volte la dispersione robusta (1,4826 × scarto assoluto mediano)
  function lontani(punti, F) {
    const r = punti.map((p) => p.y - valore(F, p.t)); if (r.length < 6) return [];
    const m = quantile(ordina(r), 0.5), s = 1.4826 * quantile(ordina(r.map((x) => Math.abs(x - m))), 0.5), minimo = Math.max(3.5 * s, 1e-6 * Math.abs(F.media));
    return r.flatMap((x, i) => (Math.abs(x - m) > minimo ? [i] : []));
  }

  // ------------------------------------------------------------------ consumo normalizzato sul clima
  // varianza di Σ ore·(firma − misura): parametri (cov) più dispersione dei singoli periodi
  function varianza(F, punti, peso, rumore) {
    if (!F.cov) return null;
    const g = F.nomi.map(() => 0); let q = 0;
    for (const p of punti) { const w = peso(p), d = derivate(F, p.t); d.forEach((x, i) => { g[i] += w * x; }); q += w * w; }
    let s = 0; g.forEach((a, i) => g.forEach((b, j) => { s += a * b * F.cov[i][j]; }));
    return s + (rumore ? q * F.rmse * F.rmse * F.allarga : 0);
  }
  // coppie: [{ F: firma del riferimento, punti: periodi in esame }], una per gruppo (feriali, festivi)
  function confronta(coppie) {
    coppie = coppie.filter((c) => c.punti.length);
    let atteso = 0, reale = 0, ore = 0, V = 0, gl = Infinity;
    for (const { F, punti } of coppie) {
      for (const p of punti) { atteso += valore(F, p.t) * p.ore; reale += p.y * p.ore; ore += p.ore; }
      const v = varianza(F, punti, (p) => p.ore, true); V = v === null || V === null ? null : V + v; gl = Math.min(gl, F.gl);
    }
    if (!ore) return null;
    const u = V === null ? null : t95(gl) * Math.sqrt(Math.max(0, V));
    return { atteso, reale, ore, differenza: reale - atteso, percento: atteso ? 100 * (reale - atteso) / atteso : null, incertezza: u, incertezza_percento: u !== null && atteso ? 100 * u / Math.abs(atteso) : null,
      significativa: u !== null && Math.abs(reale - atteso) > u };
  }
  // consumo di 8.760 ore con il clima dei periodi dati (di solito gli ultimi dieci anni)
  function consumoNormale(coppie) {
    coppie = coppie.filter((c) => c.punti.length);
    const ore = coppie.reduce((s, c) => s + c.punti.reduce((a, p) => a + p.attese, 0), 0); if (!ore) return null;
    let tot = 0, V = 0, gl = Infinity;
    for (const { F, punti } of coppie) {
      const w = (p) => p.attese * 8760 / ore; for (const p of punti) tot += valore(F, p.t) * w(p);
      const v = varianza(F, punti, w, false); V = v === null || V === null ? null : V + v; gl = Math.min(gl, F.gl);
    }
    return { valore: tot, incertezza: V === null ? null : t95(gl) * Math.sqrt(Math.max(0, V)) };
  }

  // ------------------------------------------------------------------ curva di durata
  function durata(v, soglia) {
    const o = ordina(Array.from(v).filter(fin)).reverse(), n = o.length; if (!n) return null;
    let sopra = 0, energia = 0, tot = 0, oltre = 0;
    for (const x of o) { tot += x; if (x > soglia) { sopra++; energia += x; oltre += x - soglia; } }
    return { ordinati: o, n, massimo: o[0], minimo: o[n - 1], media: tot / n, mediana: quantile(Float64Array.from(o).reverse(), 0.5), totale: tot, sopra, percento: 100 * sopra / n, energia_sopra: energia, oltre };
  }

  // ------------------------------------------------------------------ esempio SINTETICO (dichiarato): meteo e curva inventati
  const caso = (i) => { const x = Math.sin(i * 12.9898 + 4.1414) * 43758.5453; return x - Math.floor(x); };
  function meteoEsempio(inizio, n) {
    const t = new Float64Array(n);
    for (let i = 0; i < n; i++) {
      const g = (inizio + i * ORA) / GIORNO, d = Math.floor(g), a = (k) => caso(Math.floor(g / 5) + k), u = g / 5 - Math.floor(g / 5);
      t[i] = Math.round(10 * (14 - 10.5 * Math.cos(2 * Math.PI * (g - 20) / 365.25) - 4 * Math.cos(2 * Math.PI * (g - d - 0.08)) + 5 * (a(0) * (1 - u) + a(1) * u - 0.5) + 1.5 * (caso(d + 9000) - 0.5))) / 10;
    }
    return { inizio, t, sintetico: true };
  }
  // ufficio elettrico con pompa di calore, 2024 e 2025: base 12 kW nei giorni feriali e 7 kW nei festivi, 0,9 kW/°C sotto 15 °C, 1,3 kW/°C
  // sopra 22 °C; nel 2025 un intervento toglie il 15 %. Difetti messi apposta: 5 ore mancanti, 3 giorni a zero, un picco
  const ESEMPIO = { feriali: 12, festivi: 7, sh: 0.9, th: 15, sc: 1.3, tc: 22, intervento: 0.85 };
  function curvaEsempio() {
    const da = daCivile(2024, 1, 1, 0), a = daCivile(2026, 1, 1, 0), n = (a - da) / ORA, M = meteoEsempio(da, n), S = ESEMPIO, giorni = new Map();
    for (let i = 0; i < n; i++) {
      const ms = da + i * ORA, d = giornoLocale(ms), f = festivo(d) || sabato(d), h = oraLocale(ms);
      let T = 0, c = 0; for (let k = -12; k <= 12; k++) if (i + k >= 0 && i + k < n) { T += M.t[i + k]; c++; } T /= c;
      let y = (f ? S.festivi : S.feriali) * (f ? 1 : 0.55 + (h >= 7 && h < 19 ? 0.9 : 0)) + S.sh * Math.max(0, S.th - T) + S.sc * Math.max(0, T - S.tc);
      y *= (ms >= daCivile(2025, 1, 1, 0) ? S.intervento : 1) * (0.94 + 0.12 * caso(i + 77));
      const g = new Date(d * GIORNO), k = `${String(g.getUTCDate()).padStart(2, "0")}/${String(g.getUTCMonth() + 1).padStart(2, "0")}/${g.getUTCFullYear()}`;
      if (/^(10|11|12)\/08\/2024$/.test(k)) y = 0;
      if (k === "18/11/2024" && h === 10) y = 480;
      const vuoto = k === "05/03/2025" && h >= 9 && h < 14;
      if (!giorni.has(k)) giorni.set(k, new Array(24).fill(null));
      const v = giorni.get(k); v[h] = vuoto ? "" : (v[h] || 0) + y;                 // l'ora doppia di ottobre è sommata, come nei file orari
    }
    const testo = (x) => (x === null ? "0" : x === "" ? "" : x.toFixed(1).replace(".", ","));
    return ["# DATI SINTETICI DI ESEMPIO: curva oraria inventata di un ufficio elettrico (kWh per ora), con difetti messi apposta", "# non rappresenta un edificio reale",
      `Giorno;${Array.from({ length: 24 }, (_, h) => `${String(h).padStart(2, "0")}:00-${String((h + 1) % 24).padStart(2, "0")}:00`).join(";")}`, ...[...giorni].map(([k, v]) => `${k};${v.map(testo).join(";")}`)].join("\n") + "\n";
  }

  const api = { ORA, MODELLI, MINIMI, ESEMPIO, scarto, daCivile, festivo, sabato, giornoLocale, oraLocale, serieOraria, allineaMeteo, coerenza, periodi, puntiBollette, adatta, valore, derivate, lontani, confronta,
    consumoNormale, durata, t95, quantile, meteoEsempio, curvaEsempio };
  radice.EUGENIO_FIRMA = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})(typeof self !== "undefined" ? self : globalThis);
