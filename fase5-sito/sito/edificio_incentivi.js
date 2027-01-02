"use strict";
// Edifici › Ecobonus e Conto Termico. Calcolo e uscite della pagina; dati dell'edificio, sole e tabelle vengono da edificio_pagine.js
// (window.EUGENIO_EDIFICI_COMUNE), da caricare prima. Formule in fase5-sito/FORMULE_EDIFICI.md.
(function () {
  const C = window.EUGENIO_EDIFICI_COMUNE;
  if (!C) return;
  const { PAGINA, N, I, M, SETT, CO2_GAS, CO2_EL, num, val, pct, acceso, perc, uso, scelta, acs, reale, testoReale, cifra, cifre, sezione, testoSezione } = C;
  let E, $, h, fmt, st;                            // api di edificio3d.js e di sole_grafici.js, pronte in collega()
  const collega = (x) => { ({ E, $, h, fmt, st } = x); };

  // ================================================================== Ecobonus e Conto Termico
  // quantità dall'edificio, U dopo i lavori dallo spessore; l'utente scrive le spese
  const LAVORI = ["parete", "tetto", "pavimento", "finestre", "schermature", "pdc", "solare", ...(PAGINA === "ecobonus" ? ["scaldacqua", "regolazione", "altro"] : [])];
  function lavori(x) {
    const l = val("iso-lambda", 0.035), vet = SETT.reduce((s, k) => s + x.ed.superfici[k].vetrata, 0), op = SETT.reduce((s, k) => s + x.ed.superfici[k].opaca, 0), out = {}, i = {};
    const m2 = { parete: op, tetto: x.b.areaT, pavimento: x.ed.pavimento, finestre: vet, schermature: ["E", "SE", "S", "SO", "O"].reduce((s, k) => s + x.ed.superfici[k].vetrata, 0) };
    for (const k of LAVORI) {
      if (!acceso(`lav-${k}`)) continue;
      const o = { spesa: val(`spesa-${k}`, 0), m2: val(`m2-${k}`, m2[k] ?? null) };
      if (["parete", "tetto", "pavimento"].includes(k)) { const lim = zonaScelta() ? I.REGOLE.U[k][zonaScelta()] : null, minimo = lim ? Math.max(1, Math.ceil(100 * l * (1 / lim - 1 / x.inv.U[k]) - 1e-6)) : { parete: 12, tetto: 16, pavimento: 8 }[k], cm = val(`cm-${k}`, minimo); $(`cm-${k}`).placeholder = fmt(minimo); o.U = N.conIsolante(x.inv.U[k], cm, l); o.cm = cm; o.posa = $(`posa-${k}`) ? $(`posa-${k}`).value : "esterno"; const quota = m2[k] > 0 ? Math.min(1, o.m2 / m2[k]) : 0; i[k] = { cm, lambda: l, quota, posa: o.posa }; }
      if (k === "finestre") { o.U = val("u-finestre-nuove", 1.3); i.finestre = { U: o.U, g: val("g-finestre-nuove", 0.5), quota: vet > 0 ? Math.min(1, o.m2 / vet) : 0 }; }
      if (k === "schermature") i.schermo = 0.2;
      if (k === "pdc") Object.assign(o, { tipo: $("pdc-tipo").value, kw: num("pdc-potenza"), cop: num("pdc-cop"), scop: num("pdc-scop"), inverter: acceso("pdc-inverter") });
      if (k === "solare") Object.assign(o, { m2: val("m2-solare", null), qu: num("solare-qu"), uso: "acs" });
      out[k] = o;
    }
    const y = N.applica(x.inv, x.us, i, x.ed);            // le quote di superficie le pesa applica()
    const dopo = N.bilancio(x.ed, y.inv, y.uso, x.b.clima, x.b.sole);
    if (out.pdc && !(out.pdc.kw > 0)) out.pdc.kw = Math.max(1, Math.round(N.tagliaPdc(dopo.regime, x.r.tProgetto, val("pdc-mandata", 55)) * 10) / 10);      // macchina scelta sull'edificio già isolato, a 7/35 °C
    return { lavori: out, dopo };
  }
  function risparmio(x, L) {
    const R = reale(x.r, x.b.clima), k = R && R.rapporto ? R.rapporto : 1, eta = pct("rendimento", 75), cl = x.b.clima, prima = x.r.anno.riscaldamento * k, dopo = L.dopo.anno.riscaldamento * k, a = acs(cl);
    const gas0 = N.gasDaCalore(prima + a.annuo, eta); let gas = N.gasDaCalore(dopo + a.annuo, eta), el = 0, P = null, sol = 0;
    if (L.lavori.solare && L.lavori.solare.m2 > 0) { const t = x.b.tetti.map((_, i) => x.b.sole[`t${i}`]).sort((u, w) => w.reduce((s, v) => s + v, 0) - u.reduce((s, v) => s + v, 0))[0]; if (t) { sol = N.solareTermico(t, a, cl, { area: L.lavori.solare.m2, eta0: 0.75, a1: 3.8, a2: 0.015, accumulo: L.lavori.solare.m2 * 60 }).utile; gas = N.gasDaCalore(dopo + a.annuo - sol, eta); } }
    if (L.lavori.pdc) { P = N.pompaCalore(L.dopo.caldo.map((v) => v * k), null, cl, { potenza: L.lavori.pdc.kw, cop: L.lavori.pdc.cop || 4, mandata: val("pdc-mandata", 55), tProgetto: x.r.tProgetto, brina: 0.1, acsT: 52, acs: false }); el = P.elettrica; gas = N.gasDaCalore(P.integrazione + a.annuo - sol, eta); }
    const pg = num("prezzo-gas"), pe = num("prezzo-el"), euro = pg && (!el || pe) ? (gas0 - gas) * pg - el * (pe || 0) : null;
    return { gas0, gas, el, euro, k, calore: 1 - (x.r.anno.riscaldamento ? L.dopo.anno.riscaldamento / x.r.anno.riscaldamento : 0), co2: ((gas0 - gas) * CO2_GAS - el * CO2_EL) / 1000, nota: testoReale(R) };
  }
  function tabellaControlli(box, righe, colonne) {
    sezione(box, "Lavori e requisiti", [["Lavoro"], ["Spesa €", 1], ...colonne.map((c) => [c[0], 1]), ["Controlli"]], righe.map((r) => { const d = h("div"); r.controlli.forEach((c) => d.appendChild(h("p", `controllo ${c.esito === "rispettato" ? "va" : c.esito === "non rispettato" ? "non-va" : "da-vedere"}`, `${c.esito[0].toUpperCase()}${c.esito.slice(1)}: ${c.testo}. `))); return { celle: [r.nome, fmt(r.spesa), ...colonne.map((c) => c[1](r)), d] }; }));
  }
  function economia(box, spesa, contributi, risp) {
    sezione(box, "Energia", [["Voce"], ["Oggi", 1], ["Dopo", 1]], [{ celle: ["Gas, Smc all'anno (con l'acqua calda)", fmt(risp.gas0), fmt(risp.gas)] }, ...(risp.el ? [{ celle: ["Elettricità della pompa di calore, kWh", "0", fmt(risp.el)] }] : []), { celle: ["Calore per il riscaldamento", "100 %", perc(1 - risp.calore)] }, { celle: ["CO₂ evitata, t all'anno", "", fmt(risp.co2, 1)] }], risp.nota || "Scrivi il consumo vero nel passo «Com'è fatto»: i risparmi diventano più affidabili.");
    if (risp.euro === null) { box.appendChild(h("p", "aiuto", "Per il tempo di ritorno scrivi i prezzi delle tue bollette.")); return; }
    const c = N.ritorno(spesa, risp.euro, { contributi, tasso: pct("tasso", 6) }), s = N.ritorno(spesa, risp.euro, { tasso: pct("tasso", 6) }), a = (v) => (v === null ? "oltre 20 anni" : `${fmt(v, 1)} anni`);
    sezione(box, "Conti in 20 anni", [["Voce"], ["Con l'incentivo", 1], ["Senza", 1]], [{ celle: ["Risparmio in bolletta, €/anno", fmt(risp.euro), fmt(risp.euro)] }, { celle: ["Tempo di ritorno", a(c.semplice), a(s.semplice)] }, { celle: ["Valore attuale netto, €", fmt(c.van), fmt(s.van)] }], `Prezzi costanti, tasso reale ${perc(pct("tasso", 6), 1)}, nessun costo di manutenzione. È una stima per orientarsi, non una consulenza fiscale o finanziaria.`);
  }
  const zonaScelta = () => $("zona-climatica").value || (M.dpr && M.dpr.zona) || null;
  const fonti = (l) => l.map(([t, u]) => `${t}: ${u}`);
  function calcolaEcobonus(x, box) {
    const L = lavori(x), r = I.ecobonus({ chi: $("eco-chi").value, unita: val("eco-unita", 1), abitazione: acceso("eco-abitazione"), zona: zonaScelta(), disperdente: st.geometria.superficie_disperdente, giaDetratte: val("eco-gia", 0), imposta: num("eco-imposta") ?? undefined, lavori: L.lavori });
    if (!r.righe.length) throw new Error("accendi almeno un lavoro e scrivi la spesa del preventivo");
    box.appendChild(cifre(cifra(fmt(r.detrazione), "€", "detrazione in dieci anni", `${perc(r.aliquota)} di ${fmt(r.spesa)} €`), cifra(fmt(r.rata), "€", "all'anno, per dieci anni", r.persa > 0 ? `con la tua imposta ne usi ${fmt(r.utile)}: perdi ${fmt(r.persa)} €` : null), cifra(fmt(r.tetto), "€", "spesa massima ammessa", r.oltre > 0 ? `${fmt(r.oltre)} € restano fuori` : "non superata")));
    if (r.escluse > 0) box.appendChild(h("p", "messaggio attenzione", `${fmt(r.escluse)} € non sono contati: il lavoro non rispetta un requisito, vedi la tabella.`));
    tabellaControlli(box, r.righe, []);
    economia(box, r.totale, r.flussi, risparmio(x, L));
    testoSezione("Regole usate", [`Spese del 2027. Regole lette il ${I.REGOLE.letto} sulle fonti ufficiali.`, ...fonti(I.REGOLE.ecobonus.fonti)]);
  }
  function calcolaConto(x, box) {
    const L = lavori(x), r = I.contoTermico({ soggetto: $("ct-soggetto").value, pieno: acceso("ct-pieno"), ue: acceso("ct-ue"), zona: zonaScelta(), lavori: L.lavori });
    if (!r.righe.length) throw new Error("accendi almeno un lavoro e scrivi la spesa del preventivo");
    box.appendChild(cifre(cifra(fmt(r.totale), "€", "incentivo in tutto", r.spesa ? `${perc(r.totale / r.spesa)} della spesa` : null), cifra(r.unica ? "1" : fmt(Math.max(...r.righe.map((y) => (y.incentivo > 0 ? y.anni : 0)))), r.unica ? "rata" : "rate", "annuali", null), cifra(fmt(Math.max(0, r.spesa - r.totale)), "€", "restano a tuo carico", null)));
    tabellaControlli(box, r.righe, [["Incentivo €", (y) => fmt(y.incentivo)], ["Anni", (y) => String(y.anni)]]);
    economia(box, r.spesa, r.flussi, risparmio(x, L));
    testoSezione("Regole usate", ["DM 7/8/2025, senza il decreto correttivo firmato il 26/11/2026: con le regole nuove il risultato può cambiare.", ...fonti(I.REGOLE.conto.fonti)]);
  }

  C.registra("ecobonus", { collega, calcola: calcolaEcobonus });
  C.registra("conto", { collega, calcola: calcolaConto });
})();
