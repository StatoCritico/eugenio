"use strict";
// Edifici › Pompe di calore e solare termico. Calcolo e uscite della pagina; dati dell'edificio, sole e tabelle vengono da edificio_pagine.js
// (window.EUGENIO_EDIFICI_COMUNE), da caricare prima. Formule in fase5-sito/FORMULE_EDIFICI.md.
(function () {
  const C = window.EUGENIO_EDIFICI_COMUNE;
  if (!C) return;
  const { N, M, SETT, NOMI_SETT, CO2_GAS, CO2_EL, num, val, pct, acceso, perc, kwh, scelta, acs, reale, cifra, cifre, sezione, grafico } = C;
  let A, $, h, fmt, st;                            // api di edificio3d.js e di sole_grafici.js, pronte in collega()
  const collega = (x) => { ({ A, $, h, fmt, st } = x); };

  // ================================================================== Pompe di calore e solare termico
  function calcolaImpianti(x, box) {
    const r = x.r, cl = x.b.clima, R = reale(r, cl), k = R && R.rapporto && acceso("usa-reale") ? R.rapporto : 1, caldo = k === 1 ? r.caldo : r.caldo.map((v) => v * k), a = acs(cl), conAcs = acceso("pdc-acs");
    const eta = pct("rendimento", 75), man = val("pdc-mandata", 55), pot = val("pdc-potenza", Math.ceil(10 * N.tagliaPdc(r.regime * k, r.tProgetto, man, pct("pdc-brina", 10))) / 10);
    const p = { potenza: pot, cop: val("pdc-cop", 4), mandata: man, tProgetto: r.tProgetto, brina: pct("pdc-brina", 10), limite: num("pdc-limite"), acsT: val("acs-temperatura", 45) + 7, acs: conAcs }, P = N.pompaCalore(caldo, a, cl, p);
    const calore = r.anno.riscaldamento * k + (conAcs ? a.annuo : 0), gasOggi = N.gasDaCalore(calore, eta), gasInt = N.gasDaCalore(P.integrazione, eta), pg = num("prezzo-gas"), pe = num("prezzo-el");
    box.append(h("h3", null, "Pompa di calore al posto della caldaia"), cifre(cifra(fmt(P.scop, 2), "", "SCOP del riscaldamento", `acqua a ${fmt(man)} °C nel freddo di progetto`), cifra(perc(P.copertura), "", "del calore dalla pompa", P.oreIntegrazione ? `integrazione in ${fmt(P.oreIntegrazione)} ore, anche per la ripresa del mattino` : "senza integrazione"),
      cifra(P.bivalenza === null ? "nessuna" : fmt(P.bivalenza, 1), P.bivalenza === null ? "" : "°C", "temperatura di bivalenza", P.bivalenza === null ? "la macchina basta sempre, in media sul giorno" : "sotto serve l'integrazione"), cifra(fmt(P.elettrica), "kWh", "elettricità all'anno", `${fmt(pot, 1)} kW di potenza, ${fmt(P.oreBrina)} ore con rischio di brina`)));
    const riga = (n, g, e) => ({ celle: [n, fmt(g), fmt(e), fmt((g * CO2_GAS + e * CO2_EL) / 1000, 1), ...(pg && pe ? [fmt(g * pg + e * pe)] : [])] });
    sezione(box, "Oggi e con la pompa di calore", [["Impianto"], ["Gas Smc", 1], ["Elettricità kWh", 1], ["CO₂ t", 1], ...(pg && pe ? [["Costo €/anno", 1]] : [])], [riga("Caldaia di oggi", gasOggi, 0), riga("Pompa di calore, integrazione a gas", gasInt, P.elettrica), ...(P.integrazione > 1 ? [riga("Pompa di calore, integrazione elettrica", 0, P.elettrica + P.integrazione)] : [])],
      `${conAcs ? "Con l'acqua calda. " : "Solo riscaldamento. "}CO₂ con i fattori ISPRA del 2024: 2,026 kg/Smc e 192,6 g per kWh consumato.${pg && pe ? "" : " Per i costi scrivi i prezzi delle tue bollette."}`);
    const T = [["Pannelli radianti", 35], ["Ventilconvettori", 45], ["Radiatori", 55], ["Radiatori ad alta temperatura", 65]].map(([n, t]) => ({ n, t, q: N.pompaCalore(caldo, a, cl, { ...p, mandata: t }) }));
    sezione(box, "Quanto conta la temperatura dell'acqua", [["Terminali"], ["Acqua °C", 1], ["SCOP", 1], ["Calore dalla pompa", 1], ["Elettricità kWh", 1]], T.map(({ n, t, q }) => ({ classe: t === man ? "totale" : "", celle: [n, fmt(t), fmt(q.scop, 2), perc(q.copertura), fmt(q.elettrica)] })), "Dopo un cappotto gli stessi radiatori scaldano con acqua meno calda: la pompa rende di più e può essere più piccola.");
    grafico(box, "Calore della pompa e integrazione", { unita: "kWh", serie: [{ nome: "pompa di calore", colore: "var(--serie-1)", valori: P.mensile.calore.map((v, i) => v + P.mensile.acs[i]) }, { nome: "integrazione", colore: "var(--serie-6)", valori: P.mensile.integrazione }] });
    // solare termico: sul tetto migliore, con le sue ombre; sui tetti piani telai a 40° verso sud
    const area = val("st-area", Math.max(2, Math.round(a.annuo / 550))), acc = val("st-accumulo", Math.round(area * 60 / 50) * 50);
    const somma = (v) => v.reduce((s, y) => s + y, 0), cand = x.b.tetti.map((t, i) => ({ t, i, s: somma(x.b.sole[`t${i}`]) })).filter((c) => c.t.area >= area * 0.8), m = cand.sort((u, w) => w.s - u.s)[0];
    let G = null, dove = "";
    if (m) {
      if (m.t.piana) { const oz = scelta(m.t.pezzi, 4).map((q) => [q.centro[0], q.centro[1], q.centro[2] + m.t.dz + 0.5]); dove = `su telai a ${fmt(val("st-inclinazione", 40))}° verso sud, ${m.t.nome}`; G = A.orizzonti(oz, A.ostacoliRelativi(), null).then((o) => N.soleOrario(cl, x.b.lat, x.b.lon, [{ id: "g", inclinazione: val("st-inclinazione", 40), azimut: 180, orizzonti: o }]).g); }
      else { dove = `${m.t.nome}, ${fmt(m.t.inclinazione)}° verso ${NOMI_SETT[SETT[Math.floor(((m.t.orientamento + 22.5) % 360) / 45)]]}`; G = Promise.resolve(x.b.sole[`t${m.i}`]); }
    }
    const posto = h("div"); box.appendChild(posto);
    return Promise.resolve(G).then((g) => {
      posto.append(h("h3", null, "Solare termico per l'acqua calda"));
      if (!g) { posto.appendChild(h("p", "aiuto", `Nessun tetto ha ${fmt(area)} m² liberi: riduci la superficie dei collettori.`)); return; }
      const col = { area, eta0: pct("st-eta0", 75), a1: val("st-a1", 3.8), a2: val("st-a2", 0.015), accumulo: acc }, S = N.solareTermico(g, a, cl, col);
      posto.appendChild(cifre(cifra(perc(S.copertura), "", "dell'acqua calda dal sole", `${kwh(S.utile)} su ${kwh(S.domanda)}`), cifra(fmt(area, 1), "m²", "di collettori", `accumulo ${fmt(acc)} litri; ${dove}`), cifra(fmt(S.resa), "kWh/m²", "resa all'anno", `${fmt(N.gasDaCalore(S.utile, eta))} Smc di gas in meno`)));
      grafico(posto, "Acqua calda: domanda e sole", { unita: "kWh", serie: [{ nome: "domanda", colore: "var(--tenue)", valori: S.mensile.domanda, contorno: true }, { nome: "dal sole", colore: "var(--serie-3)", valori: S.mensile.utile }] });
      sezione(posto, "Quanti collettori", [["m²", 1], ["Accumulo litri", 1], ["Copertura", 1], ["kWh/m² anno", 1]], [0.5, 0.75, 1, 1.5, 2].map((f) => { const y = N.solareTermico(g, a, cl, { ...col, area: area * f, accumulo: acc * f }); return { classe: f === 1 ? "totale" : "", celle: [fmt(area * f, 1), fmt(acc * f), perc(y.copertura), fmt(y.resa)] }; }), "Oltre una certa superficie il sole in più va sprecato d'estate: la resa di ogni metro quadro scende.");
      M.csv = [["mese", "calore_pompa_kWh", "integrazione_kWh", "elettricita_kWh", "acqua_calda_kWh", "solare_kWh"], ...P.mensile.calore.map((v, i) => [i + 1, v + P.mensile.acs[i], P.mensile.integrazione[i], P.mensile.elettrica[i], S.mensile.domanda[i], S.mensile.utile[i]].map((y, j) => (j ? y.toFixed(1).replace(".", ",") : y)))];
    });
  }

  C.registra("impianti", { collega, calcola: calcolaImpianti });
})();
