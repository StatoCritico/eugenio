"use strict";
// Cogenerazione › calcoli delle pagine cog-* (30/12/2026): spark spread, confronto con la pompa di calore, rischio prezzo, budget di
// dissipazione. Modulo senza DOM e senza rete, sopra i due motori chp_calcolo.js (ore, costi, emissioni) e car_calcolo.js (norme): qui non si
// riscrivono né la simulazione né le accise. **Nessun prezzo predefinito**: li scrive l'utente o vengono dai file che ha scaricato lui.
//
//  ingressi(cat, v, serie)          dai valori della pagina agli ingressi del motore (cat = dati/chp/campi.json)
//  spark(v, Pa, Pi, gas)            un kWh prodotto: valore, costi, spark spread lordo e netto in €/MWh (Pa, Pi in €/kWh)
//  pareggi(v, Pa, Pi)               prezzo dell'elettricità, del gas e quota di calore che azzerano il margine
//  sparkMesi(v, cal, Pa36, Pi36)    12 mesi × 3 fasce        sparkOre(v, cal, zonale, gasGiorno, { quotaFissa })  ora per ora
//  simula(ing, norme)               motore + avvisi          regimi, taglie, volumi    confronti rapidi
//  confronta(ing, norme, pdc)       oggi, cogeneratore, trigenerazione, pompa di calore, ibrido
//  rischio(ing, norme, { … })       tabella elettricità × gas, funzionamento fisso e regolazione rifatta
//  budgetCar(v, norme)              consuntivo + previsione, tre scenari d'inverno, limiti, curva oltre la soglia
(function (radice) {
  const CAR = radice.EUGENIO_CAR || (typeof require === "function" ? require("./car_calcolo.js") : null);
  const CHP = radice.EUGENIO_CHP || (typeof require === "function" ? require("./chp_calcolo.js") : null);
  const ORE = 8784, eNum = (x) => typeof x === "number" && Number.isFinite(x), num = (x, pre = 0) => (eNum(x) ? x : pre), somma = (v) => { let s = 0; for (const x of v) s += x || 0; return s; };
  const A_MANO = "Dati scritti a mano", TERMO = "Produzione termoelettrica", FG = 212.7204;            // g CO₂ per kWh di gas (PCI): ISPRA, 59,089 t/TJ
  const CONV_PCS = 0.0107;                                                                                  // MWh per Sm³ sul potere calorifico superiore (ARERA)

  // ================================================================== ingressi del motore
  // rendimenti a carico ridotto: stessa forma della taglia generica più vicina del catalogo
  function parziale(cat, kWe) {
    const g = ((cat.tabelle.find((t) => t.id === "modelli") || {}).righe_predefinite || []).filter((r) => r[1] > 0);
    if (!g.length) return { el: [1, 1, 1], th: [1, 1, 1], orerev: 40000 };
    const r = g.reduce((a, b) => (Math.abs(Math.log(b[1] / kWe)) < Math.abs(Math.log(a[1] / kWe)) ? b : a));
    return { el: [r[2] / r[4], r[3] / r[4], 1], th: [r[5] / r[7], r[6] / r[7], 1], orerev: r[11] };
  }
  // v: nomi di campi.json più kWe, etaE, etaT, xmin (frazioni) se la macchina è scritta a mano; le tre correzioni prudenti partono spente
  function ingressi(cat, v, serie = {}) {
    const q = { ...v }, modelli = {};
    if (eNum(v.kWe) && eNum(v.etaE) && eNum(v.etaT)) {
      const f = parziale(cat, v.kWe), m = v.Mod && Math.abs(v.Mod.kWe - v.kWe) < 1e-9 && Math.abs(v.Mod.el[2] - v.etaE) < 1e-9 && Math.abs(v.Mod.th[2] - v.etaT) < 1e-9 ? v.Mod : null;
      modelli[A_MANO] = { kWe: v.kWe, el: m ? m.el : f.el.map((k) => k * v.etaE), th: m ? m.th : f.th.map((k) => k * v.etaT), xmin: num(v.xmin, 0.5), eurkwe: 0, manut: num(v.ManutOverride), orerev: (m && m.orerev) || f.orerev };
      q.ModelloScelto = A_MANO; q.Scala = 1;
    }
    for (const c of PRUDENZA) if (q[c.id] !== "Sì") q[c.id] = "No";
    q.EtaCaldaieCHP = Math.round((num(q.EtaCaldaie, (cat.campi.find((c) => c.id === "EtaCaldaie") || {}).predefinito) - 0.03) * 1e6) / 1e6;      // vale solo se la correzione è accesa
    if (eNum(q.InvestOverride)) q.MetodoInvest = "importo a mano";
    q.OriginePrezzoImm = "a mano"; q.OriginePrezzoGas = "a mano";      // le medie sono già state fatte con il calendario dell'anno dei prezzi
    for (const k of ["Mod", "kWe", "etaE", "etaT", "xmin"]) delete q[k];
    const p = CHP.daCatalogo(cat, q, serie, { modelli });
    if (!eNum(v.ManutFissa)) p.ManutFissa = 0;
    if (!p.PrezzoCesF) p.PrezzoCesF = [null, null, null];
    if (q.IVAdet === undefined || q.IVAdet === null) p.IVAdet = CHP.ivaDetraibile(p.TipoSoggetto);
    return p;
  }
  const opzioni = (ing, senza = ["C2", "C3", "E3", "L7", "E1"]) => { const o = CHP.opzioniDaCampi(ing); for (const k of senza) delete o[k];
    // l'accumulo serve solo se la macchina lo riempie: senza, il cogeneratore segue l'ora e non avanza niente da mettere da parte
    if (ing.CapAcc > 0 && ing.SegueAccumulo !== "No") o.R5 = { attiva: true, CostoKWh: 0, SegueAccumulo: "Sì", Isteresi: 0.2, Volumi: [1] };
    return o; };
  const gira = (ing, norme, x = {}) => CHP.esegui({ ...ing, opz: { ...opzioni(ing), ...(x.opz || {}) } }, { norme, dettaglio: !!x.dettaglio, dimensionamento: false });

  // ================================================================== spark spread
  // costanti di costo con le regole del motore: v ha PCI, SC, accise, IVA (da campi.json e norme), PGchp, PGcald, etaE, etaT, u, EtaCaldaie, ManutOverride
  function spark(v, Pa, Pi = 0, gas = null) {
    const p = gas ? { ...v, ...gas } : v, c = CHP.costanti({ OlioKg: 0, OlioPrezzo: 0, AddizReg: 0, ...p }, num(p.ManutOverride)), qi = num(p.quotaImm), F = 1 / p.etaE;
    const valore = 1000 * ((1 - qi) * Pa * c.kEl + qi * Pi), costoGas = 1000 * CHP.costoGas(p, c, F, 1), calore = 1000 * p.u * p.etaT * F * c.CCal, man = 1000 * c.COM, co2 = num(p.PrezzoCO2) * FG / 1000 * (F - p.u * p.etaT * F / p.EtaCaldaie) * c.kEl;
    return { valore, gas: costoGas, calore, manutenzione: man, co2, lordo: valore - costoGas, netto: valore - costoGas + calore - man - co2, costo: costoGas - calore + man + co2, kEl: c.kEl };
  }
  function pareggi(v, Pa, Pi = 0) {
    const s = spark(v, Pa, Pi), qi = num(v.quotaImm), d = 0.01, s2 = spark(v, Pa, Pi, { PGchp: v.PGchp + d, PGcald: v.PGcald + d }), pend = (s.netto - s2.netto) / d;      // €/MWh persi per ogni €/Sm³ in più
    const el = qi < 1 ? (s.costo - 1000 * qi * Pi) / ((1 - qi) * s.kEl) : null, uPieno = v.u > 0 ? s.calore / v.u : spark({ ...v, u: 1 }, Pa, Pi).calore;
    return { elettricita: el, gas: pend > 1e-9 ? v.PGchp + s.netto / pend : null, quotaCalore: uPieno > 0 ? v.u - s.netto / uPieno : null, rapporto: el === null ? null : el / (v.PGchp / v.PCI * 1000) };
  }
  // Pa36 e Pi36 in €/kWh (mese × 3 + fascia); potenza in kW per i totali
  function sparkMesi(v, cal, Pa36, Pi36) {
    const celle = Pa36.map((x, i) => ({ mese: Math.floor(i / 3), fascia: i % 3, ore: cal.oreMF[i], ...spark(v, x, Pi36[i]) })), ore = somma(celle.map((c) => c.ore)), buone = celle.filter((c) => c.netto > 0);
    const media = (k) => celle.reduce((s, c) => s + c[k] * c.ore, 0) / ore;
    return { celle, ore, oreConvenienti: somma(buone.map((c) => c.ore)), medio: Object.fromEntries(["valore", "gas", "calore", "manutenzione", "co2", "lordo", "netto", "costo"].map((k) => [k, media(k)])),
      sempre: somma(celle.map((c) => c.netto * c.ore)) * num(v.kWe) / 1000, soloConvenienti: somma(buone.map((c) => c.netto * c.ore)) * num(v.kWe) / 1000 };
  }
  // zonale: 8.784 valori €/MWh; gasGiorno: 366 valori €/MWh sul PCS (facoltativo); quotaFissa: €/MWh oltre al prezzo di borsa sul kWh evitato
  function sparkOre(v, cal, zonale, gasGiorno, { quotaFissa = 0, CostoVendita = 0, GasSpread = 0, conv = CONV_PCS } = {}) {
    const netto = new Array(ORE).fill(null), valore = new Array(ORE).fill(null), costo = new Array(ORE).fill(null); let gas = null, g0 = -1, base = null, ultimo = null;
    if (gasGiorno) ultimo = gasGiorno.find(eNum);
    const s36 = new Float64Array(36), n36 = new Float64Array(36), ora = Array.from({ length: 12 }, () => Array.from({ length: 24 }, () => [0, 0]));
    for (let k = 0; k < ORE; k++) {
      if (!cal.valido[k]) continue;
      const g = Math.floor(k / 24);
      if (g !== g0) { g0 = g; if (gasGiorno) { if (eNum(gasGiorno[g])) ultimo = gasGiorno[g]; const x = ultimo * conv + GasSpread; gas = { PGchp: x, PGcald: x }; } base = spark(v, 0, 0, gas); }
      if (!eNum(zonale[k])) continue;
      const qi = num(v.quotaImm), va = (1 - qi) * (zonale[k] + quotaFissa) * base.kEl + qi * (zonale[k] - CostoVendita), n = va - base.costo, i = cal.mese[k] * 3 + cal.fascia[k];
      netto[k] = n; valore[k] = va; costo[k] = base.costo; s36[i] += n; n36[i]++; const o = ora[cal.mese[k]][k % 24]; o[0] += n; o[1]++;
    }
    const v0 = netto.filter((x) => x !== null), buone = v0.filter((x) => x > 0), kWe = num(v.kWe);
    return { netto, valore, costo, ore: v0.length, oreConvenienti: buone.length, medio: v0.length ? somma(v0) / v0.length : null, durata: [...v0].sort((a, b) => b - a), celle: Array.from(s36, (x, i) => (n36[i] ? x / n36[i] : null)),
      oraMese: ora.map((r) => r.map(([s, n]) => (n ? s / n : null))), sempre: somma(v0) * kWe / 1000, soloConvenienti: somma(buone) * kWe / 1000 };
  }

  // ================================================================== simulazione
  function simula(ing, norme) {
    const pr = CHP.prepara({ ...ing, opz: { ...opzioni(ing, ["C2", "E3", "E1"]) } }, norme), out = CHP.esegui(pr, { dettaglio: true, dimensionamento: false });
    let avvisi = [];
    try { avvisi = CHP.semafori(pr, out).filter((x) => !(out.InvTot > 0 ? [] : ["C7"]).includes(x.codice)); } catch (e) { avvisi = out.avvisi.map((a) => ({ ...a, titolo: a.codice })); }
    return { p: pr, out, avvisi, vista: CHP.vista(out) };
  }
  const righe = (r, x = {}) => ({ ore: r.TotOre, avviamenti: r.TotAvvii, E: r.TotEel / 1000, auto: r.TotAuto / 1000, imm: r.TotImm / 1000, utile: r.TotUtile / 1000, diss: r.TotDissip / 1000, caldaie: r.TotCaldaie / 1000, freddo: r.TotFreddo / 1000, EtaGlob: r.EtaGlob, PES: r.PES, CAR: r.CAR, CB: r.CB, risparmio: r.Risparmio, VAN: r.InvTot > 0 ? r.VAN : null, co2: r.CO2perFattore[TERMO] === undefined ? null : -r.CO2perFattore[TERMO], ...x });
  const tutti = (c) => Array.from({ length: 12 }, () => [c, c, c]);
  const NOMI_MODI = [["scambio zero", 1], ["segue l'elettricità", 2], ["segue il calore", 3], ["sempre a piena potenza", 4], ["economico, ora per ora", 6]];
  const regimi = (ing, norme) => NOMI_MODI.map(([nome, c]) => righe(gira({ ...ing, Codici: tutti(c) }, norme), { nome, codice: c }));
  const taglie = (ing, norme, scale = [0.25, 0.5, 0.75, 1, 1.25, 1.5, 2]) => scale.map((s) => { const r = gira({ ...ing, Scala: s }, norme); return righe(r, { scala: s, kWe: r.Pel_n, OreEq: r.OreEq }); });
  const volumi = (ing, norme, fattori = [0, 0.5, 1, 2, 4]) => (ing.CapAcc > 0 ? fattori.map((f) => righe(gira({ ...ing, CapAcc: ing.CapAcc * f }, norme), { fattore: f, kWh: ing.CapAcc * f })) : []);
  // le sole tre correzioni prudenti, spente in partenza; il confronto affiancato si calcola sempre con tutte e tre
  const PRUDENZA = [
    { id: "UsaRendReali", nome: "Rendimenti reali al 95 % di quelli di targa" },
    { id: "UsaMonostadio", nome: "Intercooler a un solo stadio: 8 % del calore perso se la mandata è di almeno 70 °C" },
    { id: "UsaCaldaieCHP", nome: "Caldaie meno efficienti con il cogeneratore acceso (3 punti in meno)" },
  ];
  const conPrudenza = (ing, si) => ({ ...ing, ...Object.fromEntries(PRUDENZA.map((c) => [c.id, si ? "Sì" : "No"])) });
  const affiancati = (ing, norme) => ({ targa: righe(gira(conPrudenza(ing, false), norme)), prudente: righe(gira(conPrudenza(ing, true), norme)) });

  // ================================================================== confronto tra alternative
  // pdc = { kWt, COP7, Tm, temperature: 8784 °C | null, COP medio se mancano le temperature, soloSeConviene, investimenti: { chp, tri, pdc, ibrido }, manutenzione €/anno }
  function copOra(pdc, T) {
    if (!eNum(T)) return pdc.COP;
    const Tm = num(pdc.Tm, 55), K = Tm + 273.15, eta = pdc.COP * Math.max(Tm - 7, 10) / K;             // rendimento di secondo principio dal punto di targa a 7 °C
    return Math.min(7, Math.max(1, eta * K / Math.max(Tm - T, 10)));
  }
  function pompa(pdc, p, c, cal, el, th) {                     // calore th da coprire → elettricità in più e calore che resta alle caldaie
    const E = new Array(ORE).fill(0), resto = Array.from(th); let q = 0, e = 0, spenta = 0;
    for (let k = 0; k < ORE; k++) {
      if (!cal.valido[k] || !(th[k] > 0)) continue;
      const cop = copOra(pdc, pdc.temperature ? pdc.temperature[k] : null), W = p.PrezzoAcqMF[cal.mese[k]][cal.fascia[k]] * c.kEl;
      if (pdc.soloSeConviene && W / cop > c.CCal) { spenta++; continue; }
      const x = Math.min(th[k], pdc.kWt); E[k] = x / cop; resto[k] = th[k] - x; q += x; e += E[k];
    }
    return { E, resto, calore: q, elettricita: e, COP: e > 0 ? q / e : null, oreSpenta: spenta, el: Array.from(el, (x, k) => x + E[k]) };
  }
  function confronta(ing, norme, pdc = null) {
    const senza = { ...ing, PotAss: 0 }, r0 = gira(senza, norme, { dettaglio: true }), L = r0.carichi, cal = r0.calendario, p = CHP.prepara({ ...ing, opz: opzioni(ing) }, norme), c = CHP.costanti(p, 0), inv = (pdc && pdc.investimenti) || {};
    // carichi già pronti ora per ora: il motore li prende così come sono
    const con = (x, el, th) => gira({ ...ing, ...x, ElMis: Array.from(el), ZeriMancanti: "No", MoltEl: 1, MoltTh: 1 }, norme, { dettaglio: true, opz: { R4: { attiva: true, OrigineCarico: "fabbisogno", QuotaPerdite: 0, FabbisognoTh: th, MisuraCalore: "centrale" } } });
    const man = num(pdc && pdc.manutenzione) * c.kEl, out = [];
    const dopo = (id, nome, r, x = {}) => out.push({ id, nome, costo: r.C_Post + num(x.extra), elettricita: r.C_ElPost + r.C_Vent + r.R_Imm, gas: r.C_GasPost + r.C_GasCHPm + r.C_GasCHPa, altro: r.C_AccPost + r.C_Man + r.C_Olio + r.C_Avv + num(r.C_ManAss) + num(r.C_Acqua) + num(r.C_CO2) + num(x.extra), certificati: r.R_TEE,
      co2: r.co2_post, tep: r.tep_post, prelievo: r.TotPrel / 1000, immissione: r.TotImm / 1000, gasSm3: r.GasPost + r.GasCHP, ore: r.TotOre, PES: r.PES, CAR: r.CAR, freddo: r.TotFreddo / 1000, investimento: x.inv, ...x.info });
    const prima = (id, nome, r, x = {}) => out.push({ id, nome, costo: r.C_Pre + num(x.extra), elettricita: r.C_ElPre, gas: r.C_GasPre, altro: r.C_AccPre + num(x.extra), certificati: 0, co2: r.co2_pre, tep: r.tep_pre, prelievo: r.TotCaricoEl / 1000, immissione: 0, gasSm3: r.GasPre, investimento: x.inv, ...x.info });
    prima("oggi", "Caldaia e rete, come oggi", r0, { inv: 0 });
    dopo("chp", "Cogeneratore", r0, { inv: inv.chp });
    if (ing.PotAss > 0 && somma([].concat(ing.FrigoMese || []).flat()) > 0) dopo("tri", "Trigenerazione: cogeneratore e assorbitore", gira(ing, norme), { inv: inv.tri });
    if (pdc && pdc.kWt > 0 && pdc.COP > 0) {
      const P = pompa(pdc, p, c, cal, L.el, L.th), rP = con({ Codici: tutti(5), PotAss: 0, CapAcc: 0 }, P.el, P.resto);
      prima("pdc", "Pompa di calore e caldaia", rP, { inv: inv.pdc, extra: man, info: { COP: P.COP, calorePdc: P.calore / 1000, elettricitaPdc: P.elettricita / 1000 } });
      // ibrido: la pompa prende il calore che il cogeneratore lascerebbe alle caldaie, poi il cogeneratore si regola sul carico nuovo
      const H = pompa(pdc, p, c, cal, L.el, r0.ore.caldaie), th = Array.from(L.th, (x, k) => x - (r0.ore.caldaie[k] - H.resto[k])), rH = con({ PotAss: 0 }, H.el, th);
      dopo("ibrido", "Cogeneratore e pompa di calore", rH, { inv: inv.ibrido, extra: man, info: { COP: H.COP, calorePdc: H.calore / 1000, elettricitaPdc: H.elettricita / 1000 } });
    }
    const o = out[0], n = p.Durata, att = p.Tasso === 0 ? n : (1 - (1 + p.Tasso) ** -n) / p.Tasso;
    for (const a of out) {
      a.risparmio = o.costo - a.costo; a.co2evitata = o.co2 - a.co2; a.tepRisparmiati = o.tep - a.tep;
      // guadagno semplice: risparmio uguale ogni anno per la durata scelta (certificati solo per gli anni di diritto), prezzi costanti, senza revisioni
      const anniT = Math.min(n, p.AnniTEE), attT = p.Tasso === 0 ? anniT : (1 - (1 + p.Tasso) ** -anniT) / p.Tasso;
      a.VAN = a !== o && eNum(a.investimento) ? (a.risparmio + a.certificati) * att - a.certificati * attT - a.investimento * c.kEl : null;
      a.ritorno = a !== o && eNum(a.investimento) && a.risparmio > 0 ? a.investimento * c.kEl / a.risparmio : null;
      // quanto deve cambiare il solo prezzo dell'elettricità (acquisto e immissione) perché costi come oggi
      const d = o.elettricita - a.elettricita; a.pareggioEl = a !== o && Math.abs(d) > 1e-6 ? ((a.costo - a.elettricita) - (o.costo - o.elettricita)) / d : null;
    }
    return { alternative: out, migliore: [...out].sort((a, b) => a.costo - b.costo)[0].id, durata: n, tasso: p.Tasso, p };
  }
  const trigenerazione = (ing, norme, quote = [0, 0.25, 0.5, 0.75, 1]) => { const m = Object.values(ing.DB || {}).length ? ing.Mod : null, Pth = m.kWe * num(ing.Scala, 1) * m.th[2] / m.el[2], cop = num(ing.COPass, 0.65); return quote.map((q) => righe(gira({ ...ing, PotAss: q * Pth * cop }, norme), { quota: q, kWf: q * Pth * cop })); };

  // ================================================================== rischio prezzo
  // x, y = moltiplicatori della sola componente energia; fissaEl (€/kWh) e fissaGas (€/Sm³) = parte che non segue il mercato (rete, oneri)
  function prezziA(p, x, y, { fissaEl = 0, fissaGas = 0, seguiImm = true } = {}) {
    const f = (v, k, fissa) => fissa + Math.max(0, v - fissa) * k, g = (v) => f(v, y, Math.min(fissaGas, v));
    return { ...p, PrezzoAcqMF: p.PrezzoAcqMF.map((r) => r.map((v) => f(v, x, Math.min(fissaEl, v)))), PrezzoCesMF: p.PrezzoCesMF.map((r) => r.map((v) => (seguiImm ? v * x : v))), PGcald: g(p.PGcald), PGchp: g(p.PGchp) };
  }
  function rischio(ing, norme, { passi = [-0.4, -0.2, 0, 0.2, 0.4], fissaEl = 0, fissaGas = 0, seguiImm = true, co2 = [0, 50, 100], coppie = [] } = {}) {
    const p = CHP.prepara({ ...ing, opz: opzioni(ing) }, norme), ctx = CHP.contesto(p), k = CHP.caso(p, { ...ctx, scenari: 1, tir: false }), o = { fissaEl, fissaGas, seguiImm }, q = { ...p, MARGINE: "Sì" }, ctxM = CHP.contesto(q);
    const fissoE = (x, y) => { const z = prezziA(p, x, y, o); return CHP.economia(z, k.R, k.mac, CHP.costanti(z, k.mn), k.mn, k.inv, k.car.CB, k.orerev, { opz: ctx.opz, scenari: 1, tir: false }); };
    const fisso = (x, y) => fissoE(x, y).Risparmio;
    const rif = (x, y) => { const z = prezziA(q, x, y, o), c = CHP.caso(z, { ...ctxM, invest: k.inv, man: k.mn, scenari: 1, tir: false }), f = fisso(x, y); return c.eco.Risparmio >= f ? { risparmio: c.eco.Risparmio, ore: c.R.T.on } : { risparmio: f, ore: k.R.T.on }; };
    // il risparmio a funzionamento fisso è lineare nei due moltiplicatori: S = a·x + b·y + c
    const s00 = fisso(1, 1), a = (fisso(1.5, 1) - s00) / 0.5, b = (fisso(1, 1.5) - s00) / 0.5, cost = s00 - a - b;
    const tab = passi.map((dx) => passi.map((dy) => ({ dx, dy, fisso: fisso(1 + dx, 1 + dy), ...(({ risparmio, ore }) => ({ rifatto: risparmio, ore }))(rif(1 + dx, 1 + dy)) })));
    const medio = (M, w) => { let s = 0, n = 0; for (let i = 0; i < 36; i++) { s += M[Math.floor(i / 3)][i % 3] * w[i]; n += w[i]; } return n ? s / n : 0; }, pe = medio(p.PrezzoAcqMF, k.R.A.el), pg = p.PGchp / p.PCI;
    const curva = []; for (let i = 0; i <= 40; i++) { const x = 0.2 + i * 0.045; curva.push({ x, fisso: a * x + b + cost, rifatto: rif(x, 1).risparmio }); }
    // con un costo della CO₂ sul gas in più rispetto a oggi (esempi, €/t)
    const conCO2 = co2.map((e) => ({ euroT: e, risparmio: s00 - (k.eco.GasCHP + k.eco.GasPost - k.eco.GasPre) * p.CO2gas / 1000 * e * k.c.kEl }));
    const forbice = { fisso: fisso(0.8, 1.2), ...rif(0.8, 1.2) };
    return { base: s00, ore: k.R.T.on, a, b, cost, pareggioEl: a > 0 ? -(b + cost) / a : null, pareggioGas: b < 0 ? -(a + cost) / b : null, linea: (y) => (a > 0 ? -(b * y + cost) / a : null), tabella: tab, passi, curva, conCO2, forbice, prezzoEl: pe * 1000, prezzoGas: pg * 1000, rapporto: pg > 0 ? pe / pg : null,
      coppie: coppie.map((z) => ({ ...z, fisso: a * z.x + b * z.y + cost, rifatto: rif(z.x, z.y).risparmio })), investimento: k.eco.InvTot };
  }
  // dai prezzi del file dell'utente: media di ogni mese divisa per la media dell'anno, per elettricità e gas
  function mesiPrezzo(cal, zonale, gas) {
    const f = (v, mesi, valido) => { const s = new Float64Array(12), n = new Float64Array(12); v.forEach((x, i) => { if (valido[i] && eNum(x)) { s[mesi[i]] += x; n[mesi[i]]++; } }); const m = Array.from(s, (x, i) => (n[i] ? x / n[i] : null)), t = somma(s) / somma(n); return m.map((x) => (x === null ? null : x / t)); };
    return { el: zonale ? f(zonale, cal.mese, cal.valido) : null, gas: gas ? f(gas, cal.meseG, cal.validoG) : null };
  }

  // ================================================================== budget di dissipazione
  // v = { kWe, etaE, etaT, AnnoCostruzione, AnnoEsercizio, Tensione, ZonaClima, TipoRecupero, PCI, mesiFatti (0-12), mesi: 12 × { E, Imm, H, D, gas (Sm³) } in MWh (consuntivo; per
  //       i mesi da fare solo E e H previsti), quotaBase, scenari: [{ id, nome, fattori: 12 }], r, dissipatoreKW, quotaImm (dei mesi da fare), oreMese: 12, PrezzoTEE }
  // Previsione a elettricità data: il calore prodotto e non richiesto si dissipa. **L'inverno critico è quello mite**: con meno calore richiesto c'è meno margine.
  function budgetCar(v, norme) {
    const p = { ...norme, AnnoCostruzione: v.AnnoCostruzione, AnnoEsercizio: v.AnnoEsercizio, Tensione: v.Tensione, ZonaClima: v.ZonaClima, TipoRecupero: v.TipoRecupero, MetodoC: v.MetodoC || "effettivo (macchina)", MetodoK: "per quote", TabPerditeCB: "DM 4/8/2011 all. VII" };
    const mac = { Pn: v.kWe, Pth: v.kWe * v.etaT / v.etaE }, sP = v.kWe < p.SogliaPiccolaKW ? p.SogliaPESpiccola : p.SogliaPESgrande, refEdi = (E, I) => CAR.refE(p, E > 0 ? Math.min(1, I / E) : 0).valore, RefH = CAR.refH(p), fatti = v.mesiFatti, r = num(v.r);
    const cons = v.mesi.slice(0, fatti).reduce((s, m) => ({ E: s.E + num(m.E), H: s.H + num(m.H), D: s.D + num(m.D), F: s.F + num(m.gas) * v.PCI / 1000, Imm: s.Imm + num(m.Imm) }), { E: 0, H: 0, D: 0, F: 0, Imm: 0 }), qPrev = eNum(v.quotaImm) ? v.quotaImm : cons.E > 0 ? cons.Imm / cons.E : 0;
    const Eprev = somma(v.mesi.slice(fatti).map((m) => num(m.E))), oreRimaste = eNum(v.oreRimaste) ? v.oreRimaste : Math.max(0, somma(v.oreMese.slice(fatti)) - Eprev * 1000 / v.kWe);
    const uno = (s) => {
      const mesi = v.mesi.map((m, i) => {
        if (i < fatti) return { E: num(m.E), H: num(m.H), D: num(m.D), F: num(m.gas) * v.PCI / 1000, fatto: true };
        const E = num(m.E), Q = E * v.etaT / v.etaE, H = Math.min(Q, num(m.H) * (num(v.quotaBase) + (1 - num(v.quotaBase)) * s.fattori[i])); return { E, H, D: Q - H, F: E / v.etaE, fatto: false };
      });
      const t = mesi.reduce((a, m) => ({ E: a.E + m.E, H: a.H + m.H, D: a.D + m.D, F: a.F + m.F }), { E: 0, H: 0, D: 0, F: 0 }), Imm = cons.Imm + qPrev * Eprev, car = CAR.carPes(p, mac, t.E, t.H, t.F, Imm);
      const b = CAR.budgetBisezione({ E: t.E, H: t.H, F: t.F, etaE: v.etaE, etaT: v.etaT, r, sogliaGlob: p.SogliaRendGlob, sogliaPES: sP, RefH, refEdi, Imm, qImm: qPrev, potenzaKW: v.kWe, oreRimaste, dissipatoreKW: eNum(v.dissipatoreKW) ? v.dissipatoreKW : null });
      let e = 0, h = 0, f = 0; const progressivo = mesi.map((m) => { e += m.E; h += m.H; f += m.F; return f > 0 ? (e + h) / f : null; });
      return { ...s, mesi, ...t, Imm, car, budget: b, progressivo, usato: t.D + b.oreInPiu.dissipati > 0 ? t.D / (t.D + b.oreInPiu.dissipati) : 0 };
    };
    const scenari = v.scenari.map(uno);
    // che cosa succede oltre il limite: elettricità qualificata, PES e certificati al crescere delle ore in più
    const medio = scenari[Math.floor(scenari.length / 2)], fine = Math.max(1, Math.min(oreRimaste * v.kWe / 1000, 2 * Math.max(medio.budget.oreInPiu.limiti["rendimento globale"] || 0, 0.05 * medio.E))), curva = [];
    for (let i = 0; i <= 60; i++) { const x = fine * i / 60, c = CAR.carPes(p, mac, medio.E + x, medio.H + r * x * v.etaT / v.etaE, medio.F + x / v.etaE, medio.Imm + qPrev * x); curva.push({ x, dissipati: x * (1 - r) * v.etaT / v.etaE, EtaGlob: c.EtaGlob, E_CHP: c.E_CHP, E: medio.E + x, PES: c.PES, CB: c.CB }); }
    const co2 = CAR.co2Specifica(medio.car.E_CHP, medio.H, medio.car.F_CHP, FG);
    return { scenari, consuntivo: cons, curva, oreRimaste, Eprev, sogliaGlob: p.SogliaRendGlob, sogliaPES: sP, RefH, co2, limiteCO2: p.LimiteCO2CAR, p };
  }
  // prezzo del kWh evitato sopra il quale conviene produrre buttando il calore (€/MWh, senza accisa elettrica: si paga comunque)
  function prezzoSoglia(v) {
    const c = CHP.costanti({ OlioKg: 0, OlioPrezzo: 0, AddizReg: 0, ...v }, num(v.ManutOverride)), k = v.RappDissip > 0 ? 1 - v.etaT / v.etaE * (1 - num(v.r)) / v.RappDissip : 1;
    return 1000 * (CHP.costoGas(v, c, 1 / v.etaE, 1) + c.COM - num(v.r) * v.etaT / v.etaE * c.CCal) / c.kEl / k;
  }
  // ore più care dei mesi che restano, dai prezzi caricati dall'utente (di un anno passato): quante superano la soglia e quanto valgono
  function oreMigliori(cal, zonale, { daMese, soglia, quotaFissa = 0, kWe, MWhe }) {
    const v = []; let presenti = 0;
    for (let k = 0; k < ORE; k++) if (cal.valido[k] && cal.mese[k] >= daMese && eNum(zonale[k])) { presenti++; const x = zonale[k] + quotaFissa; if (x > soglia) v.push(x); }
    v.sort((a, b) => b - a);
    const usabili = Math.min(v.length, Math.floor(num(MWhe, Infinity) * 1000 / kWe)), usa = v.slice(0, usabili);
    return { presenti, oltre: v.length, usate: usabili, prezzoMedio: usa.length ? somma(usa) / usa.length : null, minimo: usa.length ? usa[usa.length - 1] : null, margine: usa.reduce((s, x) => s + (x - soglia) * kWe / 1000, 0) };
  }

  const API = { A_MANO, TERMO, FG, CONV_PCS, ingressi, opzioni, gira, spark, pareggi, sparkMesi, sparkOre, simula, regimi, taglie, volumi, PRUDENZA, affiancati, copOra, confronta, trigenerazione, prezziA, rischio, mesiPrezzo, budgetCar, prezzoSoglia, oreMigliori };
  radice.EUGENIO_COG = API;
  if (typeof module !== "undefined" && module.exports) module.exports = API;
})(typeof self !== "undefined" ? self : globalThis);
