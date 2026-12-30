"use strict";
// Recuperatori di calore a confronto, ora per ora (30/12/2026), pagina «Recuperatori e free cooling». Solo calcolo, senza DOM:
// window.EUGENIO_RECUPERATORI e module.exports; gemello Python fase14-trattamento-aria/aria/recuperatori.py (prove di parità in
// node). Le formule sono nel commento del gemello. Le ore di free cooling, la portata e la brina sono le stesse di
// aria_freecooling.js: con gli stessi dati «piastre» ed «entalpico» danno gli stessi numeri.
//
//   opzioni(o, p)                       opzioni complete e limitate
//   prepara(o, p)                       costanti per una pressione
//   ora(K, tipo, te, xe, he, f, r)      una sola ora (f: quota della portata nominale) → r
//   confronta(dati, o)                  { t, x, h, p, mese, ora, dow, anni } → { opzioni, comune, tipi: { piastre: {…}, … } }
//   economia(riassunto, voci)           euro all'anno, rientro, VAN
//   regolamento(d)                      controllo Reg. (UE) 1253/2014, voce per voce
(function (radice) {
  const P = radice.EUGENIO_PSICRO || (typeof require === "function" ? require("./psicro.js") : null);
  const TIPI = ["piastre", "sensibile", "entalpico", "batteria", "termo"];
  const NOMI = { piastre: "Piastre", sensibile: "Rotativo sensibile", entalpico: "Rotativo entalpico", batteria: "Doppia batteria", termo: "Termodinamico" };
  const K0 = 273.15, ORE_ANNO = 8766;
  const tutte = (v) => new Array(24).fill(v);
  const PREDEFINITI = {
    V: 3000, riferimento: 0, estate: { t: 26, ur: 50 }, inverno: { t: 20, ur: 40 }, tMandata: 16, tBilancio: 12, economizzatore: "entalpico", xMax: null,
    regolaBrina: "rugiada", tSoglia: -5, antigelo: "bypass", tPre: -5, etaV: 0.6,
    profilo: { feriali: tutte(1), festivi: tutte(1) }, esponente: 2, dPtot: 800,
    evaporativo: { attivo: false, eta: 0.8, spurgo: 0.5, dP: 40 },
    tipi: {
      piastre: { epsS: 0.73, epsL: 0, dP: 150, ausiliari: 0 },
      sensibile: { epsS: 0.75, epsL: 0, dP: 130, ausiliari: 0.1 },
      entalpico: { epsS: 0.75, epsL: 0.6, dP: 130, ausiliari: 0.1 },
      batteria: { epsS: 0.68, epsL: 0, dP: 180, ausiliari: 0, prevalenza: 150, etaPompa: 0.5 },
      termo: { dP: 120, ausiliari: 0, modo: "carnot", rendimento: 0.45, copMax: 7, dtCond: 8, dtEvap: 8, tInverno: 20, tEstate: 26,
        espMin: 2, espMax: 45, estMin: -15, estMax: 43, kWmax: null, curvaInverno: [[-7, 3], [2, 3.6], [7, 4.2]], curvaEstate: [[25, 5], [35, 3.8]] },
    },
  };
  const X_MAX_RIF = [26, 60];
  const RHO_CP_ACQUA = 3.9;                    // MJ/(m³·K), acqua con circa il 30 % di glicole
  const num = (v, d) => { if (v === null || v === undefined || v === "") return d; const n = Number(v); return Number.isFinite(n) ? n : d; };
  const lim = (v, a, b) => Math.min(b, Math.max(a, v));
  const profilo24 = (v) => { const a = Array.isArray(v) ? v : []; return tutte(0).map((_, i) => lim(num(a[i], 1), 0, 1)); };
  function curva(v, pred) {
    const c = (Array.isArray(v) ? v : []).filter((q) => Array.isArray(q) && Number.isFinite(q[0]) && Number.isFinite(q[1]) && q[1] >= 1).map((q) => [q[0], Math.min(q[1], 20)]);
    c.sort((a, b) => a[0] - b[0]);
    return c.length ? c : pred.map((q) => q.slice());
  }
  // valore della curva alla T esterna: retta fra i punti, costante oltre gli estremi
  function dallaCurva(c, t) {
    if (t <= c[0][0]) return c[0][1];
    for (let i = 1; i < c.length; i++) if (t <= c[i][0]) { const a = c[i - 1], b = c[i]; return b[0] === a[0] ? b[1] : a[1] + (b[1] - a[1]) * (t - a[0]) / (b[0] - a[0]); }
    return c[c.length - 1][1];
  }

  function opzioni(o, p) {
    o = o || {};
    const d = PREDEFINITI, est = o.estate || {}, inv = o.inverno || {}, ev = o.evaporativo || {}, pr = o.profilo || {}, xm = num(o.xMax, 0);
    const r = {
      V: lim(num(o.V, d.V), 0, 1e7), riferimento: lim(Math.round(num(o.riferimento, 0)), 0, 3),
      estate: { t: lim(num(est.t, d.estate.t), 10, 40), ur: lim(num(est.ur, d.estate.ur), 1, 100) },
      inverno: { t: lim(num(inv.t, d.inverno.t), 5, 35), ur: lim(num(inv.ur, d.inverno.ur), 1, 100) },
      tMandata: lim(num(o.tMandata, d.tMandata), 0, 35), tBilancio: lim(num(o.tBilancio, d.tBilancio), -30, 40),
      economizzatore: o.economizzatore === "temperatura" ? "temperatura" : "entalpico",
      xMax: xm > 0 ? xm : P.xDaUR(X_MAX_RIF[0], X_MAX_RIF[1], p),
      regolaBrina: o.regolaBrina === "soglia" ? "soglia" : "rugiada", tSoglia: lim(num(o.tSoglia, d.tSoglia), -40, 20),
      antigelo: o.antigelo === "preriscaldo" || o.antigelo === "nessuno" ? o.antigelo : "bypass", tPre: lim(num(o.tPre, d.tPre), -30, 15),
      etaV: lim(num(o.etaV, d.etaV), 0.05, 1),
      profilo: { feriali: profilo24(pr.feriali), festivi: profilo24(pr.festivi) },
      esponente: lim(num(o.esponente, d.esponente), 1, 3), dPtot: lim(num(o.dPtot, d.dPtot), 0, 5000),
      evaporativo: { attivo: ev.attivo === true, eta: lim(num(ev.eta, d.evaporativo.eta), 0, 1), spurgo: lim(num(ev.spurgo, d.evaporativo.spurgo), 0, 5), dP: lim(num(ev.dP, d.evaporativo.dP), 0, 2000) },
      tipi: {},
    };
    for (const k of TIPI) {
      const a = (o.tipi || {})[k] || {}, b = d.tipi[k], q = { dP: lim(num(a.dP, b.dP), 0, 5000), ausiliari: lim(num(a.ausiliari, b.ausiliari), 0, 1000) };
      if (k !== "termo") { q.epsS = lim(num(a.epsS, b.epsS), 0, 1); q.epsL = k === "entalpico" ? lim(num(a.epsL, b.epsL), 0, 1) : 0; }
      if (k === "batteria") { q.prevalenza = lim(num(a.prevalenza, b.prevalenza), 0, 2000); q.etaPompa = lim(num(a.etaPompa, b.etaPompa), 0.05, 1); }
      if (k === "termo") {
        q.modo = a.modo === "curva" ? "curva" : "carnot";
        for (const [c, mn, mx] of [["rendimento", 0.05, 1], ["copMax", 1, 20], ["dtCond", 0, 40], ["dtEvap", 0, 40], ["tInverno", 5, 45], ["tEstate", 5, 35],
          ["espMin", -20, 20], ["espMax", 25, 70], ["estMin", -40, 20], ["estMax", 20, 60]]) q[c] = lim(num(a[c], b[c]), mn, mx);
        const kw = num(a.kWmax, 0);
        q.kWmax = kw > 0 ? kw : null;
        q.curvaInverno = curva(a.curvaInverno, b.curvaInverno); q.curvaEstate = curva(a.curvaEstate, b.curvaEstate);
      }
      r.tipi[k] = q;
    }
    return r;
  }

  // elettricità in più per la perdita di carico del recuperatore sui due flussi, a portata piena (come freecooling)
  const potenzaVentilatore = (V, dP, eta) => 2 * (V / 3600) * dP / eta / 1000;
  // portata d'acqua della doppia batteria con capacità termica uguale a quella dell'aria (m³/h) e potenza della pompa (kW)
  function pompa(V, prevalenza, eta) {
    const mc = V / 3600 / P.volume(20, 0, 101325) * P.CPA, q = mc / (RHO_CP_ACQUA * 1000);
    return { portata: q * 3600, kW: q * prevalenza / eta };
  }

  function prepara(oIn, p) {
    const o = opzioni(oIn, p), E = o.estate, I = o.inverno, K = { o, p };
    K.xrE = P.xDaUR(E.t, E.ur, p); K.xrI = P.xDaUR(I.t, I.ur, p); K.trE = E.t; K.trI = I.t;
    K.hrE = P.entalpia(E.t, K.xrE); K.hrI = P.entalpia(I.t, K.xrI);
    K.vE = P.volume(E.t, K.xrE, p); K.vI = P.volume(I.t, K.xrI, p); K.vStd = P.RA * 293.15 / 101.325;
    // aria espulsa bagnata: si avvicina al bulbo umido lungo l'isoentalpica
    const e = o.evaporativo, tw = P.tBulboUmido(E.t, K.xrE, p);
    K.tEv = E.t - e.eta * (E.t - tw); K.xEv = Math.max(K.xrE, P.xDaHT(K.hrE, K.tEv));
    K.pVent = {}; K.pAus = {};
    for (const k of TIPI) { K.pVent[k] = potenzaVentilatore(o.V, o.tipi[k].dP, o.etaV); K.pAus[k] = o.tipi[k].ausiliari; }
    K.pompa = pompa(o.V, o.tipi.batteria.prevalenza, o.tipi.batteria.etaPompa);
    K.pAus.batteria += K.pompa.kW;
    K.pEv = (o.V / 3600) * e.dP / o.etaV / 1000;
    K.pTot = potenzaVentilatore(o.V, o.dPtot, o.etaV);
    // termodinamico, inverno: entalpia dell'aria espulsa in funzione della T di uscita (passo 0,1 K), da invertire
    const T = o.tipi.termo, n = Math.max(1, Math.round((I.t - T.espMin) / 0.1));
    K.esp = { t: [], h: [] };
    for (let i = 0; i <= n; i++) { const t = T.espMin + (I.t - T.espMin) * i / n; K.esp.t.push(t); K.esp.h.push(P.entalpia(t, Math.min(K.xrI, P.xSat(t, p)))); }
    K.qEvapMax = Math.max(0, K.hrI - K.esp.h[0]);
    return K;
  }
  function interpola(xs, ys, v) {
    const n = xs.length - 1;
    if (v <= xs[0]) return ys[0];
    if (v >= xs[n]) return ys[n];
    let a = 0, b = n;
    while (b - a > 1) { const m = (a + b) >> 1; if (xs[m] <= v) a = m; else b = m; }
    return ys[a] + (ys[b] - ys[a]) * (v - xs[a]) / (xs[b] - xs[a]);
  }
  const SALTO_MINIMO = 5;                      // K fra condensazione ed evaporazione: sotto, Carnot darebbe valori senza senso
  const PASSI = 12;
  // COP invernale: Tc = T di mandata + ΔT, Te = T dell'aria espulsa in uscita − ΔT; q kJ/kg ceduti all'aria esterna
  function termoInverno(K, te, xe, he, m) {
    const T = K.o.tipi.termo, tOut = T.tInverno;
    if (te >= tOut) return null;
    if (te < T.estMin || te > T.estMax) return { q: 0, cop: 0, fuori: true, limitato: false };
    const pieno = P.entalpia(tOut, xe) - he, max = T.kWmax && m > 0 ? T.kWmax / m : Infinity, tetto = Math.min(pieno, max);
    let q = tetto, cop = T.modo === "curva" ? dallaCurva(T.curvaInverno, te) : Math.min(4, T.copMax);
    for (let i = 0; i < PASSI; i++) {
      q = tetto;
      if (cop > 1) q = Math.min(tetto, K.qEvapMax / (1 - 1 / cop));
      if (T.modo === "curva") break;
      const tx = interpola(K.esp.h, K.esp.t, K.hrI - q * (1 - 1 / cop)), tc = tOut + T.dtCond, tv = tx - T.dtEvap;
      cop = Math.max(1, Math.min(T.copMax, T.rendimento * (tc + K0) / Math.max(SALTO_MINIMO, tc - tv)));
    }
    return { q, cop, fuori: false, limitato: q < pieno - 1e-9 };
  }
  // EER estivo: Te = T di mandata − ΔT, Tc = T dell'aria espulsa in uscita (scaldata dal condensatore) + ΔT
  function termoEstate(K, te, xe, he, m, tr, xr) {
    const T = K.o.tipi.termo, tOut = Math.min(T.tEstate, te);
    const pieno = he - P.entalpia(tOut, Math.min(xe, P.xSat(tOut, K.p)));
    if (!(pieno > 0)) return null;
    if (te < T.estMin || te > T.estMax) return { q: 0, cop: 0, fuori: true, limitato: false };
    const cp = P.cpUmido(xr), qcMax = Math.max(0, cp * (T.espMax - tr)), max = T.kWmax && m > 0 ? T.kWmax / m : Infinity, tetto = Math.min(pieno, max);
    let q = tetto, eer = T.modo === "curva" ? dallaCurva(T.curvaEstate, te) : Math.min(4, T.copMax);
    for (let i = 0; i < PASSI; i++) {
      q = Math.min(tetto, qcMax / (1 + 1 / eer));
      if (T.modo === "curva") break;
      const tc = tr + q * (1 + 1 / eer) / cp + T.dtCond, tv = tOut - T.dtEvap;
      eer = Math.max(1, Math.min(T.copMax, T.rendimento * (tv + K0) / Math.max(SALTO_MINIMO, tc - tv)));
    }
    return { q, cop: eer, fuori: false, limitato: q < pieno - 1e-9 };
  }

  // Una sola ora: scrive in r. kW se non detto altro.
  function ora(K, tipo, te, xe, he, f, r) {
    const o = K.o, T = o.tipi[tipo], raff = te > o.tBilancio, rif = o.riferimento;
    r.raff = raff; r.rec = 0; r.perso = 0; r.pre = 0; r.bypass = false; r.brina = false; r.residua = false; r.comp = 0; r.acqua = 0; r.evap = 0; r.evapOn = false;
    r.umida = false; r.umidaSempre = false; r.kgUmida = 0; r.sens = 0; r.max = 0; r.fuori = false; r.limitato = false;
    r.nessuno = 0; r.conBypass = 0; r.conPre = 0; r.energiaPre = 0;
    const v = rif === 0 ? P.volume(te, xe, K.p) : rif === 1 ? (raff ? K.vE : K.vI) : rif === 2 ? K.vStd : (1 + xe) / 1.2;
    const m = f * o.V / 3600 / v;
    r.m = m;
    if (raff) {
      const attivo = te <= o.tMandata || (o.economizzatore === "entalpico" ? he < K.hrE && xe <= o.xMax : te < K.trE);
      if (tipo === "entalpico" && T.epsL > 0 && xe < K.xrE) r.umidaSempre = true;
      if (attivo) { r.bypass = true; return r; }
      if (tipo === "termo") {
        const q = termoEstate(K, te, xe, he, m, K.trE, K.xrE);
        if (!q) { r.bypass = true; return r; }
        r.fuori = q.fuori; r.limitato = q.limitato; r.rec = m * q.q; r.comp = q.cop > 0 ? r.rec / q.cop : 0;
        return r;
      }
      let dh = he - P.entalpia(te + T.epsS * (K.trE - te), xe + T.epsL * (K.xrE - xe));
      if (o.evaporativo.attivo && T.epsL === 0) {
        const tO = te + T.epsS * (K.tEv - te), dhE = he - P.entalpia(tO, Math.min(xe, P.xSat(tO, K.p)));
        if (dhE > Math.max(0, dh)) {
          r.evapOn = true; r.evap = m * (dhE - Math.max(0, dh)); r.acqua = m * (K.xEv - K.xrE) * 3600 * (1 + o.evaporativo.spurgo);
          dh = dhE;
        }
      }
      if (dh > 0) {
        r.rec = m * dh;
        if (r.umidaSempre) { r.umida = true; r.kgUmida = m * T.epsL * (K.xrE - xe) * 3600; }
      } else r.bypass = true;
      return r;
    }
    if (!(te < K.trI)) return r;
    r.max = m * (P.entalpia(K.trI, xe) - he);
    if (tipo === "termo") {
      const q = termoInverno(K, te, xe, he, m);
      if (!q) return r;
      r.fuori = q.fuori; r.limitato = q.limitato; r.rec = m * q.q; r.comp = q.cop > 0 ? r.rec / q.cop : 0;
      return r;
    }
    const a = scambio(K, T, te, xe, he, true);
    r.brina = a.brina;
    r.nessuno = m * a.pieno; r.conBypass = m * a.by;
    let b = a, t1 = te;
    if (te < o.tPre) { t1 = o.tPre; const h1 = P.entalpia(t1, xe); r.energiaPre = m * (h1 - he); b = scambio(K, T, t1, xe, h1, true); }
    r.conPre = m * b.by;
    if (o.antigelo === "preriscaldo") { r.rec = r.conPre; r.pre = r.energiaPre; r.residua = b.brina; r.sens = m * b.sensBy; }
    else if (o.antigelo === "nessuno") { r.rec = r.nessuno; r.residua = a.brina; r.sens = m * a.sens; }
    else { r.rec = r.conBypass; r.sens = m * a.sensBy; }
    r.perso = r.nessuno - r.rec;
    return r;
  }
  // scambio invernale per kg d'aria: pieno e con il by-pass che tiene l'espulsione al limite della brina
  function scambio(K, T, te, xe, he) {
    const o = K.o, tr = K.trI, xr = K.xrI, eS = T.epsS, eL = T.epsL;
    const pieno = Math.max(0, P.entalpia(te + eS * (tr - te), xe + eL * (xr - xe)) - he), sens = P.entalpia(te + eS * (tr - te), xe) - he;
    let brina, tLim = 0;
    if (o.regolaBrina === "soglia") { brina = te < o.tSoglia; tLim = tr - eS * (tr - o.tSoglia); }
    else { const tx = tr - eS * (tr - te); brina = tx < 0 && tx < P.tRugiada(xr - eL * (xr - xe), K.p); }
    if (!brina) return { pieno, by: pieno, sens, sensBy: sens, brina };
    const e = Math.min(eS, Math.max(0, (tr - tLim) / (tr - te))), l = eS > 0 ? eL * e / eS : 0;
    return { pieno, by: Math.max(0, P.entalpia(te + e * (tr - te), xe + l * (xr - xe)) - he), sens, sensBy: P.entalpia(te + e * (tr - te), xe) - he, brina };
  }

  // fasce orarie dell'elettricità senza le festività infrasettimanali (0 = F1, 1 = F2, 2 = F3); dow 0 = lunedì
  function fascia(h, dow) {
    if (dow === 6) return 2;
    if (dow === 5) return h >= 7 && h < 23 ? 1 : 2;
    return h >= 8 && h < 19 ? 0 : (h === 7 || (h >= 19 && h < 23)) ? 1 : 2;
  }

  const MENSILI = ["kwhInverno", "kwhEstate", "kwhEl", "oreBypass", "oreBrina", "kwhPre", "acqua", "oreUmida"];
  function confronta(d, oIn, soloTipi) {
    const K = prepara(oIn, d.p), o = K.o, n = d.t.length, a = Math.max(d.anni, 1 / ORE_ANNO), tipi = soloTipi || TIPI, r = {};
    const S = {}, C = { oreValide: 0, oreAccesa: 0, ventPieno: 0, ventProfilo: 0, fasce: [0, 0, 0], quotaMedia: 0 };
    for (const k of tipi) {
      S[k] = { kwhInverno: 0, kwhEstate: 0, kwhPerso: 0, kwhPre: 0, oreBypass: 0, oreBrina: 0, oreBrinaResidua: 0, oreRecupero: 0, kwhVent: 0, kwhAus: 0, kwhComp: 0, kwhEvap: 0, oreEvap: 0,
        acqua: 0, oreUmida: 0, oreUmidaSempre: 0, kgUmida: 0, piccoInverno: 0, piccoEstate: 0, oreFuori: 0, oreLimitate: 0, compInverno: 0, compEstate: 0, _sens: 0, _max: 0,
        _nessuno: 0, _bypass: 0, _pre: 0, _energiaPre: 0, _orePre: 0, elInverno: 0, elEstate: 0, mensile: {} };
      for (const c of MENSILI) S[k].mensile[c] = new Array(12).fill(0);
    }
    for (let i = 0; i < n; i++) {
      const te = d.t[i], xe = d.x[i], he = d.h[i];
      if (!(te === te) || !(xe === xe) || !(he === he)) continue;
      C.oreValide++;
      const f = (d.dow[i] > 4 ? o.profilo.festivi : o.profilo.feriali)[d.ora[i]];
      C.ventPieno += K.pTot;
      if (!(f > 0)) continue;
      const g = Math.pow(f, o.esponente), mm = d.mese[i] - 1, fa = fascia(d.ora[i], d.dow[i]);
      C.oreAccesa++; C.quotaMedia += f; C.ventProfilo += K.pTot * g; C.fasce[fa]++;
      for (const k of tipi) {
        const s = S[k], M = s.mensile;
        ora(K, k, te, xe, he, f, r);
        let el = 0;
        if (r.rec > 0) {
          const ve = K.pVent[k] * g + (r.evapOn ? K.pEv * g : 0);
          s.oreRecupero++; s.kwhVent += ve; s.kwhAus += K.pAus[k]; s.kwhComp += r.comp;
          el = ve + K.pAus[k] + r.comp;
          if (r.raff) { s.kwhEstate += r.rec; M.kwhEstate[mm] += r.rec; s.compEstate += r.comp; s.elEstate += el; if (r.rec > s.piccoEstate) s.piccoEstate = r.rec; }
          else { s.kwhInverno += r.rec; M.kwhInverno[mm] += r.rec; s.compInverno += r.comp; s.elInverno += el; if (r.rec > s.piccoInverno) s.piccoInverno = r.rec; }
          M.kwhEl[mm] += el;
        }
        if (r.evapOn) { s.oreEvap++; s.kwhEvap += r.evap; s.acqua += r.acqua / 1000; M.acqua[mm] += r.acqua / 1000; }
        if (r.bypass) { s.oreBypass++; M.oreBypass[mm]++; }
        if (r.brina) { s.oreBrina++; M.oreBrina[mm]++; }
        if (r.residua) s.oreBrinaResidua++;
        s.kwhPerso += r.perso; s.kwhPre += r.pre; M.kwhPre[mm] += r.pre;
        if (r.umida) { s.oreUmida++; M.oreUmida[mm]++; s.kgUmida += r.kgUmida; }
        if (r.umidaSempre) s.oreUmidaSempre++;
        if (r.fuori) s.oreFuori++;
        if (r.limitato) s.oreLimitate++;
        s._sens += r.sens; s._max += r.max; s._nessuno += r.nessuno; s._bypass += r.conBypass; s._pre += r.conPre; s._energiaPre += r.energiaPre;
        if (r.energiaPre > 0) s._orePre++;
      }
    }
    const fuori = {};
    for (const k of tipi) {
      const s = S[k], q = { mensile: {} };
      for (const [c, v] of Object.entries(s)) if (c !== "mensile" && c[0] !== "_") q[c] = c.startsWith("picco") ? v : v / a;
      for (const c of MENSILI) q.mensile[c] = s.mensile[c].map((v) => v / a);
      q.kwhEl = q.kwhVent + q.kwhAus + q.kwhComp;
      q.kwhTot = q.kwhInverno + q.kwhEstate;
      q.rapporto = q.kwhEl > 0 ? q.kwhTot / q.kwhEl : NaN;
      q.efficienza = k !== "termo" && s._max > 0 ? s._sens / s._max : NaN;                      // stagionale, sensibile, inverno
      q.copInverno = q.compInverno > 0 ? q.kwhInverno / q.compInverno : NaN;
      q.eerEstate = q.compEstate > 0 ? q.kwhEstate / q.compEstate : NaN;
      q.antigelo = k === "termo" ? null : { nessuno: s._nessuno / a, bypass: s._bypass / a, preriscaldo: s._pre / a, energiaPre: s._energiaPre / a, orePre: s._orePre / a };
      fuori[k] = q;
    }
    return { opzioni: o, anni: a, pompa: K.pompa, aspirata: { t: K.tEv, x: K.xEv },
      comune: { ore: C.oreAccesa / a, oreValide: C.oreValide / a, ventPieno: C.ventPieno / a, ventProfilo: C.ventProfilo / a, portataMedia: C.oreAccesa ? C.quotaMedia / C.oreAccesa : 0,
        fasce: C.oreAccesa ? C.fasce.map((v) => v / C.oreAccesa) : [0, 0, 0] }, tipi: fuori };
  }
  // T esterna sotto la quale l'espulsione scende a 0 °C (regola «rugiada», senza by-pass)
  const tBrina = (o, tipo) => { const T = o.tipi[tipo]; return T && T.epsS > 0 ? (o.regolaBrina === "soglia" ? o.tSoglia : o.inverno.t - o.inverno.t / T.epsS) : null; };

  // ------------------------------------------------------------------ euro
  // voci: { caldo: €/kWh termico utile, freddo: €/kWh frigorifero utile, elettricita: €/kWh, acqua: €/m³, preriscaldo: €/kWh del
  // preriscaldo (null = come il caldo), manutenzione €/anno, investimento €, tasso (0,06), anni }. Manca un prezzo che serve → null.
  function economia(q, e) {
    const serve = (v, x) => (Math.abs(v) < 1e-9 ? 0 : Number.isFinite(x) ? v * x : NaN), c = (x) => (x === null || x === undefined ? NaN : x);
    const caldo = serve(q.kwhInverno, c(e.caldo)), freddo = serve(q.kwhEstate, c(e.freddo)), el = serve(q.kwhEl, c(e.elettricita)), acqua = serve(q.acqua, c(e.acqua));
    // il preriscaldo è calore che servirebbe comunque: pesa solo se il suo generatore costa più di quello dell'impianto
    const pre = e.preriscaldo === null || e.preriscaldo === undefined ? 0 : serve(q.kwhPre, e.preriscaldo - c(e.caldo)), man = num(e.manutenzione, 0);
    const netto = caldo + freddo - el - acqua - pre - man, ok = Number.isFinite(netto), I = num(e.investimento, NaN), r = num(e.tasso, 0.06), N = Math.round(num(e.anni, 15));
    const conI = ok && I >= 0, somma = r === 0 ? N : (1 - Math.pow(1 + r, -N)) / r;
    const z = (v) => (Number.isFinite(v) ? v : null);
    return { caldo: z(caldo), freddo: z(freddo), elettricita: z(el), acqua: z(acqua), preriscaldo: z(pre), manutenzione: man, netto: z(netto),
      rientro: conI && netto > 0 ? I / netto : null, van: conI ? netto * somma - I : null };
  }

  // ------------------------------------------------------------------ Regolamento (UE) 1253/2014, allegati II, III e IX
  const LIMITI = {
    2016: { eta: 0.67, etaFluido: 0.63, altro: [1200, 900], fluido: [1700, 1400], uni: 250, sec: 0, F: { completi: 0, medio: 160, fine: 200, entrambi: 360 } },
    2018: { eta: 0.73, etaFluido: 0.68, altro: [1100, 800], fluido: [1600, 1300], uni: 230, sec: -20, F: { completi: 0, medio: 150, fine: 190, entrambi: 340 } },
  };
  // d: { anno (immissione sul mercato), portata m³/h, soloResidenziale, direzione "bi"|"uni", tipo, eta (0–1 certificata), bypass, velocita (true, false o null),
  //      dpImm, dpEst Pa, etaImm, etaEst (0–1), filtri, sec, watt (per flusso) }
  function regolamento(d) {
    const V = num(d.portata, NaN), bi = d.direzione !== "uni", fluido = d.tipo === "batteria", righe = [], esci = (motivo) => ({ campo: "fuori", motivo, righe: [], esito: "fuori" });
    if (!(V > 0)) return { campo: "incerto", motivo: "Scrivi la portata nominale dell'unità.", righe: [], esito: "dati" };
    if (num(d.anno, 2018) < 2016) return esci("Le regole valgono per le unità immesse sul mercato dal 1° gennaio 2016.");
    if (d.tipo === "termo") return esci("Il regolamento esclude le unità con uno scambiatore e una pompa di calore per il recupero (art. 1, par. 2, lettera g): chiedi al costruttore come è classificata la tua.");
    if (d.watt !== null && d.watt !== undefined && d.watt !== "" && Number(d.watt) < 30) return esci("Sotto 30 W per flusso d'aria valgono solo gli obblighi di informazione.");
    const resid = V <= 250 || (V <= 1000 && d.soloResidenziale === true), L = LIMITI[num(d.anno, 2018) < 2018 ? 2016 : 2018];
    const si = (voce, v, norma) => righe.push({ voce, valore: v === true ? "sì" : v === false ? "no" : null, limite: "richiesto", esito: v === true ? "ok" : v === false ? "no" : "dati", norma });
    const all = resid ? "allegato II" : "allegato III";
    si("Ventilazione a più velocità o con variatore", d.velocita, all);
    if (bi) si("By-pass termico", d.bypass, all);
    if (resid) {
      const s = num(d.sec, NaN);
      righe.push({ voce: "Consumo specifico SEC, clima medio [kWh/(m²·anno)]", valore: Number.isFinite(s) ? s : null, limite: L.sec, verso: "max", decimali: 1, esito: Number.isFinite(s) ? (s <= L.sec ? "ok" : "no") : "dati", norma: all });
    } else {
      const eta = num(d.eta, NaN), min = fluido ? L.etaFluido : L.eta, q = V / 3600;
      if (bi) righe.push({ voce: "Efficienza termica certificata [%]", valore: Number.isFinite(eta) ? eta * 100 : null, limite: min * 100, verso: "min", decimali: 1, esito: Number.isFinite(eta) ? (eta >= min - 1e-9 ? "ok" : "no") : "dati", norma: all });
      const a = num(d.dpImm, NaN), b = num(d.dpEst, NaN), ea = num(d.etaImm, NaN), eb = num(d.etaEst, NaN);
      const sfp = bi ? a / ea + b / eb : a / ea;
      const bonus = Number.isFinite(eta) && eta >= min ? (eta - min) * 3000 : 0, base = fluido ? L.fluido : L.altro, F = L.F[d.filtri] || 0;
      const limite = !bi ? L.uni : Number.isFinite(eta) ? (q < 2 ? base[0] + bonus - 300 * q / 2 - F : base[1] + bonus - F) : NaN;
      const sa = Number.isFinite(sfp) && sfp >= 0, pronto = sa && Number.isFinite(limite);
      righe.push({ voce: "Potenza specifica interna SFPint [W/(m³/s)]", valore: sa ? sfp : null, limite: Number.isFinite(limite) ? limite : null, verso: "max", decimali: 0, esito: pronto ? (sfp <= limite + 1e-9 ? "ok" : "no") : "dati", norma: bi ? "allegati III e IX" : "allegato III" });
    }
    const esito = righe.some((r) => r.esito === "no") ? "no" : righe.some((r) => r.esito === "dati") ? "dati" : "ok";
    return { campo: resid ? "residenziale" : "non residenziale", motivo: "", righe, esito };
  }

  const API = { TIPI, NOMI, PREDEFINITI, MENSILI, LIMITI, RHO_CP_ACQUA, opzioni, prepara, ora, confronta, dallaCurva, potenzaVentilatore, pompa, tBrina, fascia, economia, regolamento };
  radice.EUGENIO_RECUPERATORI = API;
  if (typeof module !== "undefined" && module.exports) module.exports = API;
})(typeof self !== "undefined" ? self : globalThis);
