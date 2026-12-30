"use strict";
// Condensa e muffa sulla superficie interna di una parete, ventilazione e vapore prodotto in casa: calcoli senza pagina
// (window.EUGENIO_CONDENSA, anche require in node). Gemello Python: fase14-trattamento-aria/aria/condensa.py.
//
//   fRsi = (Tsup − Te)/(Ti − Te)  da U:      R = 1/U − 0,13 (dalla superficie interna all'aria esterna), fRsi = R/(R + Rsi)
//                                 da misura: con T della parete, dell'aria interna e di quella esterna nello stesso momento
//   UR in superficie = pw/psat(Tsup); muffa oltre la soglia (80 %), condensa al 100 %
//   vapore: x interna di equilibrio = x esterna + G/ṁ (G kg/h di vapore, ṁ kg/h di aria secca ricambiata)
// Temperature °C, UR %, pressioni Pa, x kg/kg, G kg/giorno, volumi m³, ricambi 1/h. Formule dell'aria umida: psicro.js.
(function (radice) {
  const P = radice.EUGENIO_PSICRO || (typeof require === "function" ? require("./psicro.js") : null);
  const RSI_U = 0.13, RV = 461.5, SOGLIA = 80, MESI_ESTATE = [6, 7, 8, 9], TOLL_X = 1e-7;
  const fin = Number.isFinite;

  const fRsiDaU = (U, rsi) => { const R = 1 / U - RSI_U; return R > 0 ? R / (R + rsi) : 0; };
  const uDaFRsi = (f, rsi) => (f <= 0 ? 1 / RSI_U : f >= 1 ? 0 : 1 / (RSI_U + rsi * f / (1 - f)));
  // null se la differenza tra dentro e fuori è troppo piccola (meno di 3 K) per ricavarne qualcosa
  const fRsiDaMisura = (ti, tsup, te) => (Math.abs(ti - te) < 3 ? null : (tsup - te) / (ti - te));

  // la superficie in una condizione: { ti, ur, te, f, soglia }
  function superficie(o) {
    const s = fin(o.soglia) ? o.soglia : SOGLIA;
    const pw = o.ur / 100 * P.psat(o.ti), tsup = o.te + o.f * (o.ti - o.te);
    const tCondensa = P.tRugiadaPw(pw), tMuffa = P.tRugiadaPw(pw / (s / 100));
    const urSup = pw / P.psat(tsup) * 100, nec = (t) => (o.ti - o.te > 0.01 ? Math.max(0, (t - o.te) / (o.ti - o.te)) : null);
    return { tsup, pw, urSup, tCondensa, tMuffa, fMuffa: nec(tMuffa), fCondensa: nec(tCondensa), margineT: tsup - tMuffa,
      urMax: s * P.psat(tsup) / P.psat(o.ti), esito: urSup >= 100 ? "condensa" : urSup > s ? "muffa" : "tranquillo" };
  }

  // tre passi tipici dalla stessa partenza e quanto basterebbe con uno solo. { ti, ur, te, f, rsi, soglia, dT, dUR, isolante, lambda }
  function rimedi(o) {
    const s = fin(o.soglia) ? o.soglia : SOGLIA, a = superficie(o), dT = o.dT || 2, dUR = o.dUR || 10;
    const U = uDaFRsi(o.f, o.rsi), Uiso = U > 0 ? 1 / (1 / U + (o.isolante || 0.1) / (o.lambda || 0.035)) : 0;
    const caldo = superficie({ ...o, ti: o.ti + dT, ur: a.pw / P.psat(o.ti + dT) * 100 });
    const secco = superficie({ ...o, ur: Math.max(0, o.ur - dUR) });
    const isolato = superficie({ ...o, f: Uiso ? fRsiDaU(Uiso, o.rsi) : 1 });
    const tiBasta = o.f > 0 ? o.te + (a.tMuffa - o.te) / o.f : null;
    const uBasta = a.fMuffa !== null && a.fMuffa < 1 ? uDaFRsi(a.fMuffa, o.rsi) : null;
    const passi = [
      { chi: "scaldare", urSup: caldo.urSup, tsup: caldo.tsup, urDentro: a.pw / P.psat(o.ti + dT) * 100, basta: tiBasta },
      { chi: "ventilare", urSup: secco.urSup, tsup: secco.tsup, urDentro: Math.max(0, o.ur - dUR), basta: a.urMax },
      { chi: "isolare", urSup: isolato.urSup, tsup: isolato.tsup, urDentro: o.ur, basta: uBasta, U: Uiso },
    ];
    passi.forEach((x) => { x.guadagno = a.urSup - x.urSup; });
    let migliore = passi[0];
    for (const x of passi) if (x.guadagno > migliore.guadagno) migliore = x;
    return { partenza: a, U, passi, migliore: migliore.chi, soglia: s };
  }

  // media di T e della pressione di vapore per mese locale (NaN esclusi)
  function climaMensile(t, ur, mese) {
    const n = new Float64Array(13), st = new Float64Array(13), sp = new Float64Array(13);
    for (let i = 0; i < t.length; i++) {
      if (!(t[i] === t[i]) || !(ur[i] === ur[i])) continue;
      const m = mese[i]; n[m]++; st[m] += t[i]; sp[m] += ur[i] / 100 * P.psat(t[i]);
    }
    const out = [];
    for (let m = 1; m <= 12; m++) {
      const T = n[m] ? st[m] / n[m] : NaN, pw = n[m] ? sp[m] / n[m] : NaN;
      out.push({ mese: m, ore: n[m], t: T, pw, ur: n[m] ? Math.min(100, pw / P.psat(T) * 100) : NaN });
    }
    return out;
  }

  // media delle ultime `ore` ore valide (parete pesante: la superficie segue la media del giorno, non la singola ora)
  function mediaMobile(v, ore) {
    const n = v.length, out = new Float64Array(n);
    let s = 0, k = 0;
    for (let i = 0; i < n; i++) {
      if (v[i] === v[i]) { s += v[i]; k++; }
      if (i >= ore && v[i - ore] === v[i - ore]) { s -= v[i - ore]; k--; }
      out[i] = k && v[i] === v[i] ? s / k : NaN;
    }
    return out;
  }

  // aumento della pressione di vapore dentro casa per G kg/giorno con n ricambi l'ora di un volume V
  const deltaP = (G, V, n, ti) => G / 24 / (n * V) * RV * (ti + 273.15);

  // condizioni interne: inverno e estate { t, ur }, mesi d'estate; modo "produzione": l'UR viene dal vapore prodotto
  const stagione = (o, m) => ((o.mesiEstate || MESI_ESTATE).includes(m) ? o.estate : o.inverno);
  function interno(o, m, te, pe) {
    const c = stagione(o, m);
    if (o.modo !== "produzione") return { ti: c.t, pw: c.ur / 100 * P.psat(c.t) };
    const ti = Math.max(c.t, te);                        // senza raffrescamento dentro non fa più fresco che fuori
    return { ti, pw: Math.min(P.psat(ti), pe + deltaP(o.G, o.V, o.n, ti)) };
  }

  // rischio mese per mese (sulle medie) e ore l'anno (sulle ore).
  // { t, ur, mese, anni, f, inverno, estate, mesiEstate, modo, G, V, n, soglia, inerzia (ore) }
  function rischio(o) {
    const s = fin(o.soglia) ? o.soglia : SOGLIA, k = Math.max(1, Math.round(o.inerzia || 24)), N = o.t.length;
    const pe = new Float64Array(N);
    for (let i = 0; i < N; i++) pe[i] = o.t[i] === o.t[i] && o.ur[i] === o.ur[i] ? o.ur[i] / 100 * P.psat(o.t[i]) : NaN;
    const tm = mediaMobile(o.t, k), pm = mediaMobile(pe, 24);
    const ore = new Float64Array(13), mu = new Float64Array(13), co = new Float64Array(13);
    for (let i = 0; i < N; i++) {
      if (!(tm[i] === tm[i]) || !(pm[i] === pm[i])) continue;
      const m = o.mese[i], c = interno(o, m, tm[i], pm[i]), r = c.pw / P.psat(tm[i] + o.f * (c.ti - tm[i])) * 100;
      ore[m]++; if (r > s) mu[m]++; if (r >= 100) co[m]++;
    }
    const mesi = climaMensile(o.t, o.ur, o.mese).map((c) => {
      const m = c.mese;
      if (!c.ore) return { ...c, oreAnno: 0, oreMuffa: 0, oreCondensa: 0, sup: null };
      const d = interno(o, m, c.t, c.pw);
      return { ...c, ti: d.ti, urInt: d.pw / P.psat(d.ti) * 100, oreAnno: ore[m] / o.anni, oreMuffa: mu[m] / o.anni, oreCondensa: co[m] / o.anni,
        sup: superficie({ ti: d.ti, ur: d.pw / P.psat(d.ti) * 100, te: c.t, f: o.f, soglia: s }) };
    });
    const som = (q) => mesi.reduce((a, x) => a + x[q], 0);
    return { mesi, oreAnno: som("oreAnno"), oreMuffa: som("oreMuffa"), oreCondensa: som("oreCondensa") };
  }

  // ore in cui l'aria esterna ha meno vapore (asciuga) o più vapore (bagna) di quella interna. { t, ur, mese, anni, p, inverno, estate, mesiEstate }
  function ventilazione(o) {
    const xi = [NaN], vi = [NaN];
    for (let m = 1; m <= 12; m++) { const c = stagione(o, m), q = P.xDaUR(c.t, c.ur, o.p); xi.push(q); vi.push(P.volume(c.t, q, o.p)); }
    const ore = new Float64Array(13), a = new Float64Array(13), b = new Float64Array(13), sx = new Float64Array(13);
    for (let i = 0; i < o.t.length; i++) {
      if (!(o.t[i] === o.t[i]) || !(o.ur[i] === o.ur[i])) continue;
      const m = o.mese[i], xe = P.xDaUR(o.t[i], o.ur[i], o.p);
      ore[m]++; sx[m] += xe;
      if (xe < xi[m] - TOLL_X) a[m]++; else if (xe > xi[m] + TOLL_X) b[m]++;
    }
    const mesi = [];
    for (let m = 1; m <= 12; m++) {
      const xe = ore[m] ? sx[m] / ore[m] : NaN;
      mesi.push({ mese: m, ore: ore[m] / o.anni, asciuga: a[m] / o.anni, bagna: b[m] / o.anni, xe, xi: xi[m], grammiM3: (xi[m] - xe) * 1000 / vi[m] });
    }
    return { mesi };
  }

  // ricambio e litri al giorno in un mese. { G, V, ti, urMax, xe, p, nBase, nMax }
  function ricambio(o) {
    const xi = P.xDaUR(o.ti, o.urMax, o.p), v = P.volume(o.ti, xi, o.p), dx = xi - o.xe;
    const kg24 = (n) => n * o.V / v * 24;                                      // kg di aria secca al giorno
    const n = dx > TOLL_X ? o.G / dx / 24 * v / o.V : null;                    // ricambi l'ora necessari
    const usato = n === null ? o.nBase : Math.min(Math.max(n, o.nBase), Math.max(o.nMax, o.nBase));
    const litri = Math.max(0, o.G - kg24(usato) * dx);
    const xBase = o.xe + o.G / kg24(o.nBase), urBase = Math.min(100, P.pwDaX(xBase, o.p) / P.psat(o.ti) * 100);
    return { xi, n, portata: n === null ? null : n * o.V, usato, litri: litri < 1e-9 ? 0 : litri, urBase,
      esito: n === null ? "fuori-umido" : n <= o.nBase ? "basta" : n <= o.nMax ? "ventilare" : "deumidificare" };
  }

  // vapore prodotto in casa, kg al giorno: persone (ore e kg/h), pasti, docce, bucati stesi a settimana
  function vapore(o) {
    const v = { persone: o.persone * o.ore * o.kgOra, cucina: o.pasti * o.kgPasto, docce: o.docce * o.kgDoccia, panni: o.bucati / 7 * o.kgBucato };
    return { ...v, totale: v.persone + v.cucina + v.docce + v.panni };
  }

  const API = { RSI_U, RV, SOGLIA, MESI_ESTATE, fRsiDaU, uDaFRsi, fRsiDaMisura, superficie, rimedi, climaMensile, mediaMobile, deltaP, interno, rischio,
    ventilazione, ricambio, vapore };
  radice.EUGENIO_CONDENSA = API;
  if (typeof module !== "undefined" && module.exports) module.exports = API;
})(typeof self !== "undefined" ? self : globalThis);
