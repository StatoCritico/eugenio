"use strict";
// Edifici › Facciate e tetti. Calcolo e uscite della pagina; dati dell'edificio, sole e tabelle vengono da edificio_pagine.js
// (window.EUGENIO_EDIFICI_COMUNE), da caricare prima. Formule in fase5-sito/FORMULE_EDIFICI.md.
(function () {
  const C = window.EUGENIO_EDIFICI_COMUNE;
  if (!C) return;
  const { N, M, SETT, NOMI_SETT, uso, cifra, cifre, sezione, grafico } = C;
  let $, fmt;                            // api di edificio3d.js e di sole_grafici.js, pronte in collega()
  const collega = (x) => { ({ $, fmt } = x); };

  // ================================================================== Facciate e tetti
  function calcolaInvolucro(x, box) {
    const senza = { ...x.us, raffresca: false }, r = x.r, f = N.bilancio(x.ed, x.inv, senza, x.b.clima, x.b.sole);
    const est = SETT.reduce((s, k) => s + r.soleSettori[k].estate, 0), inv = SETT.reduce((s, k) => s + r.soleSettori[k].inverno, 0);
    box.appendChild(cifre(cifra(fmt(inv), "kWh", "sole utile dalle finestre d'inverno", "da novembre a marzo"), cifra(fmt(est), "kWh", "sole dalle finestre d'estate", "da giugno a settembre, con le schermature di oggi"),
      cifra(fmt(f.oltre), "ore", `oltre ${fmt(x.us.estate)} °C dentro, senza condizionatore`, "nelle ore d'uso, fuori dalla stagione di riscaldamento")));
    sezione(box, "Sole che entra dalle finestre", [["Facciate a"], ["Vetrata m²", 1], ["Estate kWh", 1], ["Inverno kWh", 1], ["Sole sulla facciata kWh/m²", 1]], SETT.filter((s) => x.ed.superfici[s].lorda > 0.5).map((s) => ({ celle: [NOMI_SETT[s], fmt(x.ed.superfici[s].vetrata), fmt(r.soleSettori[s].estate), fmt(r.soleSettori[s].inverno), fmt((x.b.sole[s] || []).reduce((a, b) => a + b, 0) / 1000)] })),
      "Con le ombre dell'edificio, dei vicini e del terreno. Di solito il sud dà più sole d'inverno, est e ovest più caldo d'estate: qui decidono le ombre vere.");
    const prova = (nome, i) => { const y = N.applica(x.inv, x.us, i, x.ed), a = N.bilancio(x.ed, y.inv, y.uso, x.b.clima, x.b.sole), b = N.bilancio(x.ed, y.inv, { ...y.uso, raffresca: false }, x.b.clima, x.b.sole); return { nome, a, b }; };
    const riga = ({ nome, a, b }, extra = []) => ({ celle: [nome, fmt(a.anno.riscaldamento), fmt(a.anno.raffrescamento), fmt(b.oltre), ...extra] });
    sezione(box, "Finestre: schermare o cambiare i vetri", [["Soluzione"], ["Caldo kWh", 1], ["Freddo kWh", 1], ["Ore troppo calde", 1]], [riga({ nome: "Com'è oggi", a: r, b: f }), riga(prova("Schermature esterne (passa il 20 % del sole)", { schermo: 0.2 })), riga(prova("Vetri selettivi (g 0,35, U 1,3)", { finestre: { U: 1.3, g: 0.35 } })), riga(prova("Vetri selettivi e schermature esterne", { finestre: { U: 1.3, g: 0.35 }, schermo: 0.2 }))],
      "Le schermature si chiudono solo quando il sole è forte e il calore non serve; i vetri selettivi riducono il sole tutto l'anno, anche d'inverno.");
    const T = Object.entries(N.COPERTURE).map(([k, c]) => ({ k, c, ...prova(c.nome, { copertura: k }) }));
    sezione(box, "Tetto: scuro, freddo o verde", [["Copertura"], ["Caldo kWh", 1], ["Freddo kWh", 1], ["Ore troppo calde", 1], ["Superficie, massima °C", 1]], T.map((t) => ({ classe: t.k === x.inv.copertura ? "totale" : "", celle: [t.c.nome + (t.k === x.inv.copertura ? " – oggi" : ""), fmt(t.a.anno.riscaldamento), fmt(t.a.anno.raffrescamento), fmt(t.b.oltre), fmt(t.a.tettoMax)] })),
      `Su ${fmt(x.b.areaT)} m² di tetto. Il tetto freddo toglie calore d'estate ma anche un po' di sole utile d'inverno: più il tetto è isolato, meno conta. Assorbimento del sole di partenza: scura 85 %, media 65 %, fredda 25 %; tetto verde 75 % con quasi metà del calore tolto dall'evaporazione e 0,35 m²K/W in più. Gli edifici con più piani ne risentono meno.`);
    grafico(box, "Sole dalle finestre e freddo da produrre", { unita: "kWh", serie: [{ nome: "sole dalle finestre", colore: "var(--serie-3)", valori: r.mensile.sole }, { nome: "raffrescamento", colore: "var(--serie-2)", valori: r.mensile.raffrescamento }] });
    M.csv = [["orientamento", "lorda_m2", "vetrata_m2", "opaca_m2", "sole_estate_kWh", "sole_inverno_kWh"], ...SETT.map((s) => [NOMI_SETT[s], ...["lorda", "vetrata", "opaca"].map((k) => x.ed.superfici[s][k].toFixed(1).replace(".", ",")), ...["estate", "inverno"].map((k) => r.soleSettori[s][k].toFixed(0))])];
  }

  C.registra("involucro", { collega, calcola: calcolaInvolucro });
})();
