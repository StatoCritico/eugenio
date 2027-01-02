"use strict";
// Ecobonus e Conto Termico: regole e conti (31/12/2026). Solo calcoli, senza DOM; pagina in edificio_pagine.js, prove con node.
// Le regole stanno tutte in REGOLE, con la fonte e la data di lettura: quando cambia una norma si cambia lì.
//  Ecobonus       art. 360-ter del testo unico delle imposte sui redditi (D.Lgs. 117/2026), inserito dall'art. 1, comma 19, della
//                 L. 30/12/2026 n. 242 (GU n. 302 del 30/12/2026, S.O. n. 48): spese del 2027. Requisiti: DM 6/8/2020, All. E e F.
//  Conto Termico  DM 7/8/2025 (GU n. 224 del 26/9/2025). Il decreto correttivo firmato il 26/11/2026 NON è in queste regole.
(function (radice) {
  const fin = (x) => typeof x === "number" && Number.isFinite(x), ZONE = ["A", "B", "C", "D", "E", "F"];
  const perZona = (v) => Object.fromEntries(ZONE.map((z, i) => [z, v[i]]));
  const REGOLE = {
    letto: "31/12/2026",
    // DM 6/8/2020, Allegato E, Tabella 1 (W/m²K); uguali nell'Allegato 1 del DM 7/8/2025
    U: { tetto: perZona([0.27, 0.27, 0.27, 0.22, 0.20, 0.19]), pavimento: perZona([0.40, 0.40, 0.30, 0.28, 0.25, 0.23]),
      parete: perZona([0.38, 0.38, 0.30, 0.26, 0.23, 0.22]), finestre: perZona([2.60, 2.60, 1.75, 1.67, 1.30, 1.00]) },
    ecobonus: { anno: 2027, abitazione: 0.5, altri: 0.36, unita: 96000, parti: 40000, rate: 10, quotaInvolucro: 0.25,
      // DM 6/8/2020, Allegato F, Tabella 1; con inverter il minimo scende del 5 %
      cop: { "aria/aria": 3.9, "aria/acqua": [4.1, 3.8, 35], "salamoia/aria": 4.3, "salamoia/acqua": 4.3, "acqua/aria": 4.7, "acqua/acqua": 5.1 }, inverter: 0.95,
      fonti: [["L. 30/12/2026 n. 242, art. 1, comma 19 (art. 360-ter del testo unico delle imposte sui redditi)", "https://www.gazzettaufficiale.it/eli/gu/2026/12/30/302/so/48/sg/pdf"],
        ["DM 6/8/2020, requisiti tecnici", "https://www.gazzettaufficiale.it/eli/id/2020/10/05/20A05394/sg"], ["ENEA – Detrazioni fiscali", "https://www.efficienzaenergetica.enea.it/detrazioni-fiscali.html"]] },
    conto: { massimo: 0.65, quota: 0.40, quotaFredda: 0.50, quotaInsieme: 0.55, ue: 0.10,
      costi: { tetto: { esterno: 300, interno: 150, ventilato: 350 }, pavimento: { esterno: 170, interno: 150 }, parete: { esterno: 200, interno: 100, ventilato: 250 },
        finestre: perZona([700, 700, 700, 800, 800, 800]), schermature: 250 }, tettoInvolucro: 1000000, tettoFinestre: 500000, tettoSchermature: 90000,
      Quf: perZona([600, 850, 1100, 1400, 1700, 1800]),
      // [Ci fino a 35 kW, Ci oltre, ηs minima %, SCOP minimo]; acqua a 35 °C: minimi per la bassa temperatura
      pdc: { "aria/aria split (fino a 12 kW)": [0.070, null, 149, 3.8], "aria/aria VRF": [0.150, 0.055, 137, 3.5], "aria/acqua, media temperatura": [0.150, 0.060, 110, 2.825], "aria/acqua, bassa temperatura": [0.150, 0.060, 125, 3.2],
        "acqua/acqua, media temperatura": [0.160, 0.060, 110, 2.95], "acqua/acqua, bassa temperatura": [0.160, 0.060, 125, 3.325], "geotermica (salamoia/acqua), media temperatura": [0.160, 0.060, 110, 2.825], "geotermica (salamoia/acqua), bassa temperatura": [0.160, 0.060, 125, 3.2] },
      solare: { soglie: [12, 50, 200, 500], acs: [0.35, 0.32, 0.13, 0.12, 0.11], riscaldamento: [0.36, 0.33, 0.13, 0.12, 0.11] },
      fonti: [["DM 7/8/2025, Conto Termico 3.0 (GU n. 224 del 26/9/2025)", "https://www.gazzettaufficiale.it/eli/gu/2025/09/26/224/sg/pdf"],
        ["GSE – avviso del 18/12/2026 sul decreto correttivo", "https://www.gse.it/servizi-per-te_site/news_site/Pagine/conto-termico-3-adeguamento-del-portaltermico-al-decreto-correttivo.aspx"]] } };

  const NOMI = { parete: "Isolamento delle pareti", tetto: "Isolamento del tetto", pavimento: "Isolamento del pavimento", finestre: "Finestre con infissi", schermature: "Schermature solari",
    pdc: "Pompa di calore al posto dell'impianto", solare: "Solare termico per l'acqua calda", scaldacqua: "Scaldacqua a pompa di calore", regolazione: "Controllo da remoto degli impianti", altro: "Altre spese ammesse (asseverazione, APE)" };
  const esito = (ok, testo) => ({ esito: ok === null ? "da verificare" : ok ? "rispettato" : "non rispettato", testo });
  const it = (v, d = 2) => v.toFixed(d).replace(".", ",");
  function copMinimo(tipo, kw, inverter) {
    const c = REGOLE.ecobonus.cop[tipo], m = Array.isArray(c) ? (kw > c[2] ? c[1] : c[0]) : c;
    return fin(m) ? m * (inverter ? REGOLE.ecobonus.inverter : 1) : null;
  }

  // v: { chi: "unita"|"parti", unita (n), abitazione (bool: proprietario o titolare di diritto reale, abitazione principale), zona, disperdente (m²),
  //      giaDetratte (€ di spese già detratte per lo stesso intervento, lavori in prosecuzione), imposta (€ all'anno, facoltativa),
  //      lavori: { parete: {spesa, m2, U}, …, finestre: {spesa, m2, U}, schermature: {spesa}, pdc: {spesa, tipo, kw, cop, inverter}, … } }
  function ecobonus(v) {
    const R = REGOLE.ecobonus, L = v.lavori || {}, righe = [], opache = ["parete", "tetto", "pavimento"].filter((k) => L[k] && L[k].spesa > 0);
    const m2 = opache.reduce((s, k) => s + (L[k].m2 || 0), 0), quota = v.disperdente > 0 ? m2 / v.disperdente : null;
    for (const k of Object.keys(NOMI)) {
      const x = L[k];
      if (!x || !(x.spesa > 0)) continue;
      const c = [];
      if (REGOLE.U[k]) { const lim = v.zona ? REGOLE.U[k][v.zona] : null; c.push(lim && fin(x.U) ? esito(x.U <= lim + 1e-9, `U dopo i lavori ${it(x.U, 3)} contro ${it(lim)} W/m²K (zona ${v.zona})`) : esito(null, "servono la zona climatica e la U dopo i lavori")); }
      if (opache.includes(k)) c.push(quota === null ? esito(null, "serve la superficie disperdente dell'edificio") : esito(quota > R.quotaInvolucro, `superfici opache isolate: ${it(100 * quota, 1)} % dell'involucro disperdente, serve più del 25 %`));
      if (k === "pdc") { const m = copMinimo(x.tipo, x.kw, x.inverter); c.push(m && fin(x.cop) ? esito(x.cop >= m - 1e-9, `COP ${it(x.cop)} contro ${it(m)} (${x.tipo}${x.inverter ? ", con inverter" : ""})`) : esito(null, "servono tipo e COP dal catalogo")); }
      if (["schermature", "solare", "scaldacqua", "regolazione"].includes(k)) c.push(esito(null, "requisiti del DM 6/8/2020 da controllare sulla scheda del prodotto"));
      righe.push({ id: k, nome: NOMI[k], spesa: x.spesa, controlli: c, ammessa: !c.some((y) => y.esito === "non rispettato") });
    }
    const n = Math.max(1, Math.round(v.unita || 1)), parti = v.chi === "parti", tetto = Math.max(0, (parti ? R.parti * n : R.unita) - (v.giaDetratte || 0));
    const ammesse = righe.filter((r) => r.ammessa).reduce((s, r) => s + r.spesa, 0), spesa = Math.min(ammesse, tetto), aliquota = v.abitazione ? R.abitazione : R.altri;
    const detrazione = spesa * aliquota, rata = detrazione / R.rate, utile = fin(v.imposta) ? Math.min(rata, Math.max(0, v.imposta)) : rata;
    return { righe, quota, tetto, ammesse, spesa, oltre: Math.max(0, ammesse - tetto), escluse: righe.filter((r) => !r.ammessa).reduce((s, r) => s + r.spesa, 0), aliquota, detrazione, rata, utile,
      persa: (rata - utile) * R.rate, flussi: new Array(R.rate).fill(utile), totale: righe.reduce((s, r) => s + r.spesa, 0) };
  }

  // v: { soggetto: "pa"|"terziario"|"residenziale", pieno (bool: 100 % delle spese, art. 11 c. 2), zona, ue (bool), lavori: come sopra con posa per le opache
  //      (esterno/interno/ventilato), pdc: {spesa, tipo, kw, scop}, solare: {spesa, m2, qu (kWh/m² anno dalla certificazione), uso} } }
  function contoTermico(v) {
    const R = REGOLE.conto, L = v.lavori || {}, righe = [], dueTitoli = !!(L.pdc && L.pdc.spesa > 0), opache = ["parete", "tetto", "pavimento"].filter((k) => L[k] && L[k].spesa > 0);
    const massimo = v.pieno && v.soggetto === "pa" ? 1 : R.massimo, fredda = v.zona === "E" || v.zona === "F";
    let involucro = 0;
    const agg = (k, incentivo, anni, controlli, extra = {}) => { const spesa = L[k].spesa, ok = !controlli.some((y) => y.esito === "non rispettato"), val = ok ? Math.max(0, Math.min(incentivo, massimo * spesa)) : 0; righe.push({ id: k, nome: NOMI[k], spesa, incentivo: val, anni, controlli, ammessa: ok, ...extra }); return val; };
    const efficienza = v.soggetto === "residenziale" ? [esito(false, "i lavori sull'edificio sono ammessi solo per le amministrazioni pubbliche e, per i privati, negli edifici del terziario")] : [];
    for (const k of [...opache, ...(L.finestre && L.finestre.spesa > 0 ? ["finestre"] : [])]) {
      const x = L[k], lim = v.zona ? REGOLE.U[k][v.zona] : null, c = [...efficienza], cu = k === "finestre" ? (v.zona ? R.costi.finestre[v.zona] : null) : (R.costi[k][x.posa] ?? R.costi[k].esterno);
      c.push(lim && fin(x.U) ? esito(x.U <= lim + 1e-9, `U dopo i lavori ${it(x.U, 3)} contro ${it(lim)} W/m²K (zona ${v.zona})`) : esito(null, "servono la zona climatica e la U dopo i lavori"));
      if (!(cu > 0) || !(x.m2 > 0)) { c.push(esito(null, "servono i metri quadri e la zona climatica")); agg(k, 0, 5, c); continue; }
      const insieme = dueTitoli && opache.length > 0, q = Math.min(1, insieme ? R.quotaInsieme : fredda && k !== "finestre" ? R.quotaFredda : R.quota), ammissibile = Math.min(x.spesa, cu * x.m2);
      let inc = ammissibile * (massimo === 1 ? 1 : q * (1 + (v.ue ? R.ue : 0)));
      if (k === "finestre") inc = Math.min(inc, R.tettoFinestre); else { inc = Math.min(inc, R.tettoInvolucro - involucro); }
      const preso = agg(k, inc, 5, c, { ammissibile, quota: massimo === 1 ? 1 : q });
      if (k !== "finestre") involucro += preso;
    }
    if (L.schermature && L.schermature.spesa > 0) { const x = L.schermature, amm = x.m2 > 0 ? Math.min(x.spesa, R.costi.schermature * x.m2) : 0; agg("schermature", Math.min(R.tettoSchermature, amm * (massimo === 1 ? 1 : R.quota * (1 + (v.ue ? R.ue : 0)))), 5, [...efficienza, x.m2 > 0 ? esito(null, "vanno abbinate alle finestre: condizioni da controllare sul decreto") : esito(null, "servono i metri quadri")], { ammissibile: amm }); }
    if (dueTitoli) {
      const x = L.pdc, t = R.pdc[x.tipo], c = [];
      if (!t || !v.zona || !(x.kw > 0) || !(x.scop > 1)) { c.push(esito(null, "servono tipo, potenza, SCOP e zona climatica")); agg("pdc", 0, 2, c); }
      else {
        const ci = x.kw <= 35 ? t[0] : t[1], anni = x.kw <= 35 ? 2 : 5; c.push(esito(x.scop >= t[3] - 1e-9, `SCOP ${it(x.scop)} contro ${it(t[3], 3)}`));
        if (ci === null || (t[1] === null && x.kw > 12)) c.push(esito(false, "gli split sono ammessi fino a 12 kW"));
        const eta = x.scop / 2.5 * 100 - 3, kp = eta / t[2], qu = x.kw * R.Quf[v.zona], ei = qu * (1 - 1 / x.scop) * kp, annuo = (ci || 0) * ei;   // ηs dallo SCOP: Reg. UE 813/2013, coefficiente 2,5 e correzione 3 punti
        agg("pdc", annuo * anni, anni, c, { annuo, kp, energia: ei });
      }
    }
    if (L.solare && L.solare.spesa > 0) {
      const x = L.solare;
      if (!(x.m2 > 0) || !(x.qu > 0)) agg("solare", 0, 2, [esito(null, "servono i metri quadri lordi e l'energia per m² della certificazione Solar Keymark (Würzburg)")]);
      else { const k = R.solare.soglie.findIndex((q, i) => (i === 0 ? x.m2 < q : x.m2 <= q)), ci = (R.solare[x.uso] || R.solare.acs)[k < 0 ? 4 : k], anni = x.m2 <= 50 ? 2 : 5, annuo = ci * x.qu * x.m2; agg("solare", annuo * anni, anni, [esito(null, "certificazione Solar Keymark da avere")], { annuo }); }
    }
    const totale = righe.reduce((s, r) => s + r.incentivo, 0), flussi = new Array(5).fill(0);
    const unica = v.soggetto === "pa" || (fin(v.sogliaUnica) ? totale <= v.sogliaUnica : false);
    if (unica) flussi[0] = totale; else righe.forEach((r) => { for (let a = 0; a < r.anni; a++) flussi[a] += r.incentivo / r.anni; });
    return { righe, totale, spesa: righe.reduce((s, r) => s + r.spesa, 0), flussi, unica, massimo, correttivo: false };
  }

  const X = { REGOLE, ZONE, NOMI, copMinimo, ecobonus, contoTermico };
  radice.EUGENIO_INCENTIVI = X;
  if (typeof module !== "undefined" && module.exports) module.exports = X;
})(typeof self !== "undefined" ? self : globalThis);
