"use strict";
// Energia dell'edificio: fabbisogno, facciate e tetti, pompe di calore, solare termico (31/12/2026). Solo calcoli, senza DOM:
// lo usano edificio_pagine.js e le prove con node. Descrizione completa in fase5-sito/FORMULE_EDIFICI.md.
//
// Metodo di EuGEnio (decisione di Paolo, 31/12/2026): bilancio termico orario a due nodi (aria e strutture) sulle ore vere o
// sull'anno tipo del comune. NON è il calcolo delle UNI/TS 11300 né della UNI EN ISO 52016: è una stima, dichiarata come tale;
// il modulo privato delle norme UNI, quando ci sarà, si aggancia a parte (/api/analisi). Nessun prospetto UNI qui dentro:
// trasmittanze e apporti di partenza sono valori tipici scelti da EuGEnio, tutti modificabili.
(function (radice) {
  const GRAD = Math.PI / 180, SETTORI = ["N", "NE", "E", "SE", "S", "SO", "O", "NO"], ORA = 3600;
  const MESI = 12, RHO_C = 0.335;                       // Wh/(m³K) dell'aria a 20 °C
  const RSI = 0.13, RSE = 0.04;                         // m²K/W, resistenze delle superfici interna ed esterna (valori usuali)
  const FV = () => radice.EUGENIO_FV || (typeof require === "function" ? require("./fv_motore.js") : null);
  const CIELO = { tetto: 40, parete: 15 };              // W/m² persi in media verso il cielo (scelta di EuGEnio)
  const fin = (x) => typeof x === "number" && Number.isFinite(x);

  // ------------------------------------------------------------------ valori di partenza
  // Classi di epoca del Censimento ISTAT 2011 (variabili E8–E16). U in W/m²K, valori tipici di EuGEnio; n = ricambi per
  // infiltrazione (vol/h) con gli infissi di quel periodo; g = fattore solare del vetro.
  const EPOCHE = [
    { id: "E8", nome: "prima del 1919", fino: 1918, parete: 1.7, tetto: 1.8, pavimento: 1.4, finestra: 5.0, g: 0.85, n: 0.30 },
    { id: "E9", nome: "1919–1945", fino: 1945, parete: 1.6, tetto: 1.8, pavimento: 1.4, finestra: 5.0, g: 0.85, n: 0.30 },
    { id: "E10", nome: "1946–1960", fino: 1960, parete: 1.4, tetto: 1.7, pavimento: 1.4, finestra: 5.0, g: 0.85, n: 0.30 },
    { id: "E11", nome: "1961–1970", fino: 1970, parete: 1.2, tetto: 1.6, pavimento: 1.3, finestra: 5.0, g: 0.85, n: 0.25 },
    { id: "E12", nome: "1971–1980", fino: 1980, parete: 1.1, tetto: 1.4, pavimento: 1.2, finestra: 4.5, g: 0.80, n: 0.25 },
    { id: "E13", nome: "1981–1990", fino: 1990, parete: 0.8, tetto: 0.9, pavimento: 0.9, finestra: 3.3, g: 0.75, n: 0.20 },
    { id: "E14", nome: "1991–2000", fino: 2000, parete: 0.65, tetto: 0.7, pavimento: 0.8, finestra: 3.0, g: 0.75, n: 0.20 },
    { id: "E15", nome: "2001–2005", fino: 2005, parete: 0.55, tetto: 0.55, pavimento: 0.6, finestra: 2.6, g: 0.70, n: 0.15 },
    { id: "E16", nome: "dopo il 2005", fino: 9999, parete: 0.35, tetto: 0.32, pavimento: 0.35, finestra: 2.0, g: 0.60, n: 0.10 }];
  const epoca = (id) => EPOCHE.find((e) => e.id === id) || null;
  const epocaDaAnno = (a) => (fin(a) && a >= 1000 ? EPOCHE.find((e) => a <= e.fino) : null);
  // uso: apporti interni medi nelle ore d'uso e fuori (W/m² netto), aria di rinnovo nelle ore d'uso (vol/h), orario [dalle, alle)
  // ora locale, giorni a settimana, temperature di partenza, acqua calda (litri al giorno per m² netto a 45 °C)
  const USI = {
    residenziale: { apporti: 4, fuori: 2, rinnovo: 0.3, orario: [6, 23], giorni: 7, inverno: 20, attenuata: 17, estate: 26, acs: 1.4 },
    uffici: { apporti: 12, fuori: 1.5, rinnovo: 0.8, orario: [7, 19], giorni: 5, inverno: 20, attenuata: 16, estate: 26, acs: 0.2 },
    scuola: { apporti: 12, fuori: 1, rinnovo: 1.5, orario: [7, 17], giorni: 5, inverno: 20, attenuata: 15, estate: 26, acs: 0.2 },
    ospedale: { apporti: 9, fuori: 7, rinnovo: 2, orario: [0, 24], giorni: 7, inverno: 22, attenuata: 22, estate: 25, acs: 2.5 },
    commerciale: { apporti: 15, fuori: 2, rinnovo: 1, orario: [8, 20], giorni: 6, inverno: 19, attenuata: 15, estate: 26, acs: 0.2 },
    capannone: { apporti: 6, fuori: 1, rinnovo: 0.4, orario: [7, 18], giorni: 5, inverno: 17, attenuata: 12, estate: 28, acs: 0.1 },
    altro: { apporti: 6, fuori: 2, rinnovo: 0.5, orario: [7, 20], giorni: 6, inverno: 20, attenuata: 16, estate: 26, acs: 0.5 } };
  const MASSE = { leggera: 30, media: 60, pesante: 100 };        // Wh/(m²K) di capacità interna utile per m² netto
  const PERIODI = { A: [[12, 1], [3, 15]], B: [[12, 1], [3, 31]], C: [[11, 15], [3, 31]], D: [[11, 1], [4, 15]], E: [[10, 15], [4, 15]], F: null };   // DPR 74/2013, art. 4
  // coperture: assorbimento solare; il tetto verde aggiunge la resistenza e la massa del substrato e toglie calore evaporando
  const COPERTURE = {
    scura: { nome: "scura (guaina, coppi vecchi)", alfa: 0.85, dR: 0, evapora: 0 },
    media: { nome: "media (tegole, ghiaia)", alfa: 0.65, dR: 0, evapora: 0 },
    fredda: { nome: "tetto freddo (rivestimento riflettente)", alfa: 0.25, dR: 0, evapora: 0 },
    verde: { nome: "tetto verde estensivo", alfa: 0.75, dR: 0.35, evapora: 0.45 } };

  // ------------------------------------------------------------------ finestre: superfici per orientamento
  // parti: quelle di EUGENIO_EDIFICI.partiFacciate (corpo, settore, area, azimut); piani: { idCorpo: n }; F: parametri della facciata
  // { quota (0–0,9, per settore o unica) }. La quota vetrata si applica alle sole parti esposte.
  function superfici(parti, quote) {
    const out = Object.fromEntries(SETTORI.map((s) => [s, { lorda: 0, vetrata: 0, opaca: 0 }]));
    for (const p of parti) {
      const x = out[p.settore], q = quotaDi(quote, p.settore);
      x.lorda += p.area; x.vetrata += p.area * q; x.opaca += p.area * (1 - q);
    }
    return out;
  }
  const quotaDi = (q, s) => Math.min(0.9, Math.max(0, fin(q) ? q : q && fin(q[s]) ? q[s] : 0));
  // facciata parametrica: finestre di larghezza L e altezza H una ogni campata P su piani alti I → quota vetrata della parete
  function quotaFacciata({ larghezza, altezza, passo, interpiano }) {
    if (![larghezza, altezza, passo, interpiano].every((x) => fin(x) && x > 0)) return null;
    return Math.min(0.9, Math.min(larghezza, passo) * Math.min(altezza, interpiano) / (passo * interpiano));
  }

  // ------------------------------------------------------------------ sole ora per ora sulle superfici
  // superfici da colpire: [{ id, inclinazione, azimut, orizzonti: [profili di 72 angoli] }] → { id: Float32Array (W/m²) }.
  // La diretta conta per la quota dei punti che vedono il sole, la diffusa per il cielo visto in media.
  function soleOrario(clima, lat, lon, piani, { albedo = 0.2 } = {}) {
    const M = FV(), cl = M.completaClima(clima), n = cl.ghi.length, t0 = Date.parse(cl.inizio);
    const E = radice.EUGENIO_EDIFICI, out = {};
    const pr = piani.map((p) => {
      const o = p.orizzonti || [];
      out[p.id] = new Float32Array(n);
      return { ...p, o, svf: o.length ? o.reduce((s, h) => s + (E && E.cieloVisto ? E.cieloVisto(h, p.inclinazione, p.azimut) : 1), 0) / o.length : 1 };
    });
    for (let i = 0; i < n; i++) {
      const ghi = cl.ghi[i];
      if (!(ghi > 0)) continue;
      const dhi = fin(cl.dhi[i]) ? cl.dhi[i] : 0.3 * ghi, s = M.sole(new Date(t0 + (i - 0.5) * 3600000), lat, lon);
      if (s.altezza <= 0) continue;
      for (const p of pr) {
        const senza = M.trasponi(ghi, dhi, s, p.inclinazione, p.azimut, { albedo, fattoreCielo: p.svf, beam: false }).poa;
        const visti = p.o.length ? p.o.reduce((k, h) => k + (s.altezza > E.altezzaOrizzonte(h, s.azimut) ? 1 : 0), 0) / p.o.length : 1;
        out[p.id][i] = visti > 0 ? senza + visti * (M.trasponi(ghi, dhi, s, p.inclinazione, p.azimut, { albedo, fattoreCielo: p.svf, beam: true }).poa - senza) : senza;
      }
    }
    return out;
  }

  // ------------------------------------------------------------------ calendario
  // ora solare UTC+1 della metà dell'ora che finisce all'istante i; l'ora legale si trascura (dichiarato)
  function calendario(inizio, n) {
    const t0 = Date.parse(inizio), mese = new Uint8Array(n), ora = new Uint8Array(n), giorno = new Uint8Array(n), gma = new Uint16Array(n);
    for (let i = 0; i < n; i++) {
      const d = new Date(t0 + (i - 0.5) * 3600000 + 3600000);
      mese[i] = d.getUTCMonth(); ora[i] = d.getUTCHours(); giorno[i] = (d.getUTCDay() + 6) % 7; gma[i] = (d.getUTCMonth() + 1) * 100 + d.getUTCDate();
    }
    return { mese, ora, giorno, gma };
  }
  const nelPeriodo = (g, p) => { if (!p) return true; const a = p[0][0] * 100 + p[0][1], b = p[1][0] * 100 + p[1][1]; return a <= b ? g >= a && g <= b : g >= a || g <= b; };
  function mediaMobile(v, ore) {
    const o = new Float32Array(v.length), n = v.length; let s = 0;
    for (let k = 0; k < ore; k++) s += v[(n - ore + k + n) % n];
    for (let i = 0; i < n; i++) { s += v[i] - v[(i - ore + n) % n]; o[i] = s / ore; }
    return o;
  }

  // ------------------------------------------------------------------ bilancio orario
  // ed: { netta (m²), volume (m³ d'aria), superfici {settore: {vetrata, opaca}}, tetto (m²), pavimento (m²) }
  // inv: { U: {parete, tetto, pavimento, finestra}, g, telaio (quota di vetro), schermo (quota che passa con le schermature chiuse),
  //        ponti (maggiorazione delle U opache, 0–1), copertura (chiave di COPERTURE) o alfaTetto, alfaPareti, massa, infiltrazione (vol/h) }
  // uso: { apporti, fuori, rinnovo, orario, giorni, inverno, attenuata, estate, recupero (0–1), raffresca (bool), riscalda, periodo }
  // clima: { inizio, t[], ur[]? }, sole: { S: W/m²…, tetto: W/m² } da soleOrario
  function bilancio(ed, inv, uso, clima, sole) {
    const n = clima.t.length, cal = calendario(clima.inizio, n), cop = COPERTURE[inv.copertura] || COPERTURE.media;
    const alfaT = fin(inv.alfaTetto) ? inv.alfaTetto : cop.alfa, alfaP = fin(inv.alfaPareti) ? inv.alfaPareti : 0.6, mag = 1 + (inv.ponti || 0);
    const te = Float32Array.from(clima.t, (x, i) => (fin(x) ? x : fin(clima.t[i - 1]) ? clima.t[i - 1] : 10)), suolo = mediaMobile(te, Math.min(n, 90 * 24));
    const Af = Math.max(1, ed.netta), V = Math.max(1, ed.volume), vetro = SETTORI.map((s) => ed.superfici[s].vetrata), opaca = SETTORI.map((s) => ed.superfici[s].opaca);
    const Av = vetro.reduce((a, b) => a + b, 0), Ap = opaca.reduce((a, b) => a + b, 0);
    const Ut = 1 / (1 / inv.U.tetto + cop.dR), Hp = Ap * inv.U.parete * mag, Ht = ed.tetto * Ut * mag, Hg = ed.pavimento * inv.U.pavimento * 0.6, Hv = Av * inv.U.finestra;
    // Il pavimento verso il terreno vale il 60 % della sua U (il terreno attorno isola): scelta di EuGEnio, dichiarata
    const Hop = Hp + Ht + Hg, His = 15 * Af;                               // scambio aria–strutture: 3 m² di superfici per m² netto × 5 W/m²K
    const Hms = Hop > 0 ? 1 / Math.max(1 / Hop - 1 / His, 1e-9) : 0;       // dalle strutture all'esterno, così che in serie resti Hop
    const quota = Hop > 0 ? Hms / Hop : 0;                                 // sole assorbito fuori: come se scaldasse l'aria esterna (temperatura sole-aria)
    const Cm = (MASSE[inv.massa] || MASSE.media) * Af, Ca = Math.max(RHO_C * V * 5, 5 * Af);          // Wh/K: aria con mobili e finiture leggere
    const telaio = fin(inv.telaio) ? inv.telaio : 0.75, schermo = fin(inv.schermo) ? inv.schermo : 0.5;
    const Hinf = RHO_C * V * (inv.infiltrazione || 0), Hrin = RHO_C * V * (uso.rinnovo || 0), rec = Math.min(0.95, Math.max(0, uso.recupero || 0));
    // potenza dell'impianto: scritta dall'utente, altrimenti 1,3 volte la dispersione a regime con il freddo di progetto (la
    // ripresa del mattino non può chiedere potenza senza limite)
    const Htot = Hop + Hv + Hinf + Hrin * (1 - rec), tProg = fin(uso.tProgetto) ? uso.tProgetto : quantile(te, 0.004);
    const Pmax = fin(uso.potenza) && uso.potenza > 0 ? uso.potenza * 1000 : 1.3 * Htot * Math.max(5, uso.inverno - tProg);
    const z = () => new Array(MESI).fill(0), ris = { riscaldamento: z(), raffrescamento: z(), sole: z(), interni: z(), trasmissione: z(), ventilazione: z(), soleOpaco: z() };
    const caldo = new Float32Array(n), freddo = new Float32Array(n), ti = new Float32Array(n);
    const soleS = Object.fromEntries(SETTORI.map((s) => [s, { estate: 0, inverno: 0, anno: 0 }]));
    let Ti = uso.inverno, Tm = uso.inverno, oltre = 0, tettoMax = -99;
    const giro = (registra) => {
      for (let i = 0; i < n; i++) {
        const m = cal.mese[i], h = cal.ora[i], dentro = cal.giorno[i] < uso.giorni && h >= uso.orario[0] && h < uso.orario[1];
        const stagione = uso.riscalda !== false && nelPeriodo(cal.gma[i], uso.periodo), estate = !nelPeriodo(cal.gma[i], uso.periodo || [[10, 15], [4, 15]]);
        // sole dalle finestre: schermature chiuse con molto sole quando non serve calore
        let qs = 0, assorbP = -quota * Hp * RSE * CIELO.parete;
        for (let k = 0; k < 8; k++) {
          const I = sole[SETTORI[k]] ? sole[SETTORI[k]][i] : 0;
          if (I <= 0) continue;
          const sch = I > 200 && (estate || Ti > uso.estate - 1) ? schermo : 1, q = vetro[k] * telaio * inv.g * 0.9 * I * sch;     // 0,9: incidenza obliqua
          qs += q; assorbP += quota * opaca[k] * inv.U.parete * mag * RSE * alfaP * I;
          if (registra) { const s = soleS[SETTORI[k]]; s.anno += q; if (m >= 5 && m <= 8) s.estate += q; else if (m >= 10 || m <= 2) s.inverno += q; }
        }
        const It = sole.tetto ? sole.tetto[i] : 0, assorbT = quota * ed.tetto * Ut * mag * RSE * (alfaT * (1 - cop.evapora) * It - CIELO.tetto);
        const qi = Af * (dentro ? uso.apporti : uso.fuori);
        // free cooling: d'estate, se fuori è più fresco e dentro fa caldo, si aprono le finestre (2 vol/h in più)
        const aperte = estate && Ti > 24 && te[i] < Ti - 1 ? RHO_C * V * 2 : 0;
        const Hve = Hinf + (dentro ? Hrin * (1 - (estate && te[i] < Ti ? 0 : rec)) : 0) + aperte;
        const qa = 0.5 * qi + 0.1 * qs + (Hv + Hve) * te[i], qm = 0.5 * qi + 0.9 * qs + assorbP + assorbT + (Hms * ((Hp + Ht) * te[i] + Hg * suolo[i])) / (Hop || 1);
        // Eulero implicito a un'ora sui due nodi: [a11 a12; a21 a22][Ti Tm] = [b1 + Q; b2]
        const a11 = Ca + Hv + Hve + His, a22 = Cm + His + Hms, b1 = Ca * Ti + qa, b2 = Cm * Tm + qm, det = a11 * a22 - His * His;
        const libera = (b1 * a22 + His * b2) / det;
        let Q = 0;
        const obiettivo = dentro ? uso.inverno : uso.attenuata;
        if (stagione && libera < obiettivo) Q = Math.min((obiettivo * det - His * b2) / a22 - b1, Pmax);
        else if (estate && uso.raffresca && dentro && libera > uso.estate) Q = (uso.estate * det - His * b2) / a22 - b1;
        const T1 = ((b1 + Q) * a22 + His * b2) / det, M1 = (a11 * b2 + His * (b1 + Q)) / det;
        if (registra) {
          ti[i] = T1; if (Q > 0) { caldo[i] = Q; ris.riscaldamento[m] += Q; } else if (Q < 0) { freddo[i] = -Q; ris.raffrescamento[m] -= Q; }
          ris.sole[m] += qs; ris.interni[m] += qi; ris.soleOpaco[m] += assorbP + assorbT; ris.ventilazione[m] += Hve * (T1 - te[i]);
          // dal nodo delle strutture all'esterno, tolto il sole assorbito dalle superfici opache (contato a parte)
          ris.trasmissione[m] += Hv * (T1 - te[i]) + Hms * (M1 - ((Hp + Ht) * te[i] + Hg * suolo[i]) / (Hop || 1));
          if (estate && dentro && T1 > uso.estate + 0.05) oltre++;
          tettoMax = Math.max(tettoMax, te[i] + RSE * (alfaT * (1 - cop.evapora) * It - CIELO.tetto));              // superficie del tetto: 25 W/m²K verso l'aria
        }
        Ti = T1; Tm = M1;
      }
    };
    giro(false); giro(true);                                                  // il primo anno serve solo ad avviare le masse
    const k = (v) => v.map((x) => x / 1000), somma = (v) => v.reduce((a, b) => a + b, 0) / 1000;
    const anno = Object.fromEntries(Object.entries(ris).map(([q, v]) => [q, somma(v)]));
    return { mensile: Object.fromEntries(Object.entries(ris).map(([q, v]) => [q, k(v)])), anno, caldo, freddo, ti, te, cal,
      H: { pareti: Hp, tetto: Ht, pavimento: Hg, finestre: Hv, infiltrazione: Hinf, rinnovo: Hrin * (1 - rec) },
      regime: Htot * Math.max(0, uso.inverno - tProg) / 1000, tProgetto: tProg, Htot, potenza: Pmax / 1000,
      picco: { caldo: massimo(caldo) / 1000, freddo: massimo(freddo) / 1000 }, oltre, tettoMax, soleSettori: Object.fromEntries(Object.entries(soleS).map(([s, x]) => [s, { estate: x.estate / 1000, inverno: x.inverno / 1000, anno: x.anno / 1000 }])),
      perM2: { riscaldamento: anno.riscaldamento / Af, raffrescamento: anno.raffrescamento / Af } };
  }
  const quantile = (v, q) => { const o = Float32Array.from(v).sort(); return o[Math.min(o.length - 1, Math.max(0, Math.round(q * (o.length - 1))))]; };
  const massimo = (v) => { let m = 0; for (const x of v) if (x > m) m = x; return m; };

  // ------------------------------------------------------------------ dal calore utile ai consumi
  const GAS_PCS = 10.70;                                  // kWh/Smc sul potere calorifico superiore convenzionale (38,52 MJ/Smc)
  const GAS_PCI = 9.525;                                 // kWh/Smc sul potere calorifico inferiore (8.190 kcal/m³, ISPRA)
  // rendimento medio di stagione dell'impianto (generatore, distribuzione, regolazione), sul PCI
  const gasDaCalore = (kwh, eta) => kwh / (Math.max(0.1, eta) * GAS_PCI);

  // ------------------------------------------------------------------ acqua calda sanitaria
  function acquaCalda({ litri, tErogata = 45, tRete = null }, clima) {      // litri al giorno → W ora per ora (medie orarie)
    const n = clima.t.length, cal = calendario(clima.inizio, n), rete = mediaMobile(Float32Array.from(clima.t, (x) => (fin(x) ? x : 10)), Math.min(n, 60 * 24));
    const forma = [1, 1, 1, 1, 1, 2, 5, 8, 7, 5, 4, 4, 5, 5, 3, 3, 3, 4, 6, 8, 8, 6, 4, 2], tot = forma.reduce((a, b) => a + b, 0);
    const w = new Float32Array(n), tr = new Float32Array(n);
    for (let i = 0; i < n; i++) { tr[i] = fin(tRete) ? tRete : Math.max(5, Math.min(22, rete[i])); w[i] = litri * forma[cal.ora[i]] / tot * 1.163 * Math.max(0, tErogata - tr[i]); }
    return { w, tRete: tr, tErogata, annuo: w.reduce((a, b) => a + b, 0) / 1000 };
  }

  // ------------------------------------------------------------------ pompa di calore
  // Rendimento sul ciclo di Carnot tarato sul punto di catalogo (aria 7 °C, acqua 35 °C); temperature dei fluidi con salti fissi
  // (5 K al condensatore, 7 K all'evaporatore). Brina dall'umidità dell'aria, ora per ora; senza umidità vale il ripiego p.brina.
  const DT_COND = 5, DT_EVAP = 7;
  const carnot = (te, tw) => (tw + DT_COND + 273.15) / Math.max(10, tw + DT_COND - (te - DT_EVAP));
  // Brina: stessa formula e stessi valori di EUGENIO_PDC_BASE.brina (pdc_base.js), riscritta qui perché questa pagina non carica
  // psicro.js; tests/test_edifici_energia.py controlla che i numeri restino uguali. La superficie sta 8 K sotto l'aria; se è sotto
  // zero e l'aria è più umida della saturazione sul ghiaccio, l'acqua in più ghiaccia. → quota del calore preso dall'aria persa.
  const BRINA = { dT: 8, rendimento: 0.5, p: 101325 };
  const pSatura = (t) => { const T = t + 273.15; return Math.exp(t <= 0.01    // ASHRAE Fundamentals 2017, cap. 1: sul ghiaccio e sull'acqua [Pa]
    ? -5674.5359 / T + 6.3925247 - 0.009677843 * T + 0.00000062215701 * T * T + 0.0000000020747825 * T ** 3 - 9.484024e-13 * T ** 4 + 4.1635019 * Math.log(T)
    : -5800.2206 / T + 1.3914993 - 0.048640239 * T + 0.000041764768 * T * T - 0.000000014452093 * T ** 3 + 6.5459673 * Math.log(T)); };
  function perditaBrina(te, ur, p = BRINA.p) {
    const ts = te - BRINA.dT; if (!fin(te) || !fin(ur) || ts >= 0) return 0;
    const x = (pv) => 0.621945 * pv / (p - pv), dx = x(Math.min(100, ur) / 100 * pSatura(te)) - x(611.15 * Math.exp(22.452 * ts / (272.55 + ts)));
    return dx > 0 ? Math.min(0.5, 3600 * dx / (1.006 * BRINA.dT + 2834 * dx) * 0.093 / BRINA.rendimento) : 0;
  }
  const copSecco = (te, tw, p) => Math.max(1, Math.min(9, p.cop / carnot(7, 35) * carnot(te, tw)));
  // quota della resa persa per sbrinare; senza umidità: p.brina fra −5 e +5 °C (ripiego dichiarato)
  const quotaBrina = (te, tw, p) => (fin(p.ur) ? perditaBrina(te, p.ur, p.pressione) * (1 - 1 / copSecco(te, tw, p)) : te > -5 && te < 5 ? p.brina || 0 : 0);
  const copPdc = (te, tw, p) => Math.max(1, copSecco(te, tw, p) * (1 - quotaBrina(te, tw, p)));
  // potenza resa rispetto alla targa: −2,2 % per ogni grado sotto i 7 °C, −0,5 % per ogni grado di acqua oltre i 35 °C
  const potenzaRel = (te, tw) => Math.max(0.2, 1 + 0.022 * (Math.min(te, 20) - 7) - 0.005 * (tw - 35));
  const potenzaPdc = (te, tw, p) => potenzaRel(te, tw) * p.potenza * 1000 * (1 - quotaBrina(te, tw, p));
  // potenza di targa (7/35) che dà «kw» con il freddo di progetto e l'acqua a «mandata» °C, senza contare la brina
  const taglia = (kw, tProgetto, tw) => kw / potenzaRel(tProgetto, tw);
  // temperatura dell'acqua: retta climatica dal progetto (tProgetto → mandata) a 20 °C fuori (→ 25 °C), senza scendere sotto il minimo
  const mandata = (te, p) => { const k = Math.max(0, Math.min(1, (20 - te) / Math.max(1, 20 - p.tProgetto))); return Math.max(p.minima ?? 28, 25 + (p.mandata - 25) * k); };
  // p: { potenza (kW a 7/35), cop, mandata (°C al progetto), tProgetto, brina (ripiego senza umidità), pressione (Pa), limite (°C sotto cui si spegne), acsT, acs (bool) }
  function pompaCalore(caldo, acs, clima, p) {
    const n = caldo.length, cal = calendario(clima.inizio, n), z = () => new Array(MESI).fill(0);
    const r = { calore: z(), elettrica: z(), integrazione: z(), acs: z() }; let oreInt = 0, oreBrina = 0, oreSenzaUr = 0, oreFunz = 0, elRisc = 0, calRisc = 0, elAcs = 0, calAcs = 0;
    for (let i = 0; i < n; i++) {
      const te = clima.t[i], q = caldo[i], a = p.acs && acs ? acs.w[i] : 0;
      if (!(q > 0 || a > 0) || !fin(te)) continue;
      const pp = { ...p, ur: clima.ur ? clima.ur[i] : undefined }, m = cal.mese[i], spenta = fin(p.limite) && te < p.limite;
      let quota = 1, int = 0;                          // quota dell'ora già usata: prima l'acqua calda, poi il riscaldamento
      if (quotaBrina(te, 35, pp) > 0) oreBrina++; if (!fin(pp.ur)) oreSenzaUr++;
      if (a > 0) {
        const cap = spenta ? 0 : potenzaPdc(te, p.acsT, pp), d = Math.min(a, cap), e = d ? d / copPdc(te, p.acsT, pp) : 0;
        quota = cap ? 1 - d / cap : 0; int += a - d; r.elettrica[m] += e; r.acs[m] += d; elAcs += e; calAcs += d;
      }
      if (q > 0) {
        const tw = mandata(te, p), cap = spenta ? 0 : potenzaPdc(te, tw, pp) * quota, d = Math.min(q, cap), e = d ? d / copPdc(te, tw, pp) : 0;
        int += q - d; r.calore[m] += d; r.elettrica[m] += e; elRisc += e; calRisc += d;
      }
      if (quota < 1 || q > 0) oreFunz++;
      if (int > 1) { oreInt++; r.integrazione[m] += int; }
    }
    const k = (v) => v.map((x) => x / 1000), s = (v) => v.reduce((x, y) => x + y, 0) / 1000;
    const cal0 = calRisc / 1000, tot = s(r.calore) + s(r.acs) + s(r.integrazione);
    return { mensile: Object.fromEntries(Object.entries(r).map(([q, v]) => [q, k(v)])), calore: s(r.calore), acs: s(r.acs), elettrica: s(r.elettrica), integrazione: s(r.integrazione),
      scop: elRisc > 0 ? calRisc / elRisc : null, scopAcs: elAcs > 0 ? calAcs / elAcs : null, scopTotale: elRisc + elAcs > 0 ? (calRisc + calAcs) / (elRisc + elAcs) : null,
      copertura: tot > 0 ? (cal0 + s(r.acs)) / tot : null, oreIntegrazione: oreInt, oreBrina, oreSenzaUr, oreFunzionamento: oreFunz, bivalenza: bivalenza(caldo, clima, p) };
  }
  // temperatura di bivalenza: dove la retta del carico medio giornaliero incontra la potenza della macchina; null = copre tutto
  function rettaCarico(caldo, clima) {
    const x = [], y = [];
    for (let g = 0; (g + 1) * 24 <= caldo.length; g++) {
      let q = 0, t = 0, k = 0;
      for (let i = g * 24; i < (g + 1) * 24; i++) { q += caldo[i]; if (fin(clima.t[i])) { t += clima.t[i]; k++; } }
      if (q > 0 && k) { x.push(t / k); y.push(q / 24); }
    }
    if (x.length < 10) return null;
    const mx = x.reduce((a, b) => a + b, 0) / x.length, my = y.reduce((a, b) => a + b, 0) / y.length;
    let sxx = 0, sxy = 0; x.forEach((v, i) => { sxx += (v - mx) ** 2; sxy += (v - mx) * (y[i] - my); });
    return sxx > 0 ? { a: my - sxy / sxx * mx, b: sxy / sxx } : null;           // W = a + b·Te
  }
  function bivalenza(caldo, clima, p) {
    const c = rettaCarico(caldo, clima);
    if (!c || c.b >= 0) return null;
    for (let t = 15; t >= -25; t -= 0.25) if (c.a + c.b * t > potenzaPdc(t, mandata(t, p), { ...p, brina: 0 })) return t < quantile(Float32Array.from(clima.t, (v) => (fin(v) ? v : 10)), 0.001) ? null : t;
    return null;
  }

  // ------------------------------------------------------------------ solare termico per l'acqua calda
  // Collettore con la curva di efficienza (η0, a1, a2) e accumulo mescolato: η = η0 − a1·ΔT/G − a2·ΔT²/G; ora divisa in 4 passi.
  // s: { area (m² lordi), eta0, a1, a2, accumulo (litri), tMax, perdite (W/K; vuoto = stima dall'accumulo), tubi (quota persa) }
  function solareTermico(G, acs, clima, s) {
    const n = G.length, cal = calendario(clima.inizio, n), C = s.accumulo * 1.163, UA = fin(s.perdite) ? s.perdite : 0.16 * Math.sqrt(Math.max(50, s.accumulo)) , passi = 4;
    const z = () => new Array(MESI).fill(0), utile = z(), domanda = z(), raccolto = z(); let T = acs.tErogata - 10, buttato = 0, irr = 0;
    const giro = (reg) => {
      for (let i = 0; i < n; i++) {
        const m = cal.mese[i], te = fin(clima.t[i]) ? clima.t[i] : 10, g = G[i];
        if (reg) { domanda[m] += acs.w[i]; irr += g * s.area; }
        for (let k = 0; k < passi; k++) {
          const dt = 1 / passi;
          if (g > 30 && s.area > 0) {
            const d = T + 5 - te, q = s.area * (s.eta0 * g - s.a1 * d - s.a2 * d * Math.abs(d)) * (1 - (s.tubi ?? 0.1));
            if (q > 0) { const T1 = Math.min(s.tMax ?? 85, T + q * dt / C); if (reg) { raccolto[m] += (T1 - T) * C; buttato += q * dt - (T1 - T) * C; } T = T1; }
          }
          // prelievo: l'acqua di rete passa nell'accumulo e, se non basta, la scalda l'integrazione
          const w = acs.w[i] * dt, salto = acs.tErogata - acs.tRete[i];
          if (w > 0 && salto > 0) {
            const quota = Math.max(0, Math.min(1, (T - acs.tRete[i]) / salto)), e = w * quota; T -= e / C;
            if (reg) utile[m] += e;
          }
          T -= UA * (T - 18) * dt / C;
        }
      }
    };
    giro(false); giro(true);
    const k = (v) => v.map((x) => x / 1000), u = utile.reduce((a, b) => a + b, 0) / 1000, d = domanda.reduce((a, b) => a + b, 0) / 1000;
    return { mensile: { utile: k(utile), domanda: k(domanda), raccolto: k(raccolto) }, utile: u, domanda: d, copertura: d > 0 ? u / d : null, resa: s.area > 0 ? u / s.area : 0,
      efficienza: irr > 0 ? 1000 * u / irr : null, eccesso: buttato / 1000, irraggiamento: s.area > 0 ? irr / s.area / 1000 : 0 };
  }

  // ------------------------------------------------------------------ scenari di intervento
  // U dopo un cappotto: resistenza aggiunta spessore/λ. interventi: { cappotto: {cm, lambda}, tetto: {cm, lambda}, pavimento, finestre: {U, g}, recupero, copertura }
  const conIsolante = (U, cm, lambda) => 1 / (1 / U + cm / 100 / lambda);
  function applica(inv, uso, x) {
    const i = { ...inv, U: { ...inv.U } }, u = { ...uso };
    for (const k of ["parete", "tetto", "pavimento"]) if (x[k] && x[k].cm > 0) i.U[k] = conIsolante(inv.U[k], x[k].cm, x[k].lambda || 0.035);
    if (x.parete && x.parete.cm > 0) i.ponti = (inv.ponti || 0) / 2;
    if (x.finestre) { i.U.finestra = x.finestre.U; if (fin(x.finestre.g)) i.g = x.finestre.g; i.infiltrazione = Math.min(inv.infiltrazione || 0, 0.1); }
    if (fin(x.schermo)) i.schermo = x.schermo;
    if (x.copertura) { i.copertura = x.copertura; i.alfaTetto = null; }
    if (fin(x.recupero)) u.recupero = x.recupero;
    return { inv: i, uso: u };
  }

  // ------------------------------------------------------------------ conti economici semplici
  // flussi costanti; tasso reale
  function ritorno(costo, risparmio, { anni = 20, tasso = 0.06, contributi = [] } = {}) {       // contributi: [€ l'anno 1, …]
    let van = -costo, cum = -costo, semplice = null;
    for (let a = 1; a <= anni; a++) {
      const f = risparmio + (contributi[a - 1] || 0), prima = cum; cum += f; van += f / (1 + tasso) ** a;
      if (semplice === null && cum >= 0) semplice = a - 1 + (f > 0 ? -prima / f : 0);
    }
    return { van, semplice, netto: cum };
  }

  const X = { SETTORI, EPOCHE, USI, MASSE, PERIODI, COPERTURE, GAS_PCS, GAS_PCI, RSI, RSE, epoca, epocaDaAnno, superfici, quotaFacciata, soleOrario, calendario, nelPeriodo, mediaMobile, bilancio,
    gasDaCalore, acquaCalda, perditaBrina, copPdc, potenzaRel, potenzaPdc, taglia, mandata, pompaCalore, solareTermico, rettaCarico, bivalenza, quantile, conIsolante, applica, ritorno };
  radice.EUGENIO_ENERGIA = X;
  if (typeof module !== "undefined" && module.exports) module.exports = X;
})(typeof self !== "undefined" ? self : globalThis);
