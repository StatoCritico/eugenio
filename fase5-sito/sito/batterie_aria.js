"use strict";
// Batterie ad acqua di un'UTA, fredda e calda (30/12/2026): dimensionamento di massima e verifica di una batteria che c'è
// già. Funzioni pure, niente DOM: window.EUGENIO_BATTERIE nel browser, require in node; gemello fase14-trattamento-aria/
// aria/batterie.py (prove di parità). Serve psicro.js.
//
// Unità: T °C, x kg/kg, portate d'aria m³/h, m kg/s di aria secca, potenze kW (sempre positive: resa della batteria), p Pa,
// UR %, acqua l/h, UA kW/K, superficie m², velocità m/s. Un valore che non si può calcolare è null, mai 0.
//
// Metodo
//  - acqua: polinomi ricavati da CoolProp 8.2 (acqua IAPWS-95, 0–100 °C; glicoli «AEG» e «APG», dati ASHRAE, % in volume,
//    10–60 %, fino a 95 °C): scarto massimo 0,2 kg/m³ e 0,0012 kJ/(kg·K); congelamento entro 0,25 K;
//  - batteria asciutta (calda, o fredda senza condensa): Q = UA·LMTD, ε-NTU;
//  - batteria bagnata: la LMTD sul bulbo secco non vale. Si usa la differenza media logaritmica di ENTALPIA fra l'aria e
//    l'aria satura alla temperatura dell'acqua (Threlkeld; Braun 1988): Q = UAh·Δh_lm, m* = m·cs/Cw, ε* = Q/(m·(h1 − hs(wIn))),
//    cs = [hs(wOut) − hs(wIn)]/(wOut − wIn). UA «asciutta» equivalente: 1/UAh = cp/UAe + cs/UAi, con UAe = UA/a, UAi = UA/(1 − a);
//  - a = quota della resistenza dal lato aria, predefinita 2/3 (rapporto 0,5 fra i coefficienti aria/acqua di EnergyPlus);
//  - UA con altre portate e temperature (Wetter 1999, LBNL-42355; EnergyPlus Engineering Reference):
//    UAe ~ m^0,8·[1 + 0,004769·(t − t0)], UAi ~ Cw^0,85·[1 + 0,014·(wIn − wIn0)/(1 + 0,014·wIn0)];
//  - batteria fredda parzialmente bagnata: la maggiore fra la resa tutta asciutta e quella tutta bagnata (Braun).
(function (radice) {
  const P = radice.EUGENIO_PSICRO || (typeof require === "function" ? require("./psicro.js") : null);
  const fin = Number.isFinite;
  const QUOTA_ARIA = 2 / 3, ESP_ARIA = 0.8, ESP_ACQUA = 0.85, KT_ARIA = 0.004769, KT_ACQUA = 0.014;
  const V_MAX_BAGNATA = 2.5, V_MAX_ASCIUTTA = 3.5;
  const R0 = 2501;

  // ------------------------------------------------------------------ acqua e acqua glicolata
  const H2O = { rho: [1000.35, 0.0467088, -0.00742155, 4.08066e-05, -1.28786e-07],
    cp: [4.21353, -0.00272488, 6.83152e-05, -6.89281e-07, 2.79957e-09] };
  // base: 1, c, c², t, t², c·t, c²·t, c·t² (c in % in volume, t in °C); gelo: c, c², c³
  const GLICOLI = {
    etilenico: { rho: [1001.0, 1.8192, -0.0043233, -0.19467, -0.0024295, -0.0025923, -5.4611e-06, -9.3605e-08],
      cp: [4.097, -0.015571, -4.6494e-05, 0.0011761, -1.1395e-08, 5.7194e-05, -7.1e-08, -4.0308e-10], gelo: [-0.32309, -0.0043252, -7.9866e-05] },
    propilenico: { rho: [1000.7, 1.3962, -0.0070775, -0.17061, -0.0025012, -0.0063291, 1.8362e-05, -1.1926e-06],
      cp: [4.131, -0.0078802, -0.00011354, 0.0010366, 1.2706e-08, 5.7168e-05, -1.6931e-08, -1.252e-09], gelo: [-0.35274, 0.0027707, -0.00018421] },
  };
  const poli = (k, t) => k.reduceRight((s, v) => s * t + v, 0);
  const miscela = (k, c, t) => k[0] + k[1] * c + k[2] * c * c + k[3] * t + k[4] * t * t + k[5] * c * t + k[6] * c * c * t + k[7] * c * t * t;
  // acqua(tm, { glicole, percento }) → { rho kg/m³, cp kJ/(kg·K), tGelo °C }
  function acqua(tm, fluido) {
    const f = fluido || {}, g = GLICOLI[f.glicole], c = g ? Math.max(0, Math.min(60, Number(f.percento) || 0)) : 0;
    const tw = Math.max(0, Math.min(100, tm));
    const pura = { rho: poli(H2O.rho, tw), cp: poli(H2O.cp, tw), tGelo: 0 };
    if (!(c > 0)) return pura;
    const ck = Math.max(10, c), tGelo = g.gelo[0] * ck + g.gelo[1] * ck * ck + g.gelo[2] * ck * ck * ck;
    const t = Math.max(tGelo, Math.min(100, tm)), q = Math.min(1, c / 10);      // sotto il 10 % si interpola con l'acqua
    return { rho: pura.rho + q * (miscela(g.rho, ck, t) - pura.rho), cp: pura.cp + q * (miscela(g.cp, ck, t) - pura.cp), tGelo: q * tGelo };
  }
  const litriOra = (C, w) => C / w.cp / w.rho * 3.6e6;                 // C in kW/K → l/h
  const capacita = (lh, w) => lh * w.rho * w.cp / 3.6e6;               // l/h → kW/K

  // ------------------------------------------------------------------ differenze medie, ε-NTU
  function mediaLog(a, b) {
    if (!(a > 0) || !(b > 0)) return null;
    return Math.abs(a - b) < 1e-6 * Math.max(a, b) ? (a + b) / 2 : (a - b) / Math.log(a / b);
  }
  // lmtd(aria in, aria out, acqua in, acqua out, "controcorrente"|"equicorrente") → K, null se le temperature si incrociano
  function lmtd(tIn, tOut, wIn, wOut, verso) {
    const s = tIn + tOut >= wIn + wOut ? 1 : -1;                       // l'aria cede (+) o riceve (−) calore
    return verso === "equicorrente" ? mediaLog(s * (tIn - wIn), s * (tOut - wOut)) : mediaLog(s * (tIn - wOut), s * (tOut - wIn));
  }
  // efficacia riferita al lato 1 (aria): ntu = UA/C1, r = C1/C2, anche > 1
  function efficacia(ntu, r, verso) {
    if (!(ntu > 0)) return 0;
    if (verso === "equicorrente") return (1 - Math.exp(-ntu * (1 + r))) / (1 + r);
    if (verso === "incrociato") {                                      // un passaggio, fluidi non mescolati (Incropera)
      const inv = r > 1, n = inv ? ntu * r : ntu, c = inv ? 1 / r : r;
      const e = c < 1e-9 ? 1 - Math.exp(-n) : 1 - Math.exp(Math.pow(n, 0.22) / c * (Math.exp(-c * Math.pow(n, 0.78)) - 1));
      return inv ? e / r : e;
    }
    if (Math.abs(1 - r) < 1e-9) return ntu / (1 + ntu);
    if (-ntu * (1 - r) > 700) return 1 / r;                            // limite: l'esponenziale diventerebbe infinito
    const k = Math.exp(-ntu * (1 - r));
    return (1 - k) / (1 - r * k);
  }
  function ntuDa(eps, r, verso) {
    if (!(eps > 0) || !(efficacia(1e3, r, verso) > eps)) return null;
    let lo = 0, hi = 1e3;
    for (let i = 0; i < 100; i++) { const m = (lo + hi) / 2; if (efficacia(m, r, verso) < eps) lo = m; else hi = m; }
    return (lo + hi) / 2;
  }

  const hSat = (t, p) => P.entalpia(t, P.xSat(t, p));
  const csMedio = (a, b, p) => (Math.abs(b - a) > 0.01 ? (hSat(b, p) - hSat(a, p)) / (b - a) : (hSat(a + 0.05, p) - hSat(a - 0.05, p)) / 0.1);
  // ADP: primo incontro con la saturazione della retta T–x oltre l'uscita, cercato a passi finché x resta positiva. La retta può
  // sfiorare la curva e uscirne subito, o non toccarla mai: allora null (adpRetta di psicro.js in quei casi non è affidabile)
  function adpDi(t1, x1, t2, x2, p) {
    const dt = t2 - t1, dx = x2 - x1, f = (s) => x1 + s * dx - P.xSat(t1 + s * dt, p);
    if (!(dt < 0) || !(dx < 0) || f(1) >= 0) return null;
    const fine = Math.min(-x1 / dx, (-60 - t1) / dt), N = 400;
    let lo = 1, hi = null;
    for (let i = 1; i <= N; i++) { const s = 1 + (fine - 1) * i / N; if (f(s) >= 0) { hi = s; break; } lo = s; }
    if (hi === null) return null;
    for (let i = 0; i < 60; i++) { const m = (lo + hi) / 2; if (f(m) < 0) lo = m; else hi = m; }
    const s = (lo + hi) / 2;
    return { t: t1 + s * dt, x: x1 + s * dx };
  }
  const n1 = (v) => P.fisso(v, 1);
  const quotaDi = (v) => (fin(v) ? Math.max(0.05, Math.min(0.95, v)) : QUOTA_ARIA);
  function velocitaFrontale(o, avvisi, bagnata) {
    if (!(o.superficieFrontale > 0)) return null;
    const v = o.m * P.volume(o.ingresso.t, o.ingresso.x, o.p) / o.superficieFrontale;
    if (bagnata && v > V_MAX_BAGNATA) avvisi.push(`Velocità frontale ${n1(v)} m/s con batteria che condensa: oltre circa 2,5 m/s le gocce vengono trascinate. Serve un separatore di gocce o una batteria più grande.`);
    else if (!bagnata && v > V_MAX_ASCIUTTA) avvisi.push(`Velocità frontale ${n1(v)} m/s: alta anche per una batteria asciutta (perdite di carico).`);
    return v;
  }
  function avvisiGelo(o, w, avvisi) {
    if (o.wIn <= w.tGelo) avvisi.push(`Acqua a ${n1(o.wIn)} °C: è alla temperatura di congelamento del fluido (${n1(w.tGelo)} °C) o sotto.`);
    else if (o.wIn < w.tGelo + 3) avvisi.push(`Acqua a ${n1(o.wIn)} °C, a meno di 3 K dal congelamento del fluido (${n1(w.tGelo)} °C): rischio di gelo.`);
    if (o.ingresso.t < w.tGelo + 2) avvisi.push(`Aria in ingresso a ${n1(o.ingresso.t)} °C e fluido che gela a ${n1(w.tGelo)} °C: se l'acqua si ferma la batteria può gelare. Servono antigelo, preriscaldamento o glicole.`);
  }

  // ------------------------------------------------------------------ batteria fredda
  // o = { ingresso: {t,x}, uscita: {t,x}, m, p, wIn, wOut, fluido, superficieFrontale?, quotaAria? }
  // → { Qt, Qs, Ql, condensa (kg/h), portataAcqua (l/h), tAdp, bf, lmtd (bulbo secco), dhlm (kJ/kg), UAh (kg/s), UA (kW/K,
  //     asciutta equivalente), bagnata, metodo: "entalpia"|"temperatura", velocita, avvisi }
  function fredda(o) {
    const p = o.p || 101325, a = o.ingresso, b = o.uscita, m = o.m, avvisi = [], q = quotaDi(o.quotaAria);
    const h1 = P.entalpia(a.t, a.x), h2 = P.entalpia(b.t, b.x), cpm = P.cpUmido((a.x + b.x) / 2);
    const Qt = m * (h1 - h2), Ql = m * (a.x - b.x) * R0, bagnata = a.x - b.x > 1e-6;
    const w = acqua((o.wIn + o.wOut) / 2, o.fluido), dw = o.wOut - o.wIn;
    const portataAcqua = Qt > 0 && dw > 0 ? litriOra(Qt / dw, w) : null;
    if (!(dw > 0)) avvisi.push("L'acqua di una batteria fredda deve uscire più calda di come entra: controlla le temperature.");
    if (!(Qt > 0)) avvisi.push("L'aria in uscita ha più entalpia di quella in ingresso: non è un raffreddamento.");
    if (b.x - a.x > 1e-6) avvisi.push("L'aria in uscita ha più umidità di quella in ingresso: una batteria fredda non umidifica, controlla gli stati.");
    if (b.x > P.xSat(b.t, p) * 1.0001) avvisi.push("Aria in uscita oltre la saturazione: stato non fisico.");
    // uscita già satura: l'ADP è l'uscita stessa (bypass nullo)
    const satura = b.x >= P.xSat(b.t, p) * 0.9999;
    const adp = !bagnata ? null : satura ? { t: b.t, x: b.x } : adpDi(a.t, a.x, b.t, b.x, p), tAdp = adp ? adp.t : null;
    const bf = adp ? (b.t - adp.t) / (a.t - adp.t) : null;
    if (bagnata && !adp) avvisi.push("La retta fra ingresso e uscita non incontra la curva di saturazione: con una sola batteria questa trasformazione non si fa. Serve raffreddare di più e poi riscaldare.");
    if (adp && o.wIn >= adp.t) avvisi.push(`Acqua troppo calda per deumidificare: entra a ${n1(o.wIn)} °C ma la superficie dovrebbe stare in media a ${n1(adp.t)} °C (ADP).`);
    else if (adp && o.wIn > adp.t - 1.5) avvisi.push(`Margine stretto per deumidificare: l'acqua entra a ${n1(o.wIn)} °C e l'ADP è ${n1(adp.t)} °C. Di solito servono almeno 2 K.`);
    if (adp && adp.t < 0) avvisi.push("ADP sotto 0 °C: sulla batteria si forma brina.");
    const L = lmtd(a.t, b.t, o.wIn, o.wOut), ok = L !== null && a.t > o.wOut && b.t > o.wIn && Qt > 0 && dw > 0;
    if (!(a.t > o.wOut) || !(b.t > o.wIn)) avvisi.push(`Le temperature di aria e acqua si incrociano (aria ${n1(a.t)} → ${n1(b.t)} °C, acqua ${n1(o.wIn)} → ${n1(o.wOut)} °C): la batteria non può funzionare così.`);
    let UA = null, UAh = null, dhlm = null;
    if (bagnata) {
      dhlm = mediaLog(h1 - hSat(o.wOut, p), h2 - hSat(o.wIn, p));
      if (ok && dhlm !== null) { UAh = Qt / dhlm; UA = UAh * (cpm * q + csMedio(o.wIn, o.wOut, p) * (1 - q)); }
      else if (ok) avvisi.push("L'entalpia dell'aria è più bassa di quella dell'aria satura alla temperatura dell'acqua: acqua troppo calda per questa trasformazione.");
    } else if (ok) {
      UA = Qt / L;
      const ts = o.wIn + (b.t - o.wIn) * (1 - q), tr = P.tRugiada(a.x, p);
      if (ts < tr) avvisi.push(`Con acqua a ${n1(o.wIn)} °C la superficie scende a circa ${n1(ts)} °C, sotto la rugiada dell'aria (${n1(tr)} °C): si formerà condensa, il calcolo «asciutto» è ottimistico sull'umidità.`);
    }
    const velocita = velocitaFrontale({ ...o, p }, avvisi, bagnata);
    avvisiGelo(o, w, avvisi);
    return { Qt, Qs: Qt - Ql, Ql, condensa: Math.max(0, m * (a.x - b.x) * 3600), portataAcqua, tAdp, bf, lmtd: L, dhlm, UAh, UA,
      bagnata, metodo: bagnata ? "entalpia" : "temperatura", velocita, avvisi };
  }

  // ------------------------------------------------------------------ batteria calda
  // o = { ingresso: {t,x}, tOut, m, p, wIn, wOut, fluido, superficieFrontale? } → { Qt, portataAcqua, lmtd, UA, velocita, avvisi }
  function calda(o) {
    const p = o.p || 101325, a = o.ingresso, avvisi = [];
    const Qt = o.m * P.cpUmido(a.x) * (o.tOut - a.t), w = acqua((o.wIn + o.wOut) / 2, o.fluido), dw = o.wIn - o.wOut;
    if (!(dw > 0)) avvisi.push("L'acqua di una batteria calda deve uscire più fredda di come entra: controlla le temperature.");
    if (!(Qt > 0)) avvisi.push("L'aria in uscita non è più calda di quella in ingresso: non è un riscaldamento.");
    const incrocio = !(o.wIn > o.tOut) || !(o.wOut > a.t), L = incrocio ? null : lmtd(a.t, o.tOut, o.wIn, o.wOut);
    if (incrocio) avvisi.push(`Le temperature di aria e acqua si incrociano (aria ${n1(a.t)} → ${n1(o.tOut)} °C, acqua ${n1(o.wIn)} → ${n1(o.wOut)} °C): la batteria non può funzionare così.`);
    const ok = L !== null && Qt > 0 && dw > 0;
    const velocita = velocitaFrontale({ ...o, p }, avvisi, false);
    avvisiGelo(o, w, avvisi);
    return { Qt, portataAcqua: Qt > 0 && dw > 0 ? litriOra(Qt / dw, w) : null, lmtd: L, UA: ok ? Qt / L : null, velocita, avvisi };
  }

  // ------------------------------------------------------------------ resa di una batteria nota (modello tarato)
  // mod = { tipo, verso, a, UAe, UAi (kW/K, alle condizioni di taratura), m, Cw, t, wIn, ntuAria? };
  // c = { m, t, x, p, wIn, Cw (kW/K), k (fattore sulla superficie, 1 = la batteria com'è) }
  function resa(mod, c) {
    const xa = Math.max(0.5, 1 + KT_ARIA * (c.t - mod.t)), xw = Math.max(0.3, 1 + KT_ACQUA * (c.wIn - mod.wIn) / (1 + KT_ACQUA * mod.wIn));
    const k = fin(c.k) ? c.k : 1;
    const UAe = k * mod.UAe * Math.pow(c.m / mod.m, ESP_ARIA) * xa, UAi = k * mod.UAi * Math.pow(c.Cw / mod.Cw, ESP_ACQUA) * xw;
    const UA = 1 / (1 / UAe + 1 / UAi), cp = P.cpUmido(c.x), Ca = c.m * cp, s = mod.tipo === "fredda" ? -1 : 1;
    const eps = efficacia(UA / Ca, Ca / c.Cw, mod.verso), Qd = eps * Ca * s * (c.wIn - c.t);   // calda: s = 1; fredda: s = −1
    if (!(Qd > 0)) return null;
    const asciutta = { Q: Qd, t: c.t + s * Qd / Ca, x: c.x, wOut: c.wIn - s * Qd / c.Cw, UA, eps, bagnata: false };
    if (mod.tipo !== "fredda" || !(c.x > P.xSat(c.wIn, c.p))) return asciutta;
    const h1 = P.entalpia(c.t, c.x), hw = hSat(c.wIn, c.p);
    if (!(h1 > hw)) return asciutta;
    let wOut = asciutta.wOut, Q = 0, e = 0;
    for (let i = 0; i < 60; i++) {                                     // cs dipende dall'acqua in uscita
      const cs = csMedio(c.wIn, wOut, c.p), UAh = 1 / (cp / UAe + cs / UAi);
      e = efficacia(UAh / c.m, c.m * cs / c.Cw, mod.verso);
      Q = e * c.m * (h1 - hw);
      const n = c.wIn + Q / c.Cw, fermo = Math.abs(n - wOut) < 1e-9;
      wOut = n;
      if (fermo) break;
    }
    if (!(Q > Qd)) return asciutta;
    const h2 = h1 - Q / c.m, nA = (mod.ntuAria || mod.UAe / (mod.m * cp)) * (UAe / mod.UAe) * (mod.m / c.m), bf = Math.exp(-nA);
    const ts = P.tSatDaH(h1 - (h1 - h2) / (1 - bf), c.p);
    const t = Math.max(P.tSatDaH(h2, c.p), ts + (c.t - ts) * bf), x = P.xDaHT(h2, t);
    return x < c.x ? { Q, t, x, wOut, UA, eps: e, bagnata: true } : { Q, t: P.tDaHX(h2, c.x), x: c.x, wOut, UA, eps: e, bagnata: false };
  }
  // resa con la temperatura di uscita dell'acqua imposta: si cerca la portata (Cw) che la dà
  function resaConUscita(mod, c, wOut) {
    const s = mod.tipo === "fredda" ? -1 : 1;
    if (!(s * (c.wIn - wOut) > 0) || !(s * (wOut - c.t) > 0)) return null;
    let lo = Math.log(mod.Cw * 1e-3), hi = Math.log(mod.Cw * 1e3);
    const f = (l) => { const r = resa(mod, { ...c, Cw: Math.exp(l) }); return r ? s * (r.wOut - wOut) : -1; };
    if (f(hi) < 0 || f(lo) > 0) return null;
    for (let i = 0; i < 80; i++) { const m = (lo + hi) / 2; if (f(m) < 0) lo = m; else hi = m; }
    const Cw = Math.exp((lo + hi) / 2), r = resa(mod, { ...c, Cw });
    return r && { ...r, Cw };
  }

  // ------------------------------------------------------------------ verifica di una batteria esistente (ε-NTU)
  // misure = { aria: { t1, x1, t2, x2?, m | V (m³/h) e rifV: "uscita" (predefinito) | "ingresso" }, acqua: { wIn, wOut, portata? (l/h) },
  //   p, fluido, verso: "controcorrente" | "incrociato", quotaAria?, base: "media" | "aria" | "acqua", tolleranza? (%), ranghi?, superficieFrontale? }
  // nuova = { t1?, x1?, V? | m? (altrimenti come oggi), wIn, wOut | portata (l/h; altrimenti come oggi), Qobiettivo? (kW), fluido?, senzaServono? }
  // → { ok, motivo?, avvisi, attuale: {…}, nuova: {…} | null, servono: { fattoreV, V, fattoreUA, ranghi } | null }
  function verifica(o) {
    const tipo = o.tipo === "fredda" ? "fredda" : "calda", M = o.misure, a = M.aria, w = M.acqua, p = M.p || 101325, avvisi = [];
    const verso = M.verso === "incrociato" ? "incrociato" : "controcorrente", q = quotaDi(M.quotaAria), s = tipo === "fredda" ? -1 : 1;
    const no = (motivo) => ({ ok: false, motivo, avvisi, attuale: null, nuova: null, servono: null });
    const haX2 = fin(a.x2), x1 = a.x1; let perCostruzione = false;
    if (![a.t1, x1, a.t2, w.wIn, w.wOut].every(fin)) return no("Mancano temperature dell'aria o dell'acqua.");
    if (!(s * (a.t2 - a.t1) > 0)) return no(tipo === "calda" ? "L'aria in uscita deve essere più calda di quella in ingresso." : "L'aria in uscita deve essere più fredda di quella in ingresso.");
    if (!(s * (w.wIn - w.wOut) > 0)) return no(tipo === "calda" ? "L'acqua in uscita deve essere più fredda di quella in ingresso." : "L'acqua in uscita deve essere più calda di quella in ingresso.");
    if (!(s * (w.wIn - a.t2) > 0) || !(s * (w.wOut - a.t1) > 0)) return no("Le temperature di aria e acqua si incrociano: una di quelle misurate non torna.");
    let x2 = tipo === "calda" ? x1 : (haX2 ? a.x2 : x1);
    if (tipo === "fredda" && haX2 && a.x2 > x1) { x2 = x1; if (a.x2 > x1 * 1.03) avvisi.push("L'umidità assoluta misurata in uscita è più alta di quella in ingresso: impossibile in una batteria fredda. Qui si calcola senza condensa; controlla l'igrometro."); }
    const mAria = fin(a.m) && a.m > 0 ? a.m : (a.V > 0 ? a.V / 3600 / (a.rifV === "ingresso" ? P.volume(a.t1, x1, p) : P.volume(a.t2, x2, p)) : null);
    const fl = acqua((w.wIn + w.wOut) / 2, M.fluido), CwMis = w.portata > 0 ? capacita(w.portata, fl) : null, dw = Math.abs(w.wIn - w.wOut);
    const h1 = P.entalpia(a.t1, x1), Qacqua = CwMis !== null ? CwMis * dw : null;
    // batteria fredda senza UR in uscita: l'umidità si ricava dalla potenza dell'acqua, se c'è
    if (tipo === "fredda" && !haX2 && mAria !== null && Qacqua !== null) {
      const x = P.xDaHT(h1 - Qacqua / mAria, a.t2);
      if (x < x1 && x > 0) { x2 = x; perCostruzione = true; avvisi.push("Umidità in uscita ricavata dalla potenza dell'acqua: in questo caso il bilancio aria/acqua torna per costruzione e non è una prova."); }
    } else if (tipo === "fredda" && !haX2) avvisi.push("Senza UR in uscita né portata d'acqua non si vede la condensa: la potenza calcolata è solo quella sensibile.");
    const dh = tipo === "calda" ? P.cpUmido(x1) * (a.t2 - a.t1) : h1 - P.entalpia(a.t2, x2);
    if (!(dh > 0)) return no("L'aria non cambia entalpia nel verso giusto: controlla temperature e umidità.");
    const Qaria = mAria !== null ? mAria * dh : null;
    if (Qaria === null && Qacqua === null) return no("Serve almeno una portata: quella dell'aria o quella dell'acqua.");
    const scarto = Qaria !== null && Qacqua !== null ? (Qaria - Qacqua) / ((Qaria + Qacqua) / 2) * 100 : null;
    const tol = fin(M.tolleranza) ? M.tolleranza : 10, chiude = scarto === null || perCostruzione ? null : Math.abs(scarto) <= tol;
    if (chiude === false) avvisi.push(`Il bilancio non chiude: l'aria dice ${n1(Qaria)} kW, l'acqua ${n1(Qacqua)} kW (${n1(Math.abs(scarto))} % di differenza, tollerato ${n1(tol)} %). Prima di usare la resa ripeti le misure, a partire dalle portate.`);
    if (scarto === null) avvisi.push("C'è una portata sola: il bilancio aria/acqua non si può controllare.");
    const base = Qaria === null ? "acqua" : Qacqua === null ? "aria" : (M.base === "aria" || M.base === "acqua" ? M.base : "media");
    const Q = base === "acqua" ? Qacqua : base === "aria" ? Qaria : (Qaria + Qacqua) / 2;
    // portate riportate alla stessa potenza: così il modello ridà esattamente le quattro temperature misurate
    const m = Q / dh, Cw = Q / dw, cp = P.cpUmido(x1), bagnata = tipo === "fredda" && x1 - x2 > 1e-6;
    let UA, eps, ntu, ntuAria = null, cs = null;
    if (bagnata) {
      const hw = hSat(w.wIn, p);
      cs = csMedio(w.wIn, w.wOut, p); eps = dh / (h1 - hw);
      ntu = h1 > hw ? ntuDa(eps, m * cs / Cw, verso) : null;
      if (ntu === null) return no("Con queste misure l'aria uscirebbe più fredda di quanto l'acqua permette: controlla UR, temperature e portate.");
      UA = ntu * m * (cp * q + cs * (1 - q));
      const adp = adpDi(a.t1, x1, a.t2, x2, p);
      if (adp) ntuAria = -Math.log(Math.max(0.01, Math.min(0.9, (a.t2 - adp.t) / (a.t1 - adp.t))));
    } else {
      const Ca = Q / Math.abs(a.t2 - a.t1);
      eps = (a.t2 - a.t1) / (w.wIn - a.t1); ntu = ntuDa(eps, Ca / Cw, verso);
      if (ntu === null) return no("Con queste misure la batteria renderebbe più del massimo possibile: controlla temperature e portate.");
      UA = ntu * Ca;
    }
    const mod = { tipo, verso, a: q, UAe: UA / q, UAi: UA / (1 - q), m, Cw, t: a.t1, wIn: w.wIn, ntuAria };
    const area = M.superficieFrontale > 0 ? M.superficieFrontale : null, vel = (mm, t, x) => (area ? mm * P.volume(t, x, p) / area : null);
    const attuale = { Qaria, Qacqua, Q, base, scarto, chiude, m, V: m * P.volume(a.t2, x2, p) * 3600, portataAcqua: litriOra(Cw, fl), eps, ntu, UA,
      lmtd: lmtd(a.t1, a.t2, w.wIn, w.wOut), bagnata, condensa: bagnata ? m * (x1 - x2) * 3600 : 0, x2, velocita: vel(m, a.t1, x1), cs };
    const out = { ok: true, avvisi, attuale, nuova: null, servono: null, modello: mod };
    const N = o.nuova;
    if (!N || !fin(N.wIn)) return out;
    const t1 = fin(N.t1) ? N.t1 : a.t1, xn = fin(N.x1) ? N.x1 : x1;
    const mN = N.m > 0 ? N.m : (N.V > 0 ? m * N.V / attuale.V : m);     // V nuova: stesso punto e stesso criterio della misurata
    const flN = acqua(fin(N.wOut) ? (N.wIn + N.wOut) / 2 : N.wIn, N.fluido || M.fluido);
    const calcola = (mm, k) => {
      const c = { m: mm, t: t1, x: xn, p, wIn: N.wIn, k };
      if (fin(N.wOut)) return resaConUscita(mod, c, N.wOut);
      const C = capacita(N.portata > 0 ? N.portata : attuale.portataAcqua, flN), r = resa(mod, { ...c, Cw: C });
      return r && { ...r, Cw: C };
    };
    const r = calcola(mN, 1);
    if (!r) { avvisi.push("Con le nuove temperature la batteria non può lavorare: l'acqua non è abbastanza " + (tipo === "calda" ? "calda" : "fredda") + " per quest'aria, o l'uscita dell'acqua chiesta non si raggiunge."); return out; }
    const lh = litriOra(r.Cw, flN), rap = lh / attuale.portataAcqua;
    out.nuova = { Q: r.Q, quota: r.Q / Q * 100, t2: r.t, x2: r.x, ur2: P.stato(r.t, { x: r.x }, p).ur, wOut: r.wOut, portataAcqua: lh, rapportoAcqua: rap,
      rapportoPerdita: Math.pow(rap, 1.75), UA: r.UA, eps: r.eps, bagnata: r.bagnata, condensa: r.bagnata ? mN * (xn - r.x) * 3600 : 0, m: mN, velocita: vel(mN, t1, xn) };
    if (rap > 1.3) avvisi.push(`Servono ${P.fisso(rap, 1)} volte l'acqua di oggi: la perdita di carico della batteria sale di circa ${P.fisso(out.nuova.rapportoPerdita, 1)} volte. Verifica pompa, tubazioni e valvola.`);
    if (rap < 0.4) avvisi.push("Con così poca acqua il moto nei tubi può diventare laminare: la resa vera può essere più bassa di quella calcolata.");
    if (area && r.bagnata && out.nuova.velocita > V_MAX_BAGNATA) avvisi.push(`Velocità frontale ${n1(out.nuova.velocita)} m/s con batteria che condensa: oltre circa 2,5 m/s serve un separatore di gocce.`);
    if (N.wIn < flN.tGelo + 3) avvisi.push(`Acqua a ${n1(N.wIn)} °C e fluido che gela a ${n1(flN.tGelo)} °C: rischio di gelo.`);
    // che cosa servirebbe per tornare alla potenza di oggi (o a quella chiesta): più aria, oppure più superficie (ranghi)
    if (N.senzaServono) return out;                                    // per l'incertezza basta la resa (conto più veloce)
    const ob = N.Qobiettivo > 0 ? N.Qobiettivo : Q, S = { Q: ob, fattoreV: null, V: null, t2V: null, velocitaV: null, fattoreUA: null, ranghi: null, t2UA: null };
    const cerca = (f, max) => {
      const g = (k) => { const z = f(k); return z ? z.Q : -1; };
      if (g(1) >= ob) return 1;
      if (g(max) < ob) return null;
      let lo = 1, hi = max;
      for (let i = 0; i < 60; i++) { const k = (lo + hi) / 2; if (g(k) < ob) lo = k; else hi = k; }
      return (lo + hi) / 2;
    };
    S.fattoreV = cerca((k) => calcola(mN * k, 1), 5);
    if (S.fattoreV !== null) { const z = calcola(mN * S.fattoreV, 1); S.V = attuale.V * mN / m * S.fattoreV; S.t2V = z.t; S.velocitaV = vel(mN * S.fattoreV, t1, xn); }
    S.fattoreUA = cerca((k) => calcola(mN, k), 20);
      // ranghi interi, per eccesso; entro 0,1 rango si arrotonda per difetto (meno dell'incertezza delle misure)
    if (S.fattoreUA !== null) { S.t2UA = calcola(mN, S.fattoreUA).t; S.ranghi = M.ranghi > 0 ? Math.ceil(M.ranghi * S.fattoreUA - 0.1) : null; }
    out.servono = S;
    return out;
  }

  const API = { acqua, lmtd, fredda, calda, verifica, efficacia, ntuDa, resa, hSat, csMedio, litriOra, capacita, mediaLog, QUOTA_ARIA, V_MAX_BAGNATA };
  radice.EUGENIO_BATTERIE = API;
  if (typeof module !== "undefined" && module.exports) module.exports = API;
})(typeof self !== "undefined" ? self : globalThis);
