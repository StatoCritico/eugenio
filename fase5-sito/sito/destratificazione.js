"use strict";
// Destratificazione dei capannoni: calcolo senza DOM (window.EUGENIO_DESTRATIFICAZIONE, anche in node). Formule, fonti e
// limiti in fase14-trattamento-aria/FORMULE_DESTRATIFICAZIONE.md; gemello Python: aria/destratificazione.py.
// Unità: m, m², m³, °C, W/(m²·K), m³/h, W per le macchine, kWh per le energie, € scritti dall'utente.
(function (radice) {
  const CP = 1006, RA = 287.042, G = 9.81;          // aria: J/(kg·K), J/(kg·K), m/s²
  // gradiente tipico con freddo vero (ΔT dentro-fuori di 20 K), °C/m: [basso, proposto, alto]
  const SISTEMI = {
    aerotermi: { nome: "Aerotermi", g: [0.2, 0.5, 1.0], convettivo: true },
    generatori: { nome: "Generatori d'aria calda", g: [0.2, 0.5, 1.0], convettivo: true },
    radianti: { nome: "Radianti a soffitto (strisce, tubi)", g: [0.1, 0.2, 0.4], convettivo: false },
    pavimento: { nome: "Pavimento radiante", g: [0.05, 0.1, 0.2], convettivo: false },
    altro: { nome: "Altro o misto", g: [0.2, 0.4, 1.0], convettivo: true },
  };
  const DT_RIF = 20, INCERTEZZA_MISURA = 0.25;
  // potere calorifico inferiore (kWh per unità): valori correnti, modificabili nella pagina
  const COMBUSTIBILI = {
    gas: { nome: "Gas naturale", unita: "Sm³", pci: 9.52 },
    gpl: { nome: "GPL", unita: "kg", pci: 12.8 },
    gasolio: { nome: "Gasolio", unita: "litri", pci: 10 },
    pellet: { nome: "Pellet", unita: "kg", pci: 4.7 },
    elettrico: { nome: "Elettricità (pompa di calore)", unita: "kWh", pci: 1 },
    rete: { nome: "Teleriscaldamento", unita: "kWh", pci: 1 },
  };
  // macchine generiche: ordini di grandezza, nessun modello in commercio
  const MACCHINE = {
    piccoli: { nome: "Piccoli a soffitto", D: 0.8, Q: 5000, P: 100, h: 7.5, passo: 14, s: 100, gRes: 0.1, verso: "giu", getto: "aperto" },
    hvls: { nome: "Grandi a bassa velocità (HVLS)", D: 6, Q: 200000, P: 1100, h: 7, passo: 24, s: 30, gRes: 0.1, verso: "giu", getto: "concentrato" },
  };
  const K_GETTO = { concentrato: 7, aperto: 3.5 };   // costante del getto tondo libero; con alette che lo aprono: metà (ipotesi)
  const G_RES_SU = 0.25, PERDITE_AZIONAMENTO = 0.1, V_CORRENTE = 0.2;

  // quote e superfici: tetto piano (hColmo = hTrave) o a due falde con il colmo lungo la lunghezza
  function geometria(c) {
    const dh = Math.max(0, c.hColmo - c.hTrave), pianta = c.L * c.W;
    const copertura = c.L * 2 * Math.sqrt((c.W / 2) ** 2 + dh * dh), lucernari = copertura * c.lucernari / 100;
    const perimetro = 2 * (c.L + c.W);
    return { pianta, volume: pianta * (c.hTrave + dh / 2), copertura, lucernari, opaca: copertura - lucernari, perimetro,
      pareteBassa: perimetro * c.zr, pareteAlta: perimetro * (c.hTrave - c.zr), timpani: c.W * dh,
      zCopertura: c.hTrave + dh / 2, zTimpani: c.hTrave + dh / 3, zPareteAlta: (c.hTrave + c.zr) / 2 };
  }
  // dispersione = H·(Tb − Te) + K·g: H in W/K, K in W·m/K (ogni voce per la sua altezza media sopra la quota di riferimento)
  function coefficienti(c, p) {
    const q = geometria(c), rho = p / (RA * (c.tb + 273.15));
    const aria = c.ricambi * q.volume / 3600 * rho * CP;
    const H = { copertura: q.opaca * c.uCopertura, lucernari: q.lucernari * c.uLucernari, pareteAlta: (q.pareteAlta + q.timpani) * c.uPareteAlta,
      pareteBassa: q.pareteBassa * c.uPareteBassa, pavimento: q.pianta * c.uPavimento, aria };
    const K = { copertura: H.copertura * (q.zCopertura - c.zr), lucernari: H.lucernari * (q.zCopertura - c.zr),
      pareti: c.uPareteAlta * (q.pareteAlta * (q.zPareteAlta - c.zr) + q.timpani * (q.zTimpani - c.zr)), aria: aria * Math.max(0, c.zUscita - c.zr) };
    H.totale = H.copertura + H.lucernari + H.pareteAlta + H.pareteBassa + H.pavimento + H.aria;
    K.totale = K.copertura + K.lucernari + K.pareti + K.aria;
    return { H, K, rho };
  }
  // stratificazione misurata: gradiente fra le due quote, ΔT dentro-fuori della misura, forbice ±25 %
  function daMisura(m) {
    const g = (m.tAlto - m.tBasso) / (m.zAlto - m.zBasso);
    return { basso: g * (1 - INCERTEZZA_MISURA), tipico: g, alto: g * (1 + INCERTEZZA_MISURA), dtRif: m.tBasso - m.tEsterna };
  }
  // gradiente dell'ora: proporzionale al salto dentro-fuori, mai oltre il valore di riferimento; oppure costante
  const gradiente = (g, tb, te, dtRif, modello) => (modello === "costante" ? g : g * Math.min(1, Math.max(0, (tb - te) / dtRif)));

  // Ora per ora sulle ore di riscaldamento (te, mese 1–12): somme per anno medio. vent: { gRes, soglia, kW } o null
  function energia(te, mese, anni, c, p, strat, vent) {
    const { H, K } = coefficienti(c, p), app = c.apporti * c.L * c.W, dz = c.zAlto - c.zr;
    const M = () => new Array(12).fill(0);
    const m = { uniforme: M(), stratificato: M(), dopo: M(), elettrici: M() };
    let ore = 0, oreVent = 0, eccesso = 0, picco = 0, dtMax = 0, fatt = 0;
    for (let i = 0; i < te.length; i++) {
      const t = te[i];
      if (!(t < c.tb)) continue;                                   // anche le ore senza dato
      const g = gradiente(strat.g, c.tb, t, strat.dtRif, strat.modello), base = H.totale * (c.tb - t) - app;
      const s = Math.max(0, base + K.totale * g) / 1000;
      if (!(s > 0)) continue;
      const u = Math.max(0, base) / 1000, k = mese[i] - 1;
      const acceso = !!vent && g * dz >= vent.soglia && g > vent.gRes;
      const d = acceso ? Math.max(0, base + K.totale * vent.gRes) / 1000 : s;
      ore++;
      m.uniforme[k] += u; m.stratificato[k] += s; m.dopo[k] += d;
      eccesso += s - u; fatt += t;
      if (acceso) { oreVent++; m.elettrici[k] += vent.kW; }
      if (s > picco) picco = s;
      if (g * dz > dtMax) dtMax = g * dz;
    }
    const som = (v) => v.reduce((a, b) => a + b, 0) / anni, out = { mensile: {} };
    for (const k of Object.keys(m)) { out[k] = som(m[k]); out.mensile[k] = m[k].map((v) => v / anni); }
    const q = (x) => (K.totale > 0 ? eccesso / anni * x / K.totale : 0);
    return Object.assign(out, { ore: ore / anni, oreVentilatori: oreVent / anni, eccesso: eccesso / anni, risparmio: out.stratificato - out.dopo,
      quota: out.stratificato > 0 ? (out.stratificato - out.dopo) / out.stratificato : null, quotaEccesso: out.uniforme > 0 ? eccesso / anni / out.uniforme : null,
      parti: { copertura: q(K.copertura), lucernari: q(K.lucernari), pareti: q(K.pareti), aria: q(K.aria) }, picco, dtMax, teMedia: ore ? fatt / ore : null });
  }

  // Numero, disposizione, potenza e aria sulle persone per un tipo di macchina. gFreddo: gradiente con freddo vero
  function ventilatori(c, mac, ricambi, gFreddo) {
    const q = geometria(c), s = mac.s / 100, Qi = mac.Q * s, serve = ricambi * q.volume, nPortata = Math.max(1, Math.ceil(serve / Qi - 1e-9));
    let nx = Math.max(1, Math.ceil(c.L / mac.passo - 1e-9)), ny = Math.max(1, Math.ceil(c.W / mac.passo - 1e-9));
    const nPasso = nx * ny;
    while (nx * ny < nPortata) { if (c.L / nx >= c.W / ny) nx++; else ny++; }
    const n = nx * ny, px = c.L / nx, py = c.W / ny, A = Math.PI * mac.D * mac.D / 4, q3 = Qi / 3600, v = q3 / A;
    const pUno = mac.P * (s >= 1 ? 1 : PERDITE_AZIONAMENTO + (1 - PERDITE_AZIONAMENTO) * s ** 3);
    const vPiena = mac.Q / 3600 / A, rendimento = 2 * 1.2 * mac.Q / 3600 * vPiena * vPiena / mac.P;
    const x = mac.h - c.zr, giu = mac.verso !== "su", dT = Math.max(0, gFreddo * x), M = 2 * q3 * v;
    const spinta = G * dT / (c.tb + 273.15) * q3;
    const arrivo = giu ? (spinta > 0 ? 1.85 * M ** 0.75 / Math.sqrt(spinta) : Infinity) : null;
    let vSotto = null;
    if (giu) vSotto = arrivo <= x ? 0 : Math.min(1.4 * v, K_GETTO[mac.getto] * Math.sqrt(M) / x) * Math.sqrt(1 - (x / arrivo) ** 2);
    const macchie = giu ? Math.max(mac.D, 0.4 * x * K_GETTO.concentrato / K_GETTO[mac.getto]) : null;
    const punti = [];
    for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) punti.push([px * (i + 0.5), py * (j + 0.5)]);
    const avvisi = [];
    if (rendimento > 1) avvisi.push("macchina-impossibile"); else if (rendimento > 0.7) avvisi.push("macchina-dubbia");
    if (giu && arrivo <= x) avvisi.push("non-arriva");
    if (vSotto > V_CORRENTE) avvisi.push("corrente");
    if (mac.D > 0.5 * Math.min(px, py)) avvisi.push("troppo-vicini");
    if (mac.h > c.hColmo - 0.2) avvisi.push("troppo-alto");
    if (giu && mac.h < 0.8 * q.zCopertura) avvisi.push("ripresa-bassa");
    if (mac.h < 3) avvisi.push("troppo-basso");
    return { portataServe: serve, nPortata, nPasso, nx, ny, n, passoL: px, passoW: py, areaServita: px * py, portataUno: Qi, portata: Qi * n,
      ricambi: Qi * n / q.volume, pUno, kW: pUno * n / 1000, vDisco: v, rendimento, arrivo, vSotto, macchia: macchie, gRes: giu ? mac.gRes : Math.max(G_RES_SU, mac.gRes), punti, avvisi };
  }

  // Conto economico in moneta costante; con un dato mancante (null) il risultato che ne dipende è null
  function convenienza(e, eco) {
    const ha = (...v) => v.every((x) => typeof x === "number" && Number.isFinite(x));
    const comb = e.risparmio / eco.rendimento / eco.pci, r = { combustibile: comb, elettrici: e.elettrici };
    r.euroCalore = ha(eco.prezzo) ? comb * eco.prezzo : null;
    r.euroElettrici = ha(eco.prezzoEl) ? e.elettrici * eco.prezzoEl : null;
    r.netto = ha(r.euroCalore, r.euroElettrici, eco.manutenzione) ? r.euroCalore - r.euroElettrici - eco.manutenzione : null;
    r.rientro = ha(r.netto, eco.investimento) ? (r.netto > 0 ? eco.investimento / r.netto : Infinity) : null;
    const i = eco.tasso / 100;
    r.van = ha(r.netto, eco.investimento) ? r.netto * (i > 0 ? (1 - (1 + i) ** -eco.anni) / i : eco.anni) - eco.investimento : null;
    r.co2 = ha(eco.co2, eco.co2El) ? e.risparmio / eco.rendimento * eco.co2 - e.elettrici * eco.co2El : null;
    return r;
  }
  // I tre gradienti (basso, tipico, alto) per una macchina, e il gradiente di pareggio (VAN = 0)
  function analisi(te, mese, anni, c, p, strat, mac, imp, eco) {
    const V = ventilatori(c, mac, imp.ricambi, strat.tipico), vent = { gRes: V.gRes, soglia: imp.soglia, kW: V.kW };
    const uno = (g) => { const e = energia(te, mese, anni, c, p, { g, dtRif: strat.dtRif, modello: strat.modello }, vent); return { g, energia: e, conto: convenienza(e, eco) }; };
    const casi = { basso: uno(strat.basso), tipico: uno(strat.tipico), alto: uno(strat.alto) };
    let pareggio = null;
    if (casi.tipico.conto.van !== null) {
      let a = 0, b = 3;
      if (uno(b).conto.van > 0) { for (let k = 0; k < 24; k++) { const x = (a + b) / 2; if (uno(x).conto.van > 0) b = x; else a = x; } pareggio = b; } else pareggio = Infinity;
    }
    return { ventilatori: V, casi, pareggio };
  }
  const API = { SISTEMI, COMBUSTIBILI, MACCHINE, DT_RIF, INCERTEZZA_MISURA, V_CORRENTE, geometria, coefficienti, daMisura, gradiente, energia, ventilatori, convenienza, analisi };
  radice.EUGENIO_DESTRATIFICAZIONE = API;
  if (typeof module !== "undefined" && module.exports) module.exports = API;
})(typeof self !== "undefined" ? self : globalThis);
