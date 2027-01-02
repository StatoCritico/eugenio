"use strict";
// Menu «Pompe di calore»: fisica comune alle pagine pdc-*.html, senza DOM (window.EUGENIO_PDC_BASE, anche in node).
// Una formula che serve a due pagine sta qui, una volta sola. Formule, unità e limiti: formule_pdc/.
// Unità: °C, K, kW, kWh, m³/h, litri, m di colonna d'acqua, kg; umidità specifica in kg/kg; pressione in Pa.
(function (radice) {
  const P = radice.EUGENIO_PSICRO || (typeof require === "function" ? require("./psicro.js") : null);
  const fin = Number.isFinite, K0 = 273.15;
  const CW = 1.163;                                   // acqua: kWh/(m³·K)

  // ------------------------------------------------------------------ ciclo inverso: Carnot con salti fissi agli scambiatori
  // Rendimento tarato su un punto di catalogo e tenuto costante (stessa scelta di edificio_energia.js). Salti di partenza [K].
  const SALTI = { ariaFredda: 4, condAria: 12, condAcqua: 5, evapAria: 7, condCaldo: 5, evapAcqua: 4 };
  const MIN_SALTO = 10;                               // salto minimo condensazione − evaporazione: limita i rendimenti irreali
  const carnotFreddo = (tev, tco) => (tev + K0) / Math.max(MIN_SALTO, tco - tev);
  const carnotCaldo = (tev, tco) => (tco + K0) / Math.max(MIN_SALTO, tco - tev);
  // macchina frigorifera: m = { eer, tw (mandata), ts (sorgente: aria esterna o acqua al condensatore), fonte: "aria"|"acqua" } di targa
  function frigo(m) {
    const a = fin(m.saltoEvap) ? m.saltoEvap : SALTI.ariaFredda, b = fin(m.saltoCond) ? m.saltoCond : m.fonte === "acqua" ? SALTI.condAcqua : SALTI.condAria;
    const eta = m.eer / carnotFreddo(m.tw - a, m.ts + b), tetto = fin(m.tetto) ? m.tetto : m.fonte === "acqua" ? 14 : 9;
    return { eta, eer: (ts, tw) => Math.max(0.5, Math.min(tetto, eta * carnotFreddo((fin(tw) ? tw : m.tw) - a, ts + b))) };
  }
  // pompa di calore: m = { cop, ts, tw } di targa; fonte "aria" o "acqua"
  function pompa(m) {
    const a = fin(m.saltoEvap) ? m.saltoEvap : m.fonte === "acqua" ? SALTI.evapAcqua : SALTI.evapAria, b = fin(m.saltoCond) ? m.saltoCond : SALTI.condCaldo;
    const eta = m.cop / carnotCaldo(m.ts - a, m.tw + b), tetto = fin(m.tetto) ? m.tetto : 9;
    return { eta, cop: (ts, tw) => Math.max(1, Math.min(tetto, eta * carnotCaldo(ts - a, (fin(tw) ? tw : m.tw) + b))) };
  }
  // carico parziale: fattore che moltiplica la resa a pieno carico. phi = carico/potenza massima (0–1)
  //  tipo "gradini" (n gradini accesi e spenti), "inverter" (minimo phiMin, sotto accende e spegne), cd = perdita per ciclo
  function caricoParziale(phi, o = {}) {
    const f = Math.max(0, Math.min(1, phi)), cd = fin(o.cd) ? o.cd : 0.15;
    if (f <= 0) return 1;
    if (o.tipo === "gradini") { const n = Math.max(1, o.n || 1), g = f * n, q = g >= 1 ? 1 : g; return 1 - cd * (1 - q); }
    const min = fin(o.phiMin) ? o.phiMin : 0.25, guad = fin(o.guadagno) ? o.guadagno : 0;   // guadagno: resa in più al carico minimo (0 = nessuno)
    if (f >= min) return 1 + guad * (min < 1 ? (1 - f) / (1 - min) : 0);
    return (1 + guad) * (1 - cd * (1 - f / min));
  }
  // due macchine in serie: la seconda prende il calore dalla prima
  const cascata = (c1, c2) => c1 * c2 / (c1 + c2 - 1);

  // ------------------------------------------------------------------ brina sulla batteria esterna, dall'umidità dell'aria
  // kg di ghiaccio per kWh preso dall'aria: la superficie sta dT sotto l'aria; c'è brina se è sotto zero e l'aria è più umida
  // della saturazione sul ghiaccio a quella temperatura. perdita = quota del calore preso dall'aria spesa per sciogliere.
  const L_SUBL = 2834, CP_ARIA = 1.006, E_GHIACCIO = 0.093, DT_BATTERIA = 8, REND_SBRINAMENTO = 0.5;
  const pGhiaccio = (t) => 611.15 * Math.exp(22.452 * t / (272.55 + t));
  function brina(te, ur, o = {}) {
    const dT = fin(o.dT) ? o.dT : DT_BATTERIA, p = fin(o.p) ? o.p : 101325, ts = te - dT;
    if (!fin(te) || !fin(ur) || ts >= 0) return { kgPerKwh: 0, perdita: 0, ts };
    const ps = pGhiaccio(ts), dx = P.xDaUR(te, Math.min(100, ur), p) - 0.621945 * ps / (p - ps);
    if (!(dx > 0)) return { kgPerKwh: 0, perdita: 0, ts };
    const kg = 3600 * dx / (CP_ARIA * dT + L_SUBL * dx);
    return { kgPerKwh: kg, perdita: Math.min(0.5, kg * E_GHIACCIO / (fin(o.rendimento) ? o.rendimento : REND_SBRINAMENTO)), ts };
  }

  // ------------------------------------------------------------------ acqua: portate, pompe, miscele, volano
  const portata = (kW, dT, cw = CW) => kW / (cw * dT);                          // m³/h
  const potenza = (m3h, dT, cw = CW) => cw * m3h * dT;                          // kW
  const pompaKW = (m3h, metri, rend) => m3h * metri / (367 * rend);             // kW elettrici
  // primario (Gp, mandata tm) e secondario (Gs, ritorno tr) su separatore o serbatoio a quattro attacchi, senza altro rimescolamento
  function miscela(gp, gs, tm, tr) {
    if (gs > gp) { const ts = (gp * tm + (gs - gp) * tr) / gs; return { mandata: ts, ritorno: tr, persi: Math.abs(ts - tm), verso: "secondario" }; }
    return { mandata: tm, ritorno: gp > 0 ? (gs * tr + (gp - gs) * tm) / gp : tr, persi: 0, verso: gp > gs ? "primario" : "pari" };
  }
  // accensioni per ora con carico q sotto la potenza minima pmin [kW], volume [litri], banda [K]
  const accensioni = (q, pmin, litri, banda) => (q > 0 && q < pmin ? q * (pmin - q) / (CW * litri / 1000 * banda * pmin) : 0);
  const litriVolano = (pmin, banda, perOra) => 1000 * pmin / (4 * CW * banda * perOra);
  const litriPer = (kWh, banda) => 1000 * kWh / (CW * banda);

  // ------------------------------------------------------------------ carico orario lineare con la temperatura esterna
  // o = { picco [kW] a tProgetto, tZero (carico nullo), tProgetto, base [kW sempre], oraDa, oraA, giorni: "tutti"|"feriali", mesi: [1..12] o null }
  // ore = EUGENIO_GRUPPI_ORE.campiOrari(serie) → { mese, ora, dow }. Ritorna kW per ora (Float64Array).
  function carico(t, ore, o) {
    const n = t.length, q = new Float64Array(n), d = o.tProgetto - o.tZero, mesi = o.mesi ? new Set(o.mesi) : null;
    const da = fin(o.oraDa) ? o.oraDa : 0, a = fin(o.oraA) ? o.oraA : 24;
    for (let i = 0; i < n; i++) {
      const te = t[i]; if (!fin(te)) continue;
      q[i] = o.base || 0;
      if (mesi && !mesi.has(ore.mese[i])) continue;
      if (o.giorni === "feriali" && ore.dow[i] > 4) continue;
      const h = ore.ora[i]; if (da < a ? h < da || h >= a : da > a ? h < da && h >= a : false) continue;
      q[i] += Math.max(0, Math.min(1.5, (te - o.tZero) / d)) * (o.picco - (o.base || 0));
    }
    return q;
  }
  const STAGIONI = { "ott-apr": [10, 11, 12, 1, 2, 3, 4], "nov-mar": [11, 12, 1, 2, 3], tutto: null };   // mesi di riscaldamento acceso, per carico({ mesi })
  const bulboUmido = (t, ur, p) => P.tBulboUmido(t, P.xDaUR(t, ur, p), p);

  // ------------------------------------------------------------------ pompa di calore aria-acqua ora per ora
  // potenza rispetto alla targa: −2,2 % per grado d'aria sotto i 7 °C, −0,5 % per grado d'acqua oltre i 35 °C (come edificio_energia.js)
  const potenzaRel = (te, tw) => Math.max(0.2, 1 + 0.022 * (Math.min(te, 20) - 7) - 0.005 * (tw - 35));
  // acqua: retta da tProgetto (→ mandata) a 20 °C fuori (→ 25 °C), mai sotto minima
  const curvaAcqua = (te, c) => Math.max(fin(c.minima) ? c.minima : 28, 25 + (c.mandata - 25) * Math.max(0, Math.min(1, (20 - te) / Math.max(1, 20 - c.tProgetto))));
  // o = { t, ur, p, q [kW per ora], kw e cop di targa (aria ts = 7, acqua tw = 35), acqua: (te, i) → °C, limite (spenta sotto, °C), twMax, pmin [kW], cd, brina: true }
  // limite e pmin facoltativi. Sopra twMax la macchina si ferma a twMax e il resto è integrazione (in proporzione ai gradi sopra 20 °C).
  // → vettori per ora resa, el, int [kW] e somme { calore, elettrica, integrazione, scop, oreInt, oreMin, oreBrina, perdita }: totali della serie, non medie annue
  function simulaPdc(o) {
    const n = o.t.length, m = pompa({ cop: o.cop, ts: fin(o.ts) ? o.ts : 7, tw: fin(o.tw) ? o.tw : 35, tetto: o.tetto }), rif = potenzaRel(fin(o.ts) ? o.ts : 7, fin(o.tw) ? o.tw : 35);
    const resa = new Float64Array(n), el = new Float64Array(n), int = new Float64Array(n); let calore = 0, elettrica = 0, integrazione = 0, oreInt = 0, oreMin = 0, oreBrina = 0, perdita = 0;
    for (let i = 0; i < n; i++) {
      const te = o.t[i], q = o.q[i]; if (!fin(te) || !(q > 0)) continue;
      const voluta = o.acqua(te, i), tw = fin(o.twMax) ? Math.min(voluta, o.twMax) : voluta, spenta = fin(o.limite) && te < o.limite, copre = tw < voluta ? Math.max(0, (tw - 20) / (voluta - 20)) : 1;
      const cop = m.cop(te, tw), b = o.brina === false || !o.ur ? 0 : brina(te, o.ur[i], { p: o.p }).perdita * (1 - 1 / cop);   // quota del calore reso spesa per sciogliere
      const cap = spenta ? 0 : o.kw * potenzaRel(te, tw) / rif * (1 - b), d = Math.min(q * copre, cap), cicli = d > 0 && o.pmin > 0 && d < o.pmin ? caricoParziale(d / o.pmin, { tipo: "gradini", n: 1, cd: o.cd }) : 1;
      if (d > 0) { resa[i] = d; el[i] = d / (cop * (1 - b) * cicli); if (b > 0) { oreBrina++; perdita += d / (1 - b) * b; } if (o.pmin > 0 && d < o.pmin) oreMin++; }
      int[i] = q - d; calore += d; elettrica += el[i]; integrazione += int[i]; if (int[i] > 1e-3 * q) oreInt++;
    }
    return { resa, el, int, calore, elettrica, integrazione, scop: elettrica > 0 ? calore / elettrica : null, oreInt, oreMin, oreBrina, perdita };
  }
  const quantile = (v, q) => { const a = Float64Array.from(v).filter(fin).sort(); if (!a.length) return NaN; const k = (a.length - 1) * q, i = Math.floor(k); return a[i] + (a[Math.min(i + 1, a.length - 1)] - a[i]) * (k - i); };

  // ------------------------------------------------------------------ misure: incertezza relativa di potenza e resa
  // dt [K], eT errore di ciascuna sonda [K], eQ ed eP errori relativi di portata e potenza elettrica (0,03 = 3 %)
  const incertezza = (dt, eT, eQ, eP = 0) => Math.sqrt((Math.SQRT2 * eT / Math.abs(dt)) ** 2 + eQ ** 2 + eP ** 2);

  // rumore in campo libero: Lw [dB(A)], r [m], Q = 1 libero, 2 a terra, 4 contro un muro, 8 in angolo
  const rumore = (lw, r, q) => lw + 10 * Math.log10(q / (4 * Math.PI * r * r));
  const sommaDb = (v) => 10 * Math.log10(v.reduce((s, x) => s + 10 ** (x / 10), 0));
  // fattore di recupero del capitale e valore attuale (tasso reale)
  const fattoreAttuale = (tasso, anni) => (tasso > 0 ? (1 - (1 + tasso) ** -anni) / tasso : anni);

  const API = { CW, SALTI, carnotFreddo, carnotCaldo, frigo, pompa, caricoParziale, cascata, brina, DT_BATTERIA, REND_SBRINAMENTO, portata, potenza, pompaKW, miscela,
    accensioni, litriVolano, litriPer, carico, STAGIONI, bulboUmido, potenzaRel, curvaAcqua, simulaPdc, quantile, incertezza, rumore, sommaDb, fattoreAttuale };
  radice.EUGENIO_PDC_BASE = API;
  if (typeof module !== "undefined" && module.exports) module.exports = API;
})(typeof self !== "undefined" ? self : globalThis);
