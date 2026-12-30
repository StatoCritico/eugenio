"use strict";
// Trattamento aria › Verifica UTA esistente (30/12/2026): cinque verifiche indipendenti dalle misure fatte in centrale
// (batteria, stato dell'ambiente, recuperatore, quota di aria esterna, ventilatore), con l'incertezza degli strumenti.
// Moduli comuni: psicro.js, batterie_aria.js (ε-NTU), diagramma_aria.js, scelta_aria.js (passo 1, qui facoltativo).
//
// Parte pura (anche in node, prove di parità con fase14-trattamento-aria/aria/verifica.py): EUGENIO_ARIA_VERIFICA
//   ambiente(o), recuperatore(o), ariaEsterna(o), ventilatore(o), propaga(f, valori, incertezze)
// Unità: °C, UR %, m³/h, carichi in W, kW, Pa, ppm. Un risultato che non si può calcolare è null, mai 0.
(function (radice) {
  const P = radice.EUGENIO_PSICRO || (typeof require === "function" ? require("./psicro.js") : null);
  const B = radice.EUGENIO_BATTERIE || (typeof require === "function" ? require("./batterie_aria.js") : null);
  const fin = Number.isFinite, R0 = 2501;
  const n1 = (v) => P.fisso(v, 1);
  const DT_MINIMA = 8;                       // K fra ripresa ed esterna: sotto, le misure di temperatura dicono poco

  // Incertezza combinata (somma in quadratura, errori indipendenti): ogni valore si sposta di ± la sua incertezza e si rifà
  // il conto. f(valori) → oggetto di numeri (o null). Restituisce { chiave: ± } (null se il risultato non esiste o se si perde
  // spostando un valore in tutti e due i versi).
  function propaga(f, valori, incertezze) {
    const base = f(valori) || {}, som = {}, out = {};
    for (const k of Object.keys(base)) som[k] = fin(base[k]) ? 0 : null;
    for (const c of Object.keys(incertezze)) {
      const u = incertezze[c];
      if (!(u > 0) || !fin(valori[c])) continue;
      const a = f({ ...valori, [c]: valori[c] + u }) || {}, b = f({ ...valori, [c]: valori[c] - u }) || {};
      for (const k of Object.keys(som)) {
        if (som[k] === null) continue;
        const d = fin(a[k]) && fin(b[k]) ? (a[k] - b[k]) / 2 : fin(a[k]) ? a[k] - base[k] : fin(b[k]) ? base[k] - b[k] : null;
        som[k] = d === null ? null : som[k] + d * d;
      }
    }
    for (const k of Object.keys(som)) out[k] = som[k] === null ? null : Math.sqrt(som[k]);
    return out;
  }

  // ------------------------------------------------------------------ dalla mandata allo stato dell'ambiente (a regime)
  // o = { ts, us, V (m³/h alle condizioni di mandata), Qs, Ql (W, positivi se entrano in ambiente), p, tm?, um? (misurati in ambiente) }
  function ambiente(o) {
    const p = o.p || 101325;
    if (![o.ts, o.us, o.V, o.Qs, o.Ql].every(fin) || !(o.V > 0)) return null;
    const S = P.stato(o.ts, { ur: o.us }, p), m = o.V / 3600 / S.v, avvisi = [];
    const x = S.x + o.Ql / 1000 / (m * R0), cp = P.cpUmido(x), t = o.ts + o.Qs / 1000 / (m * cp);
    if (!(x > 0)) avvisi.push("L'umidità dell'ambiente risulterebbe negativa: il carico latente non torna con questa portata.");
    const A = x > 0 ? P.statoTX(t, x, p) : null;
    if (A && A.ur > 100) avvisi.push(`L'aria dell'ambiente supererebbe la saturazione (UR ${n1(A.ur)} %): con questa mandata si formerebbe condensa.`);
    if (Math.abs(t - o.ts) > 15) avvisi.push(`Fra mandata e ambiente ci sono ${n1(Math.abs(t - o.ts))} K: portata troppo piccola per questi carichi, o carichi da rivedere.`);
    const out = { m, xs: S.x, t: A ? t : null, x: A ? x : null, ur: A ? A.ur : null, h: A ? A.h : null, tdew: A ? A.tdew : null,
      R: o.Qs + o.Ql !== 0 ? o.Qs / (o.Qs + o.Ql) : null, reali: null, avvisi };
    if (fin(o.tm) && fin(o.um)) {            // stato misurato in ambiente → carichi che l'impianto sta vincendo davvero
      const M = P.stato(o.tm, { ur: o.um }, p);
      out.reali = { x: M.x, Qs: m * P.cpUmido(M.x) * (o.tm - o.ts) * 1000, Ql: m * (M.x - S.x) * R0 * 1000 };
    }
    return out;
  }

  // ------------------------------------------------------------------ recuperatore: efficienza dalle temperature misurate
  // o = { te esterna, tm mandata dopo il recuperatore, tr ripresa, tx espulsione?, ue, um, ur, ux (UR, facoltative),
  //   Vm, Vr (m³/h, nei canali di mandata e di ripresa; facoltative), targa? (%), p }
  // etaM = (tm − te)/(tr − te) (riferita alla mandata), etaR = (tr − tx)/(tr − te); eps = efficacia sulla portata minore;
  // etaB = efficienza riportata a portate uguali (stessa UA, controcorrente), da confrontare con la targa
  function recuperatore(o) {
    const p = o.p || 101325, avvisi = [];
    if (![o.te, o.tm, o.tr].every(fin)) return null;
    const dT = o.tr - o.te;
    if (Math.abs(dT) < 0.5) return null;
    const x = (t, u) => (fin(t) && fin(u) ? P.xDaUR(t, u, p) : null);
    const xe = x(o.te, o.ue), xm = x(o.tm, o.um), xr = x(o.tr, o.ur), xx = x(o.tx, o.ux);
    const etaM = (o.tm - o.te) / dT * 100, etaR = fin(o.tx) ? (o.tr - o.tx) / dT * 100 : null;
    const port = (V, t, xx1) => (V > 0 ? V / 3600 / P.volume(t, xx1 === null ? 0.006 : xx1, p) : null);
    const mm = port(o.Vm, o.tm, xm === null ? xe : xm), mr = port(o.Vr, o.tr, xr);
    const Cm = mm === null ? null : mm * P.cpUmido(xe === null ? 0.006 : xe), Cr = mr === null ? null : mr * P.cpUmido(xr === null ? 0.006 : xr);
    const rap = Cm !== null && Cr !== null ? Cm / Cr : null, r = rap === null ? 1 : rap;
    const eps = rap === null ? null : etaM * Math.max(1, rap);
    const ntu = etaM > 0 ? B.ntuDa(etaM / 100, r, "controcorrente") : null;
    const etaB = ntu === null ? null : ntu / (1 + ntu) * 100;
    const Qm = Cm === null ? null : Cm * (o.tm - o.te), Qr = Cr === null || etaR === null ? null : Cr * (o.tr - o.tx);
    const scarto = Qm !== null && Qr !== null && Qm * Qr > 0 ? (Qm - Qr) / ((Qm + Qr) / 2) * 100 : null;   // solo se il calore va nello stesso verso
    const dx = xr !== null && xe !== null ? xr - xe : null;
    const etaX = dx !== null && xm !== null && Math.abs(dx) > 0.0005 ? (xm - xe) / dx * 100 : null;
    const he = xe === null ? null : P.entalpia(o.te, xe), hr = xr === null ? null : P.entalpia(o.tr, xr);
    const etaH = he !== null && hr !== null && xm !== null && Math.abs(hr - he) > 2 ? (P.entalpia(o.tm, xm) - he) / (hr - he) * 100 : null;
    if (Math.abs(dT) < DT_MINIMA) avvisi.push(`Fra ripresa ed esterna ci sono solo ${n1(Math.abs(dT))} K: ripeti la misura in un giorno più freddo (o più caldo), con almeno ${DT_MINIMA}–10 K.`);
    if (etaM > 100 || etaM < 0) avvisi.push("La mandata è fuori dall'intervallo fra esterna e ripresa: impossibile per un recuperatore. Controlla i punti di misura (una batteria o il ventilatore in mezzo?).");
    if (etaR !== null && (etaR > 100 || etaR < 0)) avvisi.push("L'espulsione è fuori dall'intervallo fra esterna e ripresa: controlla il punto di misura.");
    if (rap !== null && (rap < 0.9 || rap > 1.1)) avvisi.push(`Portate sbilanciate: la mandata è ${n1(rap * 100)} % della ripresa. Il rapporto sulle temperature della mandata da solo ingannerebbe: guarda l'efficienza riportata a portate uguali.`);
    if (scarto !== null && Math.abs(scarto) > 15) avvisi.push(`I due lati non tornano: la mandata riceve ${n1(Qm)} kW, la ripresa ne cede ${n1(Qr)} (${n1(Math.abs(scarto))} % di differenza). Possibili cause: portate, trafilamenti, calore di un ventilatore, condensa nella ripresa.`);
    if (rap === null && etaR !== null && Math.abs(etaM - etaR) > 10) avvisi.push("I rendimenti dei due lati sono diversi: probabilmente le portate non sono uguali. Misurale per un confronto corretto con la targa.");
    const mancante = fin(o.targa) && etaB !== null && Cm !== null ? (o.targa - etaB) / 100 * Cm * Math.abs(dT) : null;
    return { etaM, etaR, rap, eps, etaB, Qm, Qr, scarto, etaX, etaH, xe, xm, xr, xx, dT, mancante, avvisi };
  }

  // ------------------------------------------------------------------ quota vera di aria esterna nella miscela
  // o = { tr, te, tm (ripresa, esterna, miscela), cr, ce, cm (CO₂ in ppm, facoltative), V? (m³/h della miscela), persone?, p }
  function ariaEsterna(o) {
    const q = (r, e, m) => (fin(r) && fin(e) && fin(m) && r !== e ? (r - m) / (r - e) * 100 : null);
    const fT = q(o.tr, o.te, o.tm), fC = q(o.cr, o.ce, o.cm), avvisi = [];
    if (fT !== null && Math.abs(o.tr - o.te) < DT_MINIMA) avvisi.push(`Fra ripresa ed esterna ci sono solo ${n1(Math.abs(o.tr - o.te))} K: con le temperature la quota non è affidabile. Usa la CO₂ o ripeti in un giorno più freddo.`);
    if (fC !== null && Math.abs(o.cr - o.ce) < 200) avvisi.push(`Fra ripresa ed esterna ci sono solo ${P.fisso(Math.abs(o.cr - o.ce), 0)} ppm di CO₂: con così poca differenza la misura non vale. Ripeti con i locali occupati.`);
    for (const [f, n] of [[fT, "La temperatura"], [fC, "La CO₂"]])
      if (f !== null && (f < 0 || f > 100)) avvisi.push(`${n} della miscela è fuori dall'intervallo fra ripresa ed esterna: una delle tre misure è sbagliata, o il punto di miscela non è ben mescolato.`);
    if (fT !== null && fC !== null && Math.abs(fT - fC) > 15) avvisi.push("Temperatura e CO₂ danno quote molto diverse: l'aria nel punto di miscela è probabilmente stratificata. Fai più letture su tutta la sezione.");
    const V = (f) => (f !== null && o.V > 0 && f >= 0 && f <= 100 ? o.V * f / 100 : null);
    const VT = V(fT), VC = V(fC), a = (v) => (v !== null && o.persone > 0 ? v / o.persone : null);
    return { fT, fC, VT, VC, aPersonaT: a(VT), aPersonaC: a(VC), avvisi };
  }

  // ------------------------------------------------------------------ SFP e rendimento del ventilatore
  // o = { Pel (kW), V (m³/h), dp? (Pa, prevalenza totale), ore? (h/anno), sfpRif? (kW/(m³/s)), t? (°C), p }
  function ventilatore(o) {
    if (!(o.Pel > 0) || !(o.V > 0)) return null;
    const p = o.p || 101325, q = o.V / 3600, sfp = o.Pel / q, avvisi = [];
    const Pu = o.dp > 0 ? q * o.dp / 1000 : null, eta = Pu === null ? null : Pu / o.Pel * 100;
    const m = q / P.volume(fin(o.t) ? o.t : 20, 0.007, p), dT = o.Pel / (m * P.cpUmido(0.007));
    if (eta !== null && eta > 100) avvisi.push("La potenza data all'aria supera quella elettrica: una delle misure è sbagliata.");
    else if (eta !== null && eta > 75) avvisi.push(`Rendimento complessivo ${n1(eta)} %: molto alto per ventilatore, trasmissione, motore e inverter insieme. Ricontrolla portata e prevalenza.`);
    else if (eta !== null && eta < 35) avvisi.push(`Rendimento complessivo ${n1(eta)} %: basso. Ventilatore lontano dal suo punto di lavoro, cinghie, motore sovradimensionato o misura da ripetere.`);
    const kWh = o.ore > 0 ? o.Pel * o.ore : null;
    const inPiu = o.sfpRif > 0 ? o.Pel - o.sfpRif * q : null;
    return { sfp, whm3: o.Pel * 1000 / o.V, Pu, eta, dT, kWh, inPiu, kWhInPiu: inPiu !== null && o.ore > 0 ? inPiu * o.ore : null, avvisi };
  }

  const API = { propaga, ambiente, recuperatore, ariaEsterna, ventilatore, DT_MINIMA };
  radice.EUGENIO_ARIA_VERIFICA = API;
  if (typeof module !== "undefined" && module.exports) module.exports = API;
  if (typeof document === "undefined") return;

  // =================================================================================================== la pagina
  const SA = window.EUGENIO_SCELTA_ARIA, GR = window.EUGENIO_GRAFICI, $ = (id) => document.getElementById(id);
  const meno = (s) => String(s).replace(/^-/, "−");
  const fmt = (v, d = 0) => (fin(v) ? meno(EUGENIO_NUMERI.formato(v, d)) : "—");
  function h(tag, cls, testo) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (testo !== undefined && testo !== null) e.textContent = testo;
    return e;
  }
  function el(tag, attrs, parent) {
    const e = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if ((k === "fill" || k === "stroke") && String(v).startsWith("var(")) e.style.setProperty(k, v); else e.setAttribute(k, v);
    }
    if (parent) parent.appendChild(e);
    return e;
  }
  const scrivi = (svg, x, y, t, o = {}) => { const e = el("text", { x, y, "font-size": 12, "text-anchor": "middle", fill: "var(--inchiostro)", ...o }, svg); e.textContent = t; return e; };

  // ---------------------------------------------------------------- strumenti: ± predefiniti (tipici di strumenti da campo)
  const STRUMENTI = {
    dT: { nome: "Temperature", u: "°C", pred: 0.5 }, dUR: { nome: "Umidità relativa", u: "punti %", pred: 3 },
    dV: { nome: "Portata d'aria", u: "% del valore", pred: 10, rel: true }, dW: { nome: "Portata d'acqua", u: "% del valore", pred: 5, rel: true },
    dC: { nome: "CO₂", u: "ppm", pred: 50 }, dP: { nome: "Potenza elettrica", u: "% del valore", pred: 3, rel: true },
    dp: { nome: "Prevalenza", u: "% del valore", pred: 5, rel: true },
  };
  // ---------------------------------------------------------------- campi: [chiave, etichetta, unità, esempio, min, max, strumento, facoltativo]
  const T = (k, n, v, f) => [k, n, "°C", v, -40, 120, "dT", f], U = (k, n, v, f) => [k, n, "%", v, 0, 100, "dUR", f];
  const VA = (k, n, v, f) => [k, n, "m³/h", v, 10, 1e6, "dV", f];
  const N = (c) => { c[6] = null; return c; };         // condizione da provare, non misurata: niente incertezza dello strumento
  const FLUIDI = [["nessuno", "Acqua"], ["etilenico", "Acqua e glicole etilenico"], ["propilenico", "Acqua e glicole propilenico"]];
  const campiBatteria = (c) => [
    { titolo: "Aria, oggi", campi: [T("t1", "Prima della batteria", c ? 10 : 28), U("u1", "UR prima", c ? 50 : 55, c), T("t2", "Dopo la batteria", c ? 32 : 15),
      ...(c ? [] : [U("u2", "UR dopo", 92, true)]), VA("V", "Portata d'aria", 10000, true),
      ["rifV", "Portata misurata", "", "uscita", [["uscita", "dopo"], ["ingresso", "prima"]]]] },
    { titolo: "Acqua, oggi", campi: [T("w1", "Ingresso", c ? 70 : 7), T("w2", "Uscita", c ? 50 : 12), ["W", "Portata d'acqua", "l/h", c ? 3150 : 12400, 1, 1e6, "dW", true],
      ["glicole", "Fluido", "", "nessuno", FLUIDI], ["perc", "Glicole", "% in volume", 30, 0, 60, null]] },
    { titolo: "Nuove condizioni da provare", campi: [N(T("n1", "Acqua, ingresso", c ? 45 : 10)), ["modoN", "Per l'acqua conosco", "", "uscita", [["uscita", "l'uscita (°C)"], ["portata", "la portata"], ["oggi", "portata di oggi"]]],
      N(T("n2", "Acqua, uscita", c ? 40 : 15)), ["Wn", "Portata d'acqua nuova", "l/h", c ? 8000 : 12400, 1, 1e6, null], N(VA("Vn", "Portata d'aria nuova", null, true)),
      N(T("t1n", "Aria prima della batteria", null, true)), ...(c ? [] : [N(U("u1n", "UR prima della batteria", null, true))])] },
    { titolo: "Altri dati della batteria", chiuso: true, campi: [["ranghi", "Ranghi", "", c ? 2 : 4, 1, 20, null, true], ["area", "Superficie frontale", "m²", c ? 1.2 : 1.25, 0.01, 200, null, true],
      ["verso", "Tubi", "", "controcorrente", [["controcorrente", "3 o più ranghi (controcorrente)"], ["incrociato", "1–2 ranghi (flusso incrociato)"]]],
      ["qa", "Resistenza dal lato aria", "%", 67, 5, 95, null], ["base", "Se aria e acqua non tornano, vale", "", "media", [["media", "la media delle due"], ["aria", "la potenza dell'aria"], ["acqua", "la potenza dell'acqua"]]]] },
  ];
  const VERIFICHE = {
    batteria: { nome: "Batteria ad acqua", sotto: "resa di oggi e con altra acqua (pompa di calore)" },
    ambiente: { nome: "Dalla mandata all'ambiente", sotto: "T e UR che l'impianto ottiene", gruppi: [
      { titolo: "Mandata", campi: [T("ts", "Temperatura", 16), U("us", "UR", 80), VA("V", "Portata d'aria", 5000)] },
      { titolo: "Carichi dell'ambiente (positivi se entrano calore o vapore; in inverno le dispersioni sono negative)", campi: [["Qs", "Sensibile", "W", 12000, -1e7, 1e7, null], ["Ql", "Latente", "W", 3000, -1e7, 1e7, null]] },
      { titolo: "Misurato in ambiente (per il confronto)", campi: [T("tm", "Temperatura", null, true), U("um", "UR", null, true)] }],
      guida: "Misura la mandata a valle dell'ultima batteria e del ventilatore. La pagina trova lo stato in cui l'ambiente si assesta a regime; se scrivi anche quello misurato, calcola i carichi veri." },
    recuperatore: { nome: "Recuperatore", sotto: "efficienza vera e confronto con la targa", gruppi: [
      { titolo: "Temperature", campi: [T("te", "Aria esterna", 2), T("tm", "Mandata, dopo il recuperatore", 13.5), T("tr", "Ripresa dall'ambiente", 20.5), T("tx", "Espulsione, dopo il recuperatore", 9.5, true)] },
      { titolo: "Umidità relative", campi: [U("ue", "Esterna", 80, true), U("um", "Mandata", 40, true), U("ur", "Ripresa", 40, true), U("ux", "Espulsione", 75, true)] },
      { titolo: "Portate e targa", campi: [VA("Vm", "Mandata", 5000, true), VA("Vr", "Ripresa", 5000, true), ["targa", "Efficienza di targa", "%", 73, 1, 100, null, true]] }],
      guida: "Misura appena prima e appena dopo il recuperatore, sui quattro canali, con il by-pass chiuso e lontano da batterie e ventilatori. Le temperature bastano per l'efficienza; portate e UR la rendono confrontabile con la targa." },
    esterna: { nome: "Quota di aria esterna", sotto: "quanta aria nuova entra davvero", gruppi: [
      { titolo: "Temperature", campi: [T("tr", "Ripresa", 21, true), T("te", "Esterna", 4, true), T("tm", "Miscela", 16.5, true)] },
      { titolo: "CO₂ (in alternativa o come controprova)", campi: [["cr", "Ripresa", "ppm", 850, 300, 20000, "dC", true], ["ce", "Esterna", "ppm", 430, 300, 20000, "dC", true], ["cm", "Miscela", "ppm", 735, 300, 20000, "dC", true]] },
      { titolo: "Per avere anche i m³/h", campi: [VA("V", "Portata della miscela", 8000, true), ["persone", "Persone servite", "", 60, 1, 1e5, null, true], ["fd", "Aria esterna di progetto", "%", 30, 0, 100, null, true]] },
      { titolo: "Umidità relative (solo per il diagramma)", chiuso: true, campi: [U("ur", "Ripresa", 45, true), U("ue", "Esterna", 75, true)] }],
      guida: "Misura nella ripresa, nella presa d'aria esterna e nella miscela dopo la serranda, prima di qualsiasi batteria. L'aria appena miscelata è stratificata: fai la media di più punti su tutta la sezione." },
    ventilatore: { nome: "Ventilatore (SFP)", sotto: "potenza specifica e rendimento", gruppi: [
      { titolo: "Misure", campi: [["Pel", "Potenza elettrica assorbita", "kW", 5.2, 0.001, 5000, "dP"], VA("V", "Portata d'aria", 9000), ["dp", "Prevalenza totale", "Pa", 1100, 1, 10000, "dp", true]] },
      { titolo: "Per il confronto", campi: [["sfpRif", "SFP di progetto o di targa", "kW/(m³/s)", 1.8, 0.01, 50, null, true], ["ore", "Ore di funzionamento", "h/anno", 3000, 1, 8784, null, true]] }],
      guida: "Misura la potenza a monte dell'inverter, con un analizzatore di rete (la pinza amperometrica da sola non vede il cosφ), e la portata nello stesso momento, con i filtri nello stato di tutti i giorni." },
  };
  const GUIDA_BATTERIA = "Misura a regime, con la valvola tutta aperta e le temperature ferme da qualche minuto. Basta una delle due portate; con tutte e due la pagina controlla anche il bilancio fra aria e acqua.";
  // chiavi interne: batteria calda e fredda hanno valori propri
  const gruppiDi = (v, tipo) => (v === "batteria" ? campiBatteria(tipo === "calda") : VERIFICHE[v].gruppi);
  const PREFISSI = { "batteria-calda": "bc", "batteria-fredda": "bf", ambiente: "am", recuperatore: "re", esterna: "ae", ventilatore: "ve" };
  const DEF = {};
  for (const [k, pre] of Object.entries(PREFISSI)) {
    const [v, tipo] = k.split("-");
    DEF[k] = { v, tipo, pre, gruppi: gruppiDi(v, tipo), campi: gruppiDi(v, tipo).flatMap((g) => g.campi) };
  }

  // ---------------------------------------------------------------- stato, collegamento a questa simulazione
  const st = { v: "batteria", tipo: "calda", val: {}, toccata: {}, inc: {}, quota: 0, quotaScritta: false, ris: {} };
  const scelta = (c) => Array.isArray(c[4]);
  // «10.000» nei campi senza decimali sono diecimila; altrove il punto vale come la virgola
  function num(s, intero) {
    let t = String(s).trim().replace(/−/g, "-").replace(/\s/g, "");
    if (/,/.test(t)) t = t.replace(/\./g, "").replace(",", "."); else if (intero && /^-?\d{1,3}(\.\d{3})+$/.test(t)) t = t.replace(/\./g, "");
    return t !== "" && fin(Number(t)) ? Number(t) : NaN;
  }
  const INTERI = ["m³/h", "l/h", "W", "Pa", "ppm", "h/anno"];
  for (const [k, d] of Object.entries(DEF)) st.val[k] = Object.fromEntries(d.campi.map((c) => [c[0], c[3]]));
  for (const [k, s] of Object.entries(STRUMENTI)) st.inc[k] = s.pred;
  const testo = (v) => (v === null || v === undefined ? "" : String(v).replace(".", ","));
  {
    const q = new URLSearchParams(location.search);
    const [v, tipo] = String(q.get("verifica") || "").split("-");
    if (VERIFICHE[v]) st.v = v;
    if (tipo === "fredda") st.tipo = "fredda";
    for (const [k, d] of Object.entries(DEF)) for (const c of d.campi) {
      const s = q.get(`${d.pre}_${c[0]}`);
      if (s === null) continue;
      if (scelta(c)) { if (c[4].some((o) => o[0] === s)) { st.val[k][c[0]] = s; st.toccata[k] = true; } continue; }
      const n = Number(s);
      if (s === "-") { st.val[k][c[0]] = null; st.toccata[k] = true; } else if (fin(n) && n >= c[4] && n <= c[5]) { st.val[k][c[0]] = n; st.toccata[k] = true; }
    }
    for (const k of Object.keys(STRUMENTI)) { const n = Number(q.get(k)); if (q.get(k) && n >= 0 && n < 1000) st.inc[k] = n; }
    const z = Number(q.get("quota"));
    if (q.get("quota") && z >= -500 && z <= 5000) { st.quota = z; st.quotaScritta = true; }
  }
  const attiva = () => (st.v === "batteria" ? `batteria-${st.tipo}` : st.v);
  if (window.EUGENIO_COLLEGAMENTO) window.EUGENIO_COLLEGAMENTO.registra({
    chiavi: ["verifica", "quota", ...Object.keys(STRUMENTI), ...Object.values(DEF).flatMap((d) => d.campi.map((c) => `${d.pre}_${c[0]}`))], principali: ["verifica"],
    leggi: () => {
      const o = { verifica: attiva(), quota: st.quotaScritta ? st.quota : null };
      for (const [k, s] of Object.entries(STRUMENTI)) o[k] = st.inc[k] === s.pred ? null : st.inc[k];
      for (const [k, d] of Object.entries(DEF)) for (const c of d.campi) { const v = st.val[k][c[0]]; o[`${d.pre}_${c[0]}`] = v === c[3] ? null : v === null ? "-" : v; }
      return o;
    },
  });

  // ---------------------------------------------------------------- moduli comuni
  const titolo = "Verifica UTA esistente";
  const D = window.EUGENIO_DIAGRAMMA_ARIA.crea($("diagramma-aria"), { titolo, nomeFile: () => `eugenio-verifica-uta-${attiva()}`,
    avviso: () => (!st.toccata[attiva()] ? "Numeri d'esempio, non misure." : ""), fonti: () => [`Verifica dalle misure: ${VERIFICHE[st.v].nome}, pressione ${fmt(pressione())} Pa.`] });
  const S = SA.crea({ mappa: "#mappa", passo: "#scelta-aria" });
  const pressione = () => { const s = S && S.serie(); return s && !st.quotaScritta ? s.p : P.pressione(st.quota); };

  // ---------------------------------------------------------------- campi
  let nCampo = 0;
  function campo(etichetta, unita, valore, min, max, facoltativo, suCambio) {
    const l = h("label", "ver-campo"), s = h("span", null, etichetta);
    if (unita) s.appendChild(h("small", null, ` ${unita}`));
    const i = document.createElement("input");
    i.type = "text"; i.inputMode = "decimal"; i.id = `ver-c${++nCampo}`; i.autocomplete = "off"; i.value = testo(valore);
    if (facoltativo) i.placeholder = "facoltativo";
    i.addEventListener("input", () => {
      const vuoto = i.value.trim() === "", n = vuoto ? null : num(i.value, INTERI.includes(unita)), ok = vuoto ? !!facoltativo : fin(n) && n >= min && n <= max;
      i.setAttribute("aria-invalid", ok ? "false" : "true");
      i.title = ok ? "" : vuoto ? "Serve un valore" : `Valore fra ${fmt(min, min % 1 ? 2 : 0)} e ${fmt(max, max % 1 ? 2 : 0)}`;
      suCambio(ok ? n : null);
    });
    l.append(s, i);
    return { l, i };
  }
  function menu(etichetta, voci, valore, suCambio) {
    const l = h("label", "ver-campo"), s = document.createElement("select");
    s.id = `ver-c${++nCampo}`;
    voci.forEach(([v, t]) => { const o = h("option", null, t); o.value = v; s.appendChild(o); });
    s.value = valore;
    s.addEventListener("change", () => suCambio(s.value));
    l.append(h("span", null, etichetta), s);
    return { l, i: s };
  }
  const visibile = (k, c) => { const v = st.val[k]; return c === "perc" ? v.glicole !== "nessuno" : c === "n2" ? v.modoN === "uscita" : c === "Wn" ? v.modoN === "portata" : true; };
  let etichette = {};
  function disegnaCampi() {
    const k = attiva(), d = DEF[k], box = $("ver-campi");
    box.innerHTML = ""; etichette = {};
    if (st.v === "batteria") {
      const m = menu("Batteria", [["calda", "Calda (riscaldamento)"], ["fredda", "Fredda (raffrescamento)"]], st.tipo, (v) => { st.tipo = v; tutto(); });
      m.i.id = "ver-tipo"; m.l.style.marginTop = ".7rem"; m.l.style.maxWidth = "18rem";
      box.appendChild(m.l);
    }
    for (const g of d.gruppi) {
      const f = h("fieldset", "ver-gruppo"), griglia = h("div", "ver-campi");
      f.appendChild(h("legend", null, g.titolo));
      for (const c of g.campi) {
        const cambia = (v) => { st.val[k][c[0]] = v; st.toccata[k] = true; if (scelta(c)) aggiornaVisibili(); esempio(); programma(); };
        const x = scelta(c) ? menu(c[1], c[4], st.val[k][c[0]], cambia) : campo(c[1], c[2], st.val[k][c[0]], c[4], c[5], c[7], cambia);
        x.i.dataset.campo = c[0];
        etichette[c[0]] = x.l;
        griglia.appendChild(x.l);
      }
      f.appendChild(griglia);
      if (g.chiuso) { const t = h("details", "ver-altro"); t.appendChild(h("summary", null, g.titolo)); f.firstChild.className = "solo-lettori"; f.firstChild.hidden = true; t.appendChild(f); box.appendChild(t); } else box.appendChild(f);
    }
    aggiornaVisibili();
    const b = h("button", "bottone secondario piccolo", "Rimetti i numeri d'esempio"); b.type = "button"; b.id = "ver-ripristina"; b.style.marginTop = ".7rem";
    b.addEventListener("click", () => { st.val[k] = Object.fromEntries(d.campi.map((c) => [c[0], c[3]])); st.toccata[k] = false; tutto(); });
    box.appendChild(b);
    // strumenti che servono a questa verifica
    const inc = $("ver-incertezze"); inc.innerHTML = "";
    for (const [s, def] of Object.entries(STRUMENTI)) {
      if (!d.campi.some((c) => c[6] === s)) continue;
      const x = campo(def.nome, `± ${def.u}`, st.inc[s], 0, 100, false, (v) => { if (v !== null) { st.inc[s] = v; programma(); } });
      if (s === "dC") x.i.value = testo(st.inc[s]);
      x.i.dataset.strumento = s;
      inc.appendChild(x.l);
    }
  }
  function aggiornaVisibili() { for (const [c, l] of Object.entries(etichette)) l.hidden = !visibile(attiva(), c); }
  function esempio() { $("ver-esempio").textContent = st.toccata[attiva()] ? "" : "I numeri già scritti sono un esempio realistico: sostituiscili con le tue misure."; }
  function disegnaScelta() {
    const box = $("ver-scelta"); box.innerHTML = "";
    for (const [k, v] of Object.entries(VERIFICHE)) {
      const b = document.createElement("button");
      b.type = "button"; b.dataset.verifica = k; b.setAttribute("aria-pressed", k === st.v ? "true" : "false");
      b.append(h("b", null, v.nome), h("span", null, v.sotto));
      b.addEventListener("click", () => { st.v = k; [...box.children].forEach((x) => x.setAttribute("aria-pressed", x === b ? "true" : "false")); tutto(); });
      box.appendChild(b);
    }
  }

  // ---------------------------------------------------------------- calcolo di una verifica: { esito, cifre, tabella, avvisi, … }
  const incertezzeDi = (k, v) => {
    const o = {};
    for (const c of DEF[k].campi) if (c[6] && fin(v[c[0]])) o[c[0]] = STRUMENTI[c[6]].rel ? Math.abs(v[c[0]]) * st.inc[c[6]] / 100 : st.inc[c[6]];
    return o;
  };
  const cl = (v, lo, hi) => (fin(v) ? Math.max(lo, Math.min(hi, v)) : v);
  const pm = (v, u, d) => (fin(v) ? `${fmt(v, d)}${fin(u) ? ` ± ${fmt(u, d)}` : ""}` : "—");
  const mancanti = (k) => DEF[k].campi.filter((c) => !scelta(c) && !c[7] && visibile(k, c[0]) && !fin(st.val[k][c[0]])).map((c) => c[1].toLowerCase());
  const errore = (t, avvisi = []) => ({ classe: "errore", titolo: "Risultato non disponibile", testo: t, cifre: [], righe: [], avvisi });

  function opzBatteria(tipo, v, p, extra = {}) {
    const x = (t, u) => (fin(t) && fin(u) ? P.xDaUR(t, cl(u, 0, 100), p) : null), t1n = fin(v.t1n) ? v.t1n : v.t1;
    const u1 = fin(v.u1) ? v.u1 : 50;
    const misure = { aria: { t1: v.t1, x1: x(v.t1, u1), t2: v.t2, x2: tipo === "fredda" ? x(v.t2, v.u2) : null, V: v.V, rifV: v.rifV },
      acqua: { wIn: v.w1, wOut: v.w2, portata: v.W }, p, fluido: { glicole: v.glicole, percento: v.perc }, verso: v.verso, quotaAria: fin(v.qa) ? v.qa / 100 : null, base: v.base,
      ranghi: v.ranghi, superficieFrontale: v.area, tolleranza: extra.tolleranza };
    const nuova = !fin(v.n1) ? null : { wIn: v.n1, wOut: v.modoN === "uscita" ? v.n2 : null, portata: v.modoN === "portata" ? v.Wn : null, V: v.Vn, t1: t1n,
      x1: fin(v.t1n) || fin(v.u1n) ? (tipo === "fredda" ? x(t1n, fin(v.u1n) ? v.u1n : u1) : x(v.t1, u1)) : null, ...extra.nuova };
    return { tipo, misure, nuova };
  }
  function batteria(k) {
    const v = st.val[k], p = pressione(), tipo = DEF[k].tipo, calda = tipo === "calda";
    const u = propaga((q) => {
      const r = B.verifica(opzBatteria(tipo, q, p, { nuova: { senzaServono: true } }));
      if (!r.ok) return null;
      const a = r.attuale, n = r.nuova || {};
      return { Qaria: a.Qaria, Qacqua: a.Qacqua, scarto: a.scarto, Q: a.Q, UA: a.UA, eps: a.eps * 100, portata: a.portataAcqua, condensa: a.condensa, Qn: n.Q, quota: n.quota, t2n: n.t2, Wn: n.portataAcqua };
    }, v, incertezzeDi(k, v));
    const tolleranza = Math.max(10, fin(u.scarto) ? u.scarto : 0), r = B.verifica(opzBatteria(tipo, v, p, { tolleranza }));
    if (!r.ok) return errore(r.motivo, r.avvisi);
    const a = r.attuale, n = r.nuova, s = r.servono, oggi = n ? B.verifica(opzBatteria(tipo, v, p, { tolleranza, nuova: { wOut: null, portata: null, senzaServono: true } })).nuova : null;
    const acqua = n ? `acqua ${fmt(v.n1, 1)}/${fmt(n.wOut, 1)} °C` : "";
    const out = { cifre: [], righe: [], avvisi: r.avvisi, r, oggi, u };
    const rispetto = v.base === "media" || a.Qaria === null || a.Qacqua === null ? "" : ` (dalla potenza dell'${a.base})`;
    const testa = `Oggi la batteria ${calda ? "scalda" : "raffredda"} l'aria con ${pm(a.Q, u.Q, 1)} kW${rispetto}.`;
    if (n) {
      out.classe = a.chiude === false || n.quota < 95 ? "attenzione" : "successo";
      out.titolo = `Con ${acqua} ${n.quota >= 99.5 ? "rende almeno come oggi" : "resta il " + fmt(n.quota) + " % della potenza"}: ${fmt(n.Q, 1)} kW`;
      const aria = s.fattoreV === null ? "nemmeno con cinque volte l'aria" : s.fattoreV <= 1.0005 ? null : `con ${fmt(s.V)} m³/h di aria (${fmt((s.fattoreV - 1) * 100)} % in più, mandata a ${fmt(s.t2V, 1)} °C)`;
      const ranghi = s.fattoreUA === null ? "nemmeno con una batteria venti volte più grande" : `con una batteria ${fmt(s.fattoreUA, 2)} volte più grande${s.ranghi ? ` (circa ${fmt(s.ranghi)} ranghi invece di ${fmt(v.ranghi)})` : ""}`;
      out.testo = `${testa} Con le nuove condizioni l'aria esce a ${fmt(n.t2, 1)} °C invece di ${fmt(v.t2, 1)}.`
        + (aria ? ` La potenza di oggi si ritrova ${aria}${s.fattoreV === null || s.fattoreUA === null ? "; " : " oppure "}${ranghi}.` : "");
      out.avvisi = r.avvisi.slice();
      if (s.fattoreV > 1.0005 && fin(s.velocitaV) && s.velocitaV > B.V_MAX_BAGNATA) out.avvisi.push(`Con l'aria che servirebbe la velocità frontale salirebbe a ${fmt(s.velocitaV, 1)} m/s: ${calda ? "più rumore e più consumo del ventilatore" : "oltre 2,5 m/s le gocce di condensa vengono trascinate"}. La potenza del ventilatore cresce circa con il cubo della portata.`);
    } else { out.classe = "attenzione"; out.titolo = `Oggi rende ${fmt(a.Q, 1)} kW`; out.testo = `${testa} ${fin(v.n1) ? "La resa con le nuove condizioni non si può calcolare: il motivo è negli avvisi." : "Scrivi le nuove temperature dell'acqua per sapere quanto renderebbe."}`; }
    const sc = a.scarto === null ? null : Math.abs(a.scarto);
    out.cifre = [[a.Q, u.Q, 1, "kW", "resa di oggi", `UA ${pm(a.UA, u.UA, 2)} kW/K`],
      n && [n.Q, u.Qn, 1, "kW", "resa nuova", `${pm(n.quota, u.quota)} % di oggi`],
      n && [n.portataAcqua, u.Wn, 0, "l/h", "acqua nuova", `${fmt(n.rapportoAcqua, 1)} volte quella di oggi`],
      [sc, u.scarto, 0, "%", "differenza fra aria e acqua", a.chiude === null ? (sc === null ? "serve anche l'altra portata" : "torna per costruzione, non è una prova") : a.chiude ? `bilancio chiuso (tollerato ${fmt(tolleranza)} %)` : "il bilancio non chiude"]].filter(Boolean);
    const riga = (nome, un, d, x, y, z, ux, uy) => ({ nome, unita: un, dec: d, val: [x, y, z], inc: [ux, uy, null] });
    out.colonne = ["Oggi", "Nuove", "Nuove, acqua di oggi"];
    out.righe = [riga("Potenza", "kW", 1, a.Q, n && n.Q, oggi && oggi.Q, u.Q, u.Qn), riga("Aria in uscita", "°C", 1, v.t2, n && n.t2, oggi && oggi.t2, st.inc.dT, u.t2n),
      riga("Acqua in ingresso", "°C", 1, v.w1, n && v.n1, oggi && v.n1), riga("Acqua in uscita", "°C", 1, v.w2, n && n.wOut, oggi && oggi.wOut), riga("Portata d'acqua", "l/h", 0, a.portataAcqua, n && n.portataAcqua, oggi && oggi.portataAcqua, u.portata, u.Wn),
      riga("Portata d'aria (all'uscita di oggi)", "m³/h", 0, a.V, n && a.V * n.m / a.m, oggi && a.V * oggi.m / a.m), riga("UA (conduttanza)", "kW/K", 2, a.UA, n && n.UA, oggi && oggi.UA, u.UA), riga("Efficacia ε", "%", 0, a.eps * 100, n && n.eps * 100, oggi && oggi.eps * 100, u.eps),
      ...(calda ? [] : [riga("Condensa", "kg/h", 1, a.condensa, n && n.condensa, oggi && oggi.condensa, u.condensa)]),
      ...(fin(a.velocita) ? [riga("Velocità frontale", "m/s", 1, a.velocita, n && n.velocita, oggi && oggi.velocita)] : []),
      ...(a.Qaria !== null && a.Qacqua !== null ? [riga("Potenza misurata dall'aria", "kW", 1, a.Qaria, null, null, u.Qaria), riga("Potenza misurata dall'acqua", "kW", 1, a.Qacqua, null, null, u.Qacqua)] : []),
      ...(s ? [riga("Aria che servirebbe per la potenza di oggi", "m³/h", 0, null, s.V, null), riga("Superficie che servirebbe (volte quella attuale)", "", 2, null, s.fattoreUA, null), ...(v.ranghi > 0 ? [riga("Ranghi che servirebbero", "", 0, v.ranghi, s.ranghi, null)] : [])] : [])];
    return out;
  }
  function calcolaAmbiente(k) {
    const v = st.val[k], p = pressione(), r = ambiente({ ...v, p });
    if (!r) return errore("Controlla mandata, portata e carichi.");
    const u = propaga((q) => { const a = ambiente({ ...q, us: cl(q.us, 0, 100), um: cl(q.um, 0, 100), p }); return a && { t: a.t, ur: a.ur, xg: a.x === null ? null : a.x * 1000, Qs: a.reali && a.reali.Qs, Ql: a.reali && a.reali.Ql, dt: fin(q.tm) && a.t !== null ? q.tm - a.t : null, du: fin(q.um) && a.ur !== null ? q.um - a.ur : null }; }, v, incertezzeDi(k, v));
    if (r.t === null) return errore(r.avvisi.join(" "));
    const out = { r, u, avvisi: r.avvisi, classe: r.avvisi.length ? "attenzione" : "successo", titolo: `L'ambiente si assesta a ${fmt(r.t, 1)} °C e ${fmt(r.ur)} % di UR`,
      testo: `Con ${fmt(v.V)} m³/h di mandata a ${fmt(v.ts, 1)} °C e ${fmt(v.us)} %, a regime e con i carichi scritti. Umidità assoluta ${fmt(r.x * 1000, 1)} g/kg, rugiada ${fmt(r.tdew, 1)} °C.`,
      cifre: [[r.t, u.t, 1, "°C", "temperatura dell'ambiente"], [r.ur, u.ur, 0, "%", "umidità relativa"], [r.x * 1000, u.xg, 1, "g/kg", "umidità assoluta"]],
      colonne: ["Calcolato", "Misurato"], righe: [] };
    const R = (nome, unita, dec, a, b, ua, ub) => out.righe.push({ nome, unita, dec, val: [a, b], inc: [ua, ub] });
    R("Temperatura dell'ambiente", "°C", 1, r.t, v.tm, u.t, st.inc.dT); R("UR dell'ambiente", "%", 0, r.ur, v.um, u.ur, st.inc.dUR); R("Umidità assoluta", "g/kg", 1, r.x * 1000, r.reali && r.reali.x * 1000, u.xg);
    R("Temperatura di rugiada", "°C", 1, r.tdew, null); R("Carico sensibile", "W", 0, v.Qs, r.reali && r.reali.Qs, null, u.Qs); R("Carico latente", "W", 0, v.Ql, r.reali && r.reali.Ql, null, u.Ql);
    if (r.reali) {
      const ok = Math.abs(v.tm - r.t) <= Math.max(u.dt || 0, 0.5) && Math.abs(v.um - r.ur) <= Math.max(u.du || 0, 3);
      if (!ok) out.classe = "attenzione";
      out.testo += ok ? " Lo stato misurato coincide, entro l'incertezza degli strumenti: i carichi scritti sono quelli veri."
        : ` In ambiente però hai misurato ${fmt(v.tm, 1)} °C e ${fmt(v.um)} %: i carichi che l'impianto vince davvero sono ${pm(r.reali.Qs, u.Qs)} W sensibili e ${pm(r.reali.Ql, u.Ql)} W latenti.`;
    }
    return out;
  }
  function calcolaRecuperatore(k) {
    const v = st.val[k], p = pressione(), f = (q) => recuperatore({ ...q, ue: cl(q.ue, 0, 100), um: cl(q.um, 0, 100), ur: cl(q.ur, 0, 100), ux: cl(q.ux, 0, 100), p }), r = f(v);
    if (!r) return errore("Ripresa ed esterna hanno la stessa temperatura: l'efficienza non si può misurare.");
    const u = propaga((q) => { const a = f(q); return a && { etaM: a.etaM, etaR: a.etaR, eps: a.eps, etaB: a.etaB, etaX: a.etaX, etaH: a.etaH, Qm: a.Qm, Qr: a.Qr, rap: a.rap, scarto: a.scarto }; }, v, incertezzeDi(k, v));
    const rif = r.rap === null ? "etaM" : "etaB", e = r[rif], ue = u[rif], out = { r, u, avvisi: r.avvisi.slice() };
    if (e === null || r.etaM > 100) return { ...errore("Con queste temperature l'efficienza non è fisica: un punto di misura è sbagliato.", r.avvisi), r, u };
    const incerta = !fin(ue) || ue > 15;
    if (incerta) out.avvisi.push(`L'incertezza è di ${fin(ue) ? `± ${fmt(ue)} punti` : "ampiezza non calcolabile"}: la misura non basta per giudicare il recuperatore.`);
    out.titolo = `Efficienza misurata: ${pm(e, ue)} %`;
    const nome = r.rap === null ? "" : " riportata a portate uguali";
    if (!fin(v.targa)) { out.classe = incerta ? "attenzione" : "successo"; out.testo = "Scrivi l'efficienza di targa per il confronto."; }
    else if (incerta) { out.classe = "attenzione"; out.testo = `La targa dice ${fmt(v.targa)} %, ma con questa incertezza il confronto non vale.`; }
    else if (e >= v.targa - ue) { out.classe = "successo"; out.testo = `In linea con la targa (${fmt(v.targa)} %): la differenza sta dentro l'incertezza degli strumenti.`; }
    else { out.classe = "attenzione"; out.testo = `Sotto la targa (${fmt(v.targa)} %) di ${fmt(v.targa - e)} punti, più dell'incertezza degli strumenti.${fin(r.mancante) ? ` Con le temperature di oggi mancano circa ${fmt(r.mancante, 1)} kW di recupero.` : ""} Guarda filtri e pacco sporchi, by-pass che non chiude, trafilamenti, ruota lenta.`; }
    out.testo = `Efficienza sulle temperature${nome}. ${out.testo}`;
    out.cifre = [[e, ue, 0, "%", r.rap === null ? "efficienza sulla mandata" : "efficienza a portate uguali", fin(v.targa) ? `targa ${fmt(v.targa)} %` : ""], r.rap !== null && [r.etaM, u.etaM, 0, "%", "sulla mandata, con le portate misurate"],
      r.etaR !== null && [r.etaR, u.etaR, 0, "%", "sulla ripresa"], [r.Qm === null ? null : Math.abs(r.Qm), u.Qm, 1, "kW", "potenza recuperata", r.Qm === null ? "serve la portata di mandata" : ""]].filter(Boolean);
    out.colonne = ["Valore"];
    out.righe = [["Efficienza sulla mandata", "%", 0, "etaM"], ["Efficienza sulla ripresa", "%", 0, "etaR"], ["Efficacia sulla portata minore", "%", 0, "eps"], ["Efficienza a portate uguali", "%", 0, "etaB"], ["Efficienza sull'umidità", "%", 0, "etaX"],
      ["Efficienza sull'entalpia", "%", 0, "etaH"], ["Rapporto mandata/ripresa", "", 2, "rap"], ["Potenza ricevuta dalla mandata", "kW", 1, "Qm"], ["Potenza ceduta dalla ripresa", "kW", 1, "Qr"], ["Differenza fra i due lati", "%", 0, "scarto"]]
      .map(([n, un, d, c]) => ({ nome: n, unita: un, dec: d, val: [r[c]], inc: [u[c]] }));
    return out;
  }
  function calcolaEsterna(k) {
    const v = st.val[k], r = ariaEsterna({ ...v }), u = propaga((q) => { const a = ariaEsterna(q); return { fT: a.fT, fC: a.fC, VT: a.VT, VC: a.VC, aT: a.aPersonaT, aC: a.aPersonaC }; }, v, incertezzeDi(k, v));
    if (r.fT === null && r.fC === null) return errore("Servono le tre temperature (ripresa, esterna e miscela) oppure le tre letture di CO₂.");
    const buona = (f, uu) => f !== null && f >= 0 && f <= 100 && fin(uu), T1 = buona(r.fT, u.fT), C1 = buona(r.fC, u.fC);
    if (!T1 && !C1) return { ...errore("La miscela è fuori dall'intervallo fra ripresa ed esterna: una misura è sbagliata.", r.avvisi), r, u };
    const c = T1 && (!C1 || u.fT <= u.fC) ? "T" : "C", f = r[`f${c}`], uf = u[`f${c}`], V = r[`V${c}`], out = { r, u, avvisi: r.avvisi.slice(), scelta: c };
    const debole = uf > 10;
    if (debole) out.avvisi.push(`L'incertezza è di ± ${fmt(uf)} punti: la differenza fra ripresa ed esterna è troppo piccola per questi strumenti. Usa il risultato solo come indicazione.`);
    out.titolo = `Aria esterna: ${pm(f, uf)} %${V !== null ? `, circa ${fmt(V)} m³/h` : ""}`;
    out.testo = `Dalla ${c === "T" ? "temperatura" : "CO₂"}${T1 && C1 ? `, la più precisa delle due; con ${c === "T" ? "la CO₂" : "la temperatura"} viene ${pm(r[c === "T" ? "fC" : "fT"], u[c === "T" ? "fC" : "fT"])} %` : ""}.`;
    let sotto = false;
    if (fin(v.fd)) {
      if (Math.abs(f - v.fd) <= uf) out.testo += ` Il progetto dice ${fmt(v.fd)} %: ${debole ? "la misura non lo smentisce, ma nemmeno lo prova" : "torna, entro l'incertezza degli strumenti"}.`;
      else { sotto = true; out.testo += f < v.fd ? ` Il progetto dice ${fmt(v.fd)} %: entra meno aria esterna del previsto. Controlla serranda, griglia e filtro della presa esterna.` : ` Il progetto dice ${fmt(v.fd)} %: entra più aria esterna del previsto, da scaldare e raffreddare. Controlla la serranda.`; }
    }
    const pers = r[`aPersona${c}`];
    out.classe = debole || sotto || r.avvisi.length ? "attenzione" : "successo";
    out.cifre = [[f, uf, 0, "%", "quota di aria esterna"], [V, u[`V${c}`], 0, "m³/h", "aria esterna", V === null ? "serve la portata della miscela" : ""], [pers, u[`a${c}`], 0, "m³/h", "a persona", pers === null ? "servono portata e persone" : ""]];
    out.colonne = ["Dalla temperatura", "Dalla CO₂"];
    out.righe = [{ nome: "Quota di aria esterna", unita: "%", dec: 0, val: [r.fT, r.fC], inc: [u.fT, u.fC] }, { nome: "Aria esterna", unita: "m³/h", dec: 0, val: [r.VT, r.VC], inc: [u.VT, u.VC] }, { nome: "Aria esterna a persona", unita: "m³/h", dec: 0, val: [r.aPersonaT, r.aPersonaC], inc: [u.aT, u.aC] }];
    return out;
  }
  function calcolaVentilatore(k) {
    const v = st.val[k], p = pressione(), r = ventilatore({ ...v, p });
    if (!r) return errore("Servono potenza elettrica e portata.");
    const u = propaga((q) => ventilatore({ ...q, p }), v, incertezzeDi(k, v)), out = { r, u, avvisi: r.avvisi.slice() };
    out.titolo = `SFP ${pm(r.sfp, u.sfp, 2)} kW/(m³/s)`;
    out.testo = `Il ventilatore spende ${fmt(r.whm3, 2)} Wh per ogni m³ di aria.`;
    out.classe = r.avvisi.length ? "attenzione" : "successo";
    if (v.sfpRif > 0) {
      if (Math.abs(r.sfp - v.sfpRif) <= u.sfp) out.testo += ` In linea con il valore di confronto (${fmt(v.sfpRif, 2)}), entro l'incertezza degli strumenti.`;
      else if (r.sfp < v.sfpRif) out.testo += ` Meglio del valore di confronto (${fmt(v.sfpRif, 2)}).`;
      else { out.classe = "attenzione"; out.testo += ` Più del valore di confronto (${fmt(v.sfpRif, 2)}): ${fmt(r.inPiu, 1)} kW in più${fin(r.kWhInPiu) ? `, circa ${fmt(r.kWhInPiu)} kWh all'anno` : ""}. Guarda filtri sporchi, serrande chiuse, cinghie e regolazione.`; }
    }
    out.cifre = [[r.sfp, u.sfp, 2, "kW/(m³/s)", "SFP", `${fmt(r.whm3, 2)} W per m³/h`], [r.eta, u.eta, 0, "%", "rendimento complessivo", r.eta === null ? "serve la prevalenza" : "ventilatore, trasmissione, motore e inverter"],
      [r.kWh, u.kWh, 0, "kWh/anno", "energia elettrica", r.kWh === null ? "servono le ore" : ""], [r.dT, u.dT, 1, "K", "riscaldamento dell'aria", "se motore e ventilatore sono nel flusso"]];
    out.colonne = ["Valore"];
    out.righe = [["SFP", "kW/(m³/s)", 2, "sfp"], ["Potenza per portata", "W per m³/h", 2, "whm3"], ["Potenza ceduta all'aria", "kW", 2, "Pu"], ["Rendimento complessivo", "%", 0, "eta"], ["Riscaldamento dell'aria", "K", 1, "dT"], ["Energia elettrica", "kWh/anno", 0, "kWh"], ["Potenza oltre il confronto", "kW", 2, "inPiu"], ["Energia oltre il confronto", "kWh/anno", 0, "kWhInPiu"]]
      .map(([n, un, d, c]) => ({ nome: n, unita: un, dec: d, val: [r[c]], inc: [u[c]] }));
    return out;
  }
  const CALCOLI = { batteria, ambiente: calcolaAmbiente, recuperatore: calcolaRecuperatore, esterna: calcolaEsterna, ventilatore: calcolaVentilatore };
  function calcola(k) {
    const m = mancanti(k);
    if (m.length) return errore(`Manca o non è valido: ${m.join(", ")}.`);
    return CALCOLI[DEF[k].v](k);
  }

  // ---------------------------------------------------------------- disegni: schema con le misure
  function schema() {
    const box = $("ver-schema"), k = attiva(), v = st.val[k];
    box.innerHTML = "";
    const svg = el("svg", { viewBox: "0 0 420 170", role: "img", "aria-label": `Schema dei punti di misura: ${VERIFICHE[st.v].nome}` }, box);
    const g = (x) => `${fmt(x, 1)}${fin(x) ? " °C" : ""}`, linea = "var(--inchiostro)", tenue = "var(--tenue)", caldo = "var(--serie-1)", freddo = "var(--serie-2)";
    const freccia = (x1, y1, x2, y2, c) => {
      el("line", { x1, y1, x2, y2, stroke: c, "stroke-width": 3 }, svg);
      const a = Math.atan2(y2 - y1, x2 - x1), q = (d) => `${x2 - 11 * Math.cos(a + d)},${y2 - 11 * Math.sin(a + d)}`;
      el("polygon", { points: `${x2 + 3 * Math.cos(a)},${y2 + 3 * Math.sin(a)} ${q(0.45)} ${q(-0.45)}`, fill: c }, svg);
    };
    const canale = (x, y, w, a) => { el("line", { x1: x, y1: y, x2: x + w, y2: y, stroke: tenue, "stroke-width": 1.5 }, svg); el("line", { x1: x, y1: y + a, x2: x + w, y2: y + a, stroke: tenue, "stroke-width": 1.5 }, svg); };
    const due = (x, y, a, b, o = {}) => { scrivi(svg, x, y, a, { fill: tenue, ...o }); scrivi(svg, x, y + 17, b, { "font-weight": 700, "font-size": 14, ...o }); };
    if (st.v === "batteria") {
      const c = st.tipo === "calda", ca = c ? freddo : caldo, cb = c ? caldo : freddo;
      canale(10, 60, 400, 80);
      el("rect", { x: 175, y: 52, width: 70, height: 96, fill: "var(--rialzo)", stroke: linea, "stroke-width": 1.5 }, svg);
      for (let i = 0; i < 6; i++) el("line", { x1: 185 + i * 10, y1: 58, x2: 185 + i * 10, y2: 142, stroke: tenue, "stroke-width": 1 }, svg);
      freccia(20, 122, 165, 122, ca); freccia(255, 122, 400, 122, cb);
      due(92, 82, "aria prima", g(v.t1)); due(328, 82, "aria dopo", g(v.t2));
      freccia(232, 14, 232, 50, cb); freccia(188, 50, 188, 14, ca);
      due(290, 22, "acqua, ingresso", g(v.w1)); due(130, 22, "acqua, uscita", g(v.w2));
      scrivi(svg, 210, 164, fin(v.V) ? `${fmt(v.V)} m³/h` : "portata d'aria non misurata", { fill: tenue });
    } else if (st.v === "ambiente") {
      const r = st.ris[k] && st.ris[k].r;
      el("rect", { x: 170, y: 20, width: 235, height: 130, fill: "var(--rialzo)", stroke: linea, "stroke-width": 1.5 }, svg);
      freccia(15, 95, 165, 95, freddo); due(88, 50, "mandata", `${g(v.ts)}, ${fmt(v.us)} %`); scrivi(svg, 88, 118, `${fmt(v.V)} m³/h`, { fill: tenue });
      due(288, 50, "ambiente, calcolato", r && r.t !== null ? `${fmt(r.t, 1)} °C, ${fmt(r.ur)} %` : "—");
      if (fin(v.tm) && fin(v.um)) due(288, 90, "misurato", `${fmt(v.tm, 1)} °C, ${fmt(v.um)} %`);
      scrivi(svg, 288, 138, `carichi ${fmt(v.Qs)} W + ${fmt(v.Ql)} W`, { fill: tenue });
    } else if (st.v === "recuperatore") {
      const inv = v.te < v.tr;
      el("polygon", { points: "210,20 275,85 210,150 145,85", fill: "var(--rialzo)", stroke: linea, "stroke-width": 1.5 }, svg);
      const ce = inv ? freddo : caldo, cr = inv ? caldo : freddo;
      freccia(20, 52, 166, 52, ce); freccia(254, 118, 400, 118, cr); freccia(400, 52, 254, 52, cr); freccia(166, 118, 20, 118, ce);
      due(88, 22, "esterna", g(v.te)); due(332, 22, "ripresa", g(v.tr)); due(332, 142, "mandata", g(v.tm)); due(88, 142, "espulsione", g(v.tx));
    } else if (st.v === "esterna") {
      canale(225, 65, 185, 50);
      el("path", { d: "M10 35 H190 L225 65 M10 150 H190 L225 115", fill: "none", stroke: tenue, "stroke-width": 1.5 }, svg);
      const inv = !(v.te > v.tr);
      freccia(20, 50, 185, 50, inv ? caldo : freddo); freccia(20, 135, 185, 135, inv ? freddo : caldo); freccia(240, 90, 402, 90, linea);
      const co = (x) => (fin(x) ? ` · ${fmt(x)} ppm` : "");
      due(100, 14, "ripresa", g(v.tr) + co(v.cr)); due(100, 98, "esterna", g(v.te) + co(v.ce)); due(320, 32, "miscela", g(v.tm) + co(v.cm));
      if (fin(v.V)) scrivi(svg, 320, 134, `${fmt(v.V)} m³/h`, { fill: tenue });
    } else {
      canale(10, 50, 400, 80);
      el("circle", { cx: 210, cy: 90, r: 36, fill: "var(--rialzo)", stroke: linea, "stroke-width": 1.5 }, svg);
      for (let i = 0; i < 6; i++) { const a = i * Math.PI / 3; el("path", { d: `M210 90 Q ${210 + 26 * Math.cos(a - 0.5)} ${90 + 26 * Math.sin(a - 0.5)} ${210 + 33 * Math.cos(a)} ${90 + 33 * Math.sin(a)}`, fill: "none", stroke: linea, "stroke-width": 2 }, svg); }
      freccia(20, 100, 165, 100, freddo); freccia(255, 100, 400, 100, freddo);
      due(92, 66, "portata", fin(v.V) ? `${fmt(v.V)} m³/h` : "—"); due(328, 66, "prevalenza", fin(v.dp) ? `${fmt(v.dp)} Pa` : "—"); due(210, 18, "potenza elettrica", fin(v.Pel) ? `${fmt(v.Pel, 2)} kW` : "—");
    }
  }

  // ---------------------------------------------------------------- diagramma dell'aria
  function diagramma() {
    const k = attiva(), v = st.val[k], z = st.ris[k], p = pressione(), nota = $("ver-nota-diagramma");
    D.svuota(); D.pressione(p); nota.textContent = "";
    $("diagramma-aria").hidden = st.v === "ventilatore";
    const q = (t, u, etichetta, posizione) => ({ t, x: P.xDaUR(t, u, p), etichetta, posizione }), ha = (...a) => a.every(fin);
    if (st.v === "batteria" && z && z.r) {
      const c = st.tipo === "calda", a = z.r.attuale, u1 = fin(v.u1) ? v.u1 : 50, i = q(v.t1, u1, "1", "l"), n = z.r.nuova;
      D.spezzata("oggi", [i, { t: v.t2, x: a.x2, etichetta: "2", posizione: "b" }], { colore: c ? "inverno" : "estate", etichetta: "Batteria oggi", nota: `(${fmt(v.w1)}/${fmt(v.w2)} °C, ${fmt(a.Q, 1)} kW)` });
      if (n) {
        const o = opzBatteria(DEF[k].tipo, v, p).nuova, t0 = o.t1, x0 = fin(o.x1) ? o.x1 : i.x;
        D.spezzata("nuova", [{ t: t0, x: x0 }, { t: n.t2, x: n.x2, etichetta: "2 nuovo", posizione: "t" }], { colore: "var(--serie-3)", tratteggio: [8, 5], etichetta: "Con le nuove condizioni", nota: `(${fmt(v.n1)}/${fmt(n.wOut)} °C, ${fmt(n.Q, 1)} kW)` });
      }
      if (!c) { const w = { t: v.w1, x: P.xSat(v.w1, p) }; D.punto("acqua", w, { colore: "var(--serie-5)", simbolo: "quadrato", etichetta: "acqua in ingresso (saturazione)" }); }
    } else if (st.v === "ambiente" && z && z.r) {
      D.spezzata("linea", [q(v.ts, v.us, "mandata", "l"), { t: z.r.t, x: z.r.x, etichetta: "ambiente", posizione: "r" }], { colore: "estate", etichetta: "Dalla mandata all'ambiente", nota: `(${fmt(v.Qs)} W + ${fmt(v.Ql)} W)` });
      if (ha(v.tm, v.um)) D.punto("misurato", q(v.tm, v.um), { colore: "var(--serie-3)", etichetta: "misurato in ambiente", posizione: "t" });
    } else if (st.v === "recuperatore") {
      if (ha(v.te, v.ue, v.tm, v.um)) D.spezzata("mandata", [q(v.te, v.ue, "esterna", "l"), q(v.tm, v.um, "mandata", "t")], { colore: "inverno", etichetta: "Aria di mandata nel recuperatore" });
      if (ha(v.tr, v.ur, v.tx, v.ux)) D.spezzata("ripresa", [q(v.tr, v.ur, "ripresa", "r"), q(v.tx, v.ux, "espulsione", "b")], { colore: "estate", etichetta: "Aria di ripresa nel recuperatore" });
      if (!D.strati().length) nota.textContent = "Per vedere i punti sul diagramma scrivi anche le umidità relative.";
    } else if (st.v === "esterna") {
      if (ha(v.tr, v.ur, v.te, v.ue)) {
        const a = q(v.te, v.ue, "esterna", "l"), b = q(v.tr, v.ur, "ripresa", "r");
        D.spezzata("miscela", [a, b], { colore: "var(--serie-6)", spessore: 2, etichetta: "Retta di miscela" });
        const f = z && z.scelta ? z.r[`f${z.scelta}`] / 100 : null;
        if (f !== null) { const x = f * a.x + (1 - f) * b.x, hh = f * P.entalpia(a.t, a.x) + (1 - f) * P.entalpia(b.t, b.x); D.punto("m", { t: P.tDaHX(hh, x), x }, { colore: "var(--serie-1)", etichetta: `miscela, ${fmt(f * 100)} % di aria esterna`, posizione: "t" }); }
      } else nota.textContent = "Per vedere la miscela sul diagramma scrivi temperatura e umidità relativa di ripresa ed esterna.";
    }
  }

  // ---------------------------------------------------------------- grafici dell'esito
  const tacche = (max) => { const p0 = Math.pow(10, Math.floor(Math.log10(max / 5))), p = [1, 2, 5, 10].map((q) => q * p0).find((q) => max / q <= 6), a = []; for (let v = 0; v <= max * 1.0001; v += p) a.push(+v.toFixed(6)); return a; };
  function graficoAcqua(dest, m, k) {
    const v = st.val[k], z = st.ris[k], tipo = DEF[k].tipo, calda = tipo === "calda", p = pressione(), r = z.r, dw = Math.abs((v.modoN === "uscita" ? v.n1 - v.n2 : v.w1 - v.w2)) || 5;
    const W = m && m.riquadro ? m.larghezza : (m && m.larghezza) || 520, H = m && m.riquadro ? m.altezza : 240, sx = 46, dx = 12, su = 14, gi = 38;
    const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "Potenza della batteria al variare della temperatura dell'acqua" }, dest);
    const lo = calda ? Math.ceil(Math.min(v.t1 + 10, v.n1 - 5)) : Math.floor(Math.min(v.w1, v.n1) - 2), hi = calda ? Math.ceil(Math.max(v.w1, v.n1) + 2) : Math.ceil(Math.min(v.t1 - 1, Math.max(v.w1, v.n1) + 8)), N = 28, pt = [];
    for (let i = 0; i <= N; i++) {
      const w = lo + (hi - lo) * i / N, f = (n) => { const o = B.verifica(opzBatteria(tipo, v, p, { nuova: { wIn: w, senzaServono: true, ...n } })); return o.nuova ? o.nuova.Q : null; };
      pt.push({ w, a: f({ wOut: calda ? w - dw : w + dw, portata: null }), b: f({ wOut: null, portata: null }) });
    }
    const ymax = Math.max(r.attuale.Q, ...pt.flatMap((q) => [q.a || 0, q.b || 0])) * 1.08, X = (w) => sx + (W - sx - dx) * (w - lo) / (hi - lo), Y = (q) => su + (H - su - gi) * (1 - q / ymax);
    for (const q of tacche(ymax)) { el("line", { x1: sx, x2: W - dx, y1: Y(q), y2: Y(q), stroke: "var(--linea)" }, svg); scrivi(svg, sx - 6, Y(q) + 4, fmt(q, q % 1 ? 1 : 0), { "text-anchor": "end", fill: "var(--tenue)" }); }
    const pw = hi - lo > 40 ? 10 : hi - lo > 16 ? 5 : 2;
    for (let w = Math.ceil(lo / pw) * pw; w <= hi; w += pw) scrivi(svg, X(w), H - gi + 16, fmt(w), { fill: "var(--tenue)" });
    scrivi(svg, (sx + W - dx) / 2, H - 4, "acqua in ingresso, °C", { fill: "var(--tenue)" }); scrivi(svg, sx, su - 3, "kW", { "text-anchor": "end", fill: "var(--tenue)" });
    const via = (c) => { let d = "", su_ = false; for (const q of pt) { if (q[c] === null) { su_ = false; continue; } d += `${su_ ? "L" : "M"}${X(q.w).toFixed(1)} ${Y(q[c]).toFixed(1)}`; su_ = true; } return d; };
    el("line", { x1: sx, x2: W - dx, y1: Y(r.attuale.Q), y2: Y(r.attuale.Q), stroke: "var(--serie-6)", "stroke-width": 1.5, "stroke-dasharray": "3 4" }, svg);
    el("path", { d: via("a"), fill: "none", stroke: "var(--serie-1)", "stroke-width": 2.5 }, svg);
    el("path", { d: via("b"), fill: "none", stroke: "var(--serie-2)", "stroke-width": 2.5, "stroke-dasharray": "7 5" }, svg);
    if (v.w1 >= lo && v.w1 <= hi) el("circle", { cx: X(v.w1), cy: Y(r.attuale.Q), r: 5.5, fill: "var(--serie-6)", stroke: "var(--foglio)" }, svg);
    if (r.nuova) el("circle", { cx: X(v.n1), cy: Y(r.nuova.Q), r: 5.5, fill: "var(--serie-3)", stroke: "var(--foglio)" }, svg);
    if (GR) GR.osserva(svg, pt.map((q) => ({ x: X(q.w), titolo: `Acqua a ${fmt(q.w, 1)} °C`, righe: [q.a !== null && ["var(--serie-1)", `con salto di ${fmt(dw, 1)} K: ${fmt(q.a, 1)} kW`], q.b !== null && ["var(--serie-2)", `con la portata di oggi: ${fmt(q.b, 1)} kW`]].filter(Boolean) })), { area: [sx, su, W - dx, H - gi] });
    const l = h("div", "ver-legenda");
    for (const [c, t, tr] of [["var(--serie-1)", `acqua con salto di ${fmt(dw, 1)} K`], ["var(--serie-2)", "acqua con la portata di oggi", 1], ["var(--serie-6)", "resa di oggi", 1], ["var(--serie-3)", "nuove condizioni (punto)"]]) {
      const s = h("span"), i = h("i", tr ? "tratto" : ""); i.style.borderTopColor = c; s.append(i, t); l.appendChild(s);
    }
    dest.appendChild(l);
  }
  // valori con la loro barra di incertezza, su una scala sola, e un riferimento facoltativo
  function graficoBarre(dest, m, righe, o) {
    const W = m && m.riquadro ? m.larghezza : (m && m.larghezza) || 520, sx = Math.min(190, W * 0.38), dx = 16, su = 22, passo = m && m.riquadro ? Math.min(70, (m.altezza - 60) / righe.length) : 34, H = su + passo * righe.length + 34;
    const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": o.titolo }, dest), max = o.max || Math.max(o.rif || 0, ...righe.map((r) => r.v + (r.u || 0))) * 1.12;
    const X = (v) => sx + (W - sx - dx) * Math.max(0, Math.min(1, v / max)), fondo = su + passo * righe.length;
    for (const q of tacche(max)) { el("line", { x1: X(q), x2: X(q), y1: su, y2: fondo, stroke: "var(--linea)" }, svg); scrivi(svg, X(q), fondo + 15, fmt(q, q % 1 ? 1 : 0), { fill: "var(--tenue)" }); }
    scrivi(svg, W - dx, fondo + 30, o.unita, { "text-anchor": "end", fill: "var(--tenue)" });
    righe.forEach((r, i) => {
      const y = su + passo * (i + 0.5), u = fin(r.u) ? r.u : 0;
      scrivi(svg, sx - 10, y + 4, r.nome, { "text-anchor": "end" });
      el("rect", { x: X(r.v - u), y: y - 7, width: Math.max(1, X(r.v + u) - X(r.v - u)), height: 14, rx: 3, fill: r.colore, "fill-opacity": 0.35 }, svg);
      el("circle", { cx: X(r.v), cy: y, r: 5, fill: r.colore, stroke: "var(--foglio)" }, svg);
    });
    if (fin(o.rif)) {
      el("line", { x1: X(o.rif), x2: X(o.rif), y1: su - 4, y2: fondo, stroke: "var(--inchiostro)", "stroke-width": 2, "stroke-dasharray": "5 4" }, svg);
      const fine = X(o.rif) > W - 90;
      scrivi(svg, X(o.rif) + (fine ? 4 : 0), su - 8, `${o.nomeRif} ${fmt(o.rif, o.dec || 0)}`, { "text-anchor": fine ? "end" : "middle", "font-weight": 700 });
    }
  }
  function grafico(box, k, z) {
    const g = h("div", "grafico"); g.id = "ver-grafico";
    const metti = (t, aiuto, f) => { box.append(h("h3", null, t), h("p", "aiuto", aiuto), g); if (GR) GR.registra(g, f, { titolo: t, adatta: true }); else f(g, null); };
    if (st.v === "batteria" && z.r.nuova) metti("Potenza e temperatura dell'acqua", "La stessa batteria, con l'aria delle nuove condizioni, al variare dell'acqua in ingresso.", (d, m) => graficoAcqua(d, m, k));
    else if (st.v === "recuperatore") {
      const r = z.r, u = z.u, q = [["portate uguali", "etaB", 1], ["mandata", "etaM", 2], ["ripresa", "etaR", 5], ["umidità", "etaX", 3], ["entalpia", "etaH", 4]].filter(([, c]) => fin(r[c]) && r[c] >= 0 && r[c] <= 130 && (c !== "etaB" || r.rap !== null)).map(([n, c, s]) => ({ nome: n, v: r[c], u: u[c], colore: `var(--serie-${s})` }));
      if (q.length) metti("Efficienze misurate e targa", "Il punto è il valore misurato, la fascia l'incertezza dovuta agli strumenti.", (d, m) => graficoBarre(d, m, q, { titolo: "Efficienze del recuperatore", unita: "%", max: Math.max(100, ...q.map((x) => x.v)), rif: st.val[k].targa, nomeRif: "targa" }));
    } else if (st.v === "esterna") {
      const r = z.r, u = z.u, q = [["temperatura", "fT", 1], ["CO₂", "fC", 2]].filter(([, c]) => r[c] !== null && r[c] >= 0 && r[c] <= 100).map(([n, c, s]) => ({ nome: n, v: r[c], u: u[c], colore: `var(--serie-${s})` }));
      metti("Quota di aria esterna", "Il punto è il valore misurato, la fascia l'incertezza dovuta agli strumenti.", (d, m) => graficoBarre(d, m, q, { titolo: "Quota di aria esterna", unita: "%", max: 100, rif: st.val[k].fd, nomeRif: "progetto" }));
    } else if (st.v === "ventilatore") metti("SFP misurata e di confronto", "Il punto è il valore misurato, la fascia l'incertezza dovuta agli strumenti.", (d, m) => graficoBarre(d, m, [{ nome: "SFP misurata", v: z.r.sfp, u: z.u.sfp, colore: "var(--serie-1)" }], { titolo: "SFP", unita: "kW/(m³/s)", rif: st.val[k].sfpRif, nomeRif: "confronto", dec: 2 }));
  }

  // ---------------------------------------------------------------- confronto col clima del comune (facoltativo)
  let climaDi = null, clima = null;
  function progetto() {
    const s = S.serie();
    if (!s) return null;
    if (climaDi !== s) { climaDi = s; clima = P.condizioniProgetto(s.t, s.ur, s.p); if (!clima.inverno) clima = null; }
    return clima;
  }
  function confrontoClima(k, z) {
    const c = progetto(), s = S.serie(), v = st.val[k], r = z.r;
    if (!c || !r) return null;
    const ti = c.inverno.t, luogo = s.comune || "nel comune scelto", base = `A ${luogo} la temperatura esterna scende sotto ${fmt(ti, 1)} °C solo nell'1 % delle ore`;
    const te = fin(v.te) ? v.te : null;
    let quante = "";
    if (te !== null) { let n = 0, sotto = 0; for (let i = 0; i < s.n; i++) if (s.t[i] === s.t[i]) { n++; if (s.t[i] < te) sotto++; } if (n) quante = ` Più freddo di oggi (${fmt(te, 1)} °C) è il ${fmt(sotto / n * 100)} % delle ore.`; }
    if (st.v === "batteria") {
      const calda = st.tipo === "calda", e = calda ? c.inverno.stato : c.entalpia.stato;
      if (!e || !fin(v.n1)) return null;
      const o = B.verifica(opzBatteria(st.tipo, v, pressione(), { nuova: { t1: e.t, x1: e.x, senzaServono: true } })).nuova;
      if (!o) return null;
      return `${calda ? base : `A ${luogo} l'entalpia esterna supera ${fmt(e.h, 1)} kJ/kg solo nell'1 % delle ore, con ${fmt(e.t, 1)} °C in media`}. Se la batteria ricevesse tutta aria esterna in quelle condizioni, senza recupero, con l'acqua nuova la porterebbe a ${fmt(o.t2, 1)} °C con ${fmt(o.Q, 1)} kW.`;
    }
    if (st.v === "recuperatore" && r.etaM >= 0 && r.etaM <= 100) return `${base}: allora, con la ripresa di oggi e la stessa efficienza, dopo il recuperatore l'aria sarebbe a ${fmt(ti + r.etaM / 100 * (v.tr - ti), 1)} °C.${quante}`;
    if (st.v === "esterna" && z.scelta && fin(v.tr)) return `${base}: allora, con questa quota e la ripresa di oggi, la miscela sarebbe a ${fmt(v.tr - r[`f${z.scelta}`] / 100 * (v.tr - ti), 1)} °C.${quante}`;
    if (st.v === "ambiente" && c.umidita) return `A ${luogo} l'umidità assoluta esterna supera ${fmt(c.umidita.xg, 1)} g/kg solo nell'1 % delle ore; nell'ambiente calcolato è ${fmt(r.x * 1000, 1)} g/kg.`;
    return null;
  }

  // ---------------------------------------------------------------- esito
  function risultati() {
    const k = attiva(), box = $("aria-risultati"), z = st.ris[k] = calcola(k);
    schema(); diagramma();
    box.innerHTML = "";
    const m = h("div", `messaggio ${z.classe}`), d = h("div"); m.id = "ver-esito";
    d.append(h("b", null, z.titolo), z.testo); m.appendChild(d); box.appendChild(m);
    if (z.cifre.length) {
      const c = h("div", "cifre");
      for (const [v, u, dec, un, et, nota] of z.cifre) {
        const q = h("div", "cifra"), b = h("b", null, fmt(v, dec));
        if (fin(v)) { b.appendChild(h("small", null, ` ${un}`)); if (fin(u)) b.appendChild(h("span", "ver-incerto", ` ± ${fmt(u, dec)}`)); }
        q.append(b, h("span", null, et)); if (nota) q.appendChild(h("small", null, nota));
        c.appendChild(q);
      }
      box.appendChild(c);
    }
    if (z.avvisi.length) { const ul = h("ul", "ver-avvisi"); z.avvisi.forEach((a) => ul.appendChild(h("li", null, a))); box.appendChild(ul); }
    if (z.righe.length) {
      if (z.r) grafico(box, k, z);
      const cs = z.classe !== "errore" ? confrontoClima(k, z) : null;
      if (cs) { const p = h("div", "ver-clima"); p.append(h("b", null, "Confronto col clima"), cs + (S.serie().sintetica ? " (Dati sintetici di prova.)" : "")); box.appendChild(p); }
      box.appendChild(h("h3", null, "Tutti i valori"));
      const w = h("div", "tabella-scorre"), t = h("table", "mensili ver-tab"), hr = t.createTHead().insertRow(), b = t.createTBody();
      ["Grandezza", ...z.colonne].forEach((x) => hr.appendChild(h("th", null, x)));
      for (const r of z.righe) { const tr = b.insertRow(); tr.appendChild(h("th", null, r.unita ? `${r.nome} (${r.unita})` : r.nome)); r.val.forEach((v, i) => tr.appendChild(h("td", "num", pm(v, r.inc[i], r.dec)))); }
      w.dataset.titolo = `${titolo}: ${VERIFICHE[st.v].nome}`; w.appendChild(t); box.appendChild(w);
      box.appendChild(h("p", "aiuto", (st.v === "batteria" ? "«Nuove, acqua di oggi»: nuova temperatura dell'acqua, ma con la portata di oggi. " : "") + "Dopo il ± c'è l'incertezza dovuta ai soli strumenti: errori indipendenti sommati in quadratura."));
    }
    if (window.EUGENIO_COLLEGAMENTO) window.EUGENIO_COLLEGAMENTO.aggiorna();
  }
  let attesa = 0;
  const programma = () => { clearTimeout(attesa); attesa = setTimeout(risultati, 160); };
  function tutto() {
    clearTimeout(attesa);
    $("ver-guida").textContent = st.v === "batteria" ? GUIDA_BATTERIA : VERIFICHE[st.v].guida;
    esempio(); disegnaCampi(); risultati();
  }

  // ---------------------------------------------------------------- quota del luogo
  const quota = campo("Quota del luogo", "m s.l.m.", st.quotaScritta ? st.quota : 0, -500, 5000, true, (v) => { st.quotaScritta = v !== null; st.quota = v === null ? 0 : v; notaQuota(); programma(); });
  quota.l.classList.add("ver-quota"); quota.i.id = "ver-quota-campo"; quota.i.placeholder = "0";
  const nq = h("p", "aiuto"); $("ver-quota").append(quota.l, nq);
  function notaQuota() { nq.textContent = `Pressione usata nei conti: ${fmt(pressione())} Pa${S.serie() && !st.quotaScritta ? ` (quota del comune scelto, ${fmt(S.serie().quota_m)} m)` : ""}.`; }
  S.su(() => { const s = S.serie(); if (!st.quotaScritta) quota.i.value = s && fin(s.quota_m) ? String(Math.round(s.quota_m)) : "0"; $("ver-luogo").firstElementChild.textContent = s ? `Comune: ${s.comune || "scelto"} (cambia o togli)` : "Scegli il comune (quota e confronto col clima)"; notaQuota(); programma(); });

  // ---------------------------------------------------------------- file: CSV nel browser, PDF dal servizio comune dei documenti
  const daEsportare = () => Object.keys(DEF).filter((k) => k === attiva() || st.toccata[k]);
  const nomeDi = (k) => VERIFICHE[DEF[k].v].nome + (DEF[k].tipo ? ` (${DEF[k].tipo})` : "");
  const valoreTesto = (c, v) => (scelta(c) ? c[4].find((o) => o[0] === v)[1] : v);
  const oggi = () => new Date().toLocaleDateString("it-IT", { day: "2-digit", month: "2-digit", year: "numeric" });
  function scaricaBlob(blob, nome) { const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = nome; document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 2000); }
  function messaggio(t, e) { const m = $("ver-messaggio"); m.textContent = t; m.classList.toggle("errore", !!e); }
  const luogo = () => { const s = S.serie(); return `${s ? `${s.comune || ""}${s.sintetica ? " (dati sintetici di prova)" : ""}, ` : ""}pressione ${fmt(pressione())} Pa`; };
  function csv() {
    const c = (v, d = 4) => (typeof v === "string" ? (/[;"\n]/.test(v) ? `"${v.replace(/"/g, '""')}"` : v) : fin(v) ? String(+v.toFixed(d)).replace(".", ",") : "");
    const righe = [`Fonte: EuGEnio – eugenio.statocritico.it (CC BY 4.0), ${oggi()}`, `${titolo};${c(luogo())}`];
    for (const k of daEsportare()) {
      const z = calcola(k), v = st.val[k];
      righe.push("", c(nomeDi(k)) + (st.toccata[k] ? "" : ";numeri d'esempio, non misure"), "Dato;Valore;Unità;Incertezza (±)");
      const u = incertezzeDi(k, v);
      for (const g of DEF[k].gruppi) for (const f of g.campi) if (visibile(k, f[0]) && v[f[0]] !== null) righe.push([c(`${g.titolo.replace(/ \(.*/, "")}: ${f[1]}`), c(valoreTesto(f, v[f[0]])), c(f[2]), c(u[f[0]])].join(";"));
      righe.push("", ["Risultato", "Unità", ...(z.colonne || []).flatMap((x) => [c(x), "±"])].join(";"));
      for (const r of z.righe) righe.push([c(r.nome), c(r.unita), ...r.val.flatMap((x, i) => [c(x), c(r.inc[i])])].join(";"));
      righe.push(`Esito;${c(`${z.titolo}. ${z.testo}`)}`, ...z.avvisi.map((a) => `Avviso;${c(a)}`));
    }
    righe.push("", ...METODO.map((m) => c(m)));
    return righe.join("\r\n");
  }
  const FONTI = [
    { testo: "M. Wetter, Simulation Model: Finned Water-to-Air Coil Without Condensation, Lawrence Berkeley National Laboratory, LBNL-42355, 1999", url: "https://escholarship.org/uc/item/2h85k288" },
    { testo: "EnergyPlus Engineering Reference, batterie ad acqua (come cambia la conduttanza con portate e temperature)", url: "https://bigladdersoftware.com/epx/docs/8-5/engineering-reference/coils.html" },
    { testo: "Purdue University, ME 418, Heat exchangers for cooling and dehumidification (metodo di Braun per la batteria bagnata, esempio 2.1 usato come prova)", url: "https://www.purdue.edu/freeform/me418/wp-content/uploads/sites/30/2024/09/Chapter-SM-2-HX_for_Cooling.pdf" },
    { testo: "CoolProp 8.2, proprietà di acqua e acqua glicolata", url: "http://www.coolprop.org/" },
  ];
  const METODO = [
    "È una verifica di massima, dalle misure in campo: non sostituisce la selezione del costruttore, un collaudo o una prova secondo norma.",
    "Batteria: dalle quattro temperature e dalla potenza si ricava la conduttanza UA (metodo ε-NTU). Se aria e acqua danno potenze diverse si usa la media, o quella scelta, e le portate si correggono di conseguenza.",
    "Con altre portate e temperature UA cambia: dal lato aria con la portata alla 0,8, dal lato acqua alla 0,85, con le correzioni di temperatura di Wetter ed EnergyPlus. Senza dati del costruttore si suppone che due terzi della resistenza stiano dal lato aria: il valore si può cambiare negli altri dati della batteria. Quelle leggi sono nate per batterie asciutte: con la condensa sono un'approssimazione in più. Sporco e aria nei tubi restano quelli di oggi.",
    "Con pochissima acqua il moto nei tubi può diventare laminare e la resa scende più di quanto dica il calcolo. I ranghi in più si suppongono uguali a quelli esistenti, con la stessa velocità dell'acqua nei tubi.",
    "Batteria fredda con condensa: la differenza media di temperatura non vale, perché l'aria cede anche vapore. Si usa la differenza media di entalpia fra l'aria e l'aria satura alla temperatura dell'acqua (metodo di Threlkeld e Braun). Sull'esempio 2.1 della Purdue University il calcolo dà la stessa potenza entro lo 0,1 %; contro un'integrazione passo per passo resta entro il 3 %.",
    "Stato dell'ambiente: bilancio a regime di calore e vapore, con l'aria dell'ambiente ben mescolata e senza infiltrazioni.",
    "Recuperatore: l'efficienza è il rapporto fra temperature. Con portate diverse il rapporto sulla sola mandata inganna, quindi la pagina la riporta a portate uguali con la stessa conduttanza (schema in controcorrente). La targa vale nelle sue condizioni di prova: portata e temperature diverse da quelle danno un'efficienza diversa anche a un recuperatore sano.",
    "Quota di aria esterna: (ripresa − miscela)/(ripresa − esterna), con la temperatura o la CO₂. Se ripresa ed esterna si somigliano, piccoli errori di misura diventano grandi errori sulla quota.",
    "SFP: potenza elettrica assorbita diviso portata d'aria. Il rendimento comprende ventilatore, trasmissione, motore e inverter.",
    "Incertezza: ogni misura viene spostata della sua precisione e gli effetti si sommano in quadratura, come errori indipendenti. Non comprende gli errori di posizione della sonda né le ipotesi del metodo.",
  ];
  async function documento() {
    const sezioni = [], attuale = attiva();
    for (const k of daEsportare()) {
      const z = calcola(k), v = st.val[k], u = incertezzeDi(k, v), blocchi = [{ tipo: "paragrafo", testo: `${z.titolo}. ${z.testo}` }];
      if (!st.toccata[k]) blocchi.unshift({ tipo: "avvertenza", testo: "Numeri d'esempio, non misure." });
      z.avvisi.forEach((a) => blocchi.push({ tipo: "avvertenza", testo: a }));
      if (z.righe.length) blocchi.push({ tipo: "tabella", titolo: "Risultati (± incertezza degli strumenti)", intestazioni: ["Grandezza", ...z.colonne], righe: z.righe.map((r) => [r.unita ? `${r.nome} (${r.unita})` : r.nome, ...r.val.map((x, i) => pm(x, r.inc[i], r.dec))]) });
      blocchi.push({ tipo: "tabella", titolo: "Dati inseriti", intestazioni: ["Dato", "Valore", "Unità", "±"], righe: DEF[k].gruppi.flatMap((g) => g.campi.filter((f) => visibile(k, f[0]) && v[f[0]] !== null).map((f) => [`${g.titolo.replace(/ \(.*/, "")}: ${f[1]}`, scelta(f) ? valoreTesto(f, v[f[0]]) : fmt(v[f[0]], v[f[0]] % 1 ? 2 : 0), f[2], fin(u[f[0]]) ? fmt(u[f[0]], u[f[0]] % 1 ? 1 : 0) : ""])) });
      if (k === attuale && D.strati().length && !$("diagramma-aria").hidden) {
        const b = new Uint8Array(await (await D.png(1.5)).arrayBuffer());
        let s = ""; for (let i = 0; i < b.length; i += 8192) s += String.fromCharCode(...b.subarray(i, i + 8192));
        if (b.length < 1400 * 1024) blocchi.push({ tipo: "immagine", formato: "png", dati: btoa(s), didascalia: "Diagramma dell'aria umida", larghezza_cm: 16 });
      }
      sezioni.push({ titolo: nomeDi(k), blocchi });
    }
    sezioni.push({ titolo: "Metodo e limiti", blocchi: [{ tipo: "elenco", voci: METODO }] });
    const s = S.serie(), fonti = FONTI.slice();
    if (s && s.fonte) fonti.push({ testo: `Serie oraria del comune (solo per la quota): ${s.fonte}` });
    return { titolo, sottotitolo: `Verifica dalle misure: ${luogo()}`.slice(0, 300), nome_file: "verifica_uta_esistente", sezioni, fonti };
  }
  async function pdf() {
    const b = $("ver-pdf"); b.disabled = true; b.setAttribute("aria-busy", "true"); messaggio("Preparo il rapporto…");
    try {
      let r;
      const doc = await documento();
      try { r = await fetch("/api/report?formato=pdf", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(doc) }); } catch (e) { throw new Error("Server non raggiungibile: riprova più tardi. Il CSV si prepara anche senza server."); }
      if (!r.ok || /text\/html/i.test(r.headers.get("Content-Type") || "")) throw new Error(r.status === 429 ? "Hai raggiunto il limite di rapporti per ora: riprova tra qualche minuto." : `Rapporto non preparato (errore ${r.status}). Il CSV si prepara anche senza server.`);
      const nome = (window.EUGENIO_REPORT && window.EUGENIO_REPORT.nomeDaIntestazione(r.headers.get("Content-Disposition"))) || "verifica_uta_esistente.pdf";
      scaricaBlob(await r.blob(), nome); messaggio(`Download avviato: ${nome}.`);
    } catch (e) { messaggio(e.message, true); } finally { b.disabled = false; b.removeAttribute("aria-busy"); }
  }
  $("ver-csv").addEventListener("click", () => { scaricaBlob(new Blob(["\ufeff" + csv()], { type: "text/csv;charset=utf-8" }), "eugenio-verifica-uta.csv"); messaggio("Download avviato: eugenio-verifica-uta.csv."); });
  $("ver-pdf").addEventListener("click", pdf);
  {
    const ul = h("ul"); METODO.forEach((m) => ul.appendChild(h("li", null, m)));
    const f = h("ul"); FONTI.forEach((q) => { const li = h("li"), a = h("a", null, q.testo); a.href = q.url; a.rel = "noopener"; li.appendChild(a); f.appendChild(li); });
    $("ver-metodo").append(ul, h("p", "aiuto", "Fonti"), f);
  }

  disegnaScelta(); notaQuota(); tutto();
  document.addEventListener("eugenio:aspetto", schema);
  window.EUGENIO_ARIA_PAGINA = { diagramma: D, scelta: S, calcolo: API, stato: st, risultati: () => st.ris[attiva()], csv, documento };
})(typeof self !== "undefined" ? self : globalThis);
