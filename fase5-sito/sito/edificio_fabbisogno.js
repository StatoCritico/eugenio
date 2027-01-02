"use strict";
// Edifici › Fabbisogno. Calcolo e uscite della pagina; dati dell'edificio, sole e tabelle vengono da edificio_pagine.js
// (window.EUGENIO_EDIFICI_COMUNE), da caricare prima. Formule in fase5-sito/FORMULE_EDIFICI.md.
(function () {
  const C = window.EUGENIO_EDIFICI_COMUNE;
  if (!C) return;
  const { N, M, num, val, pct, perc, kwh, uso, reale, testoReale, cifra, cifre, sezione, grafico } = C;
  let $, fmt;                            // api di edificio3d.js e di sole_grafici.js, pronte in collega()
  const collega = (x) => { ({ $, fmt } = x); };

  // ================================================================== Fabbisogno
  function scenari(x) {
    const l = val("iso-lambda", 0.035), cm = (id, b) => val(id, b), V = { U: val("sc-u-finestre", 1.3), g: val("sc-g-finestre", 0.5) };
    const s = [["Cappotto alle pareti", { parete: { cm: cm("sc-cappotto", 12), lambda: l } }, `${fmt(cm("sc-cappotto", 12))} cm`], ["Isolamento del tetto", { tetto: { cm: cm("sc-tetto", 16), lambda: l } }, `${fmt(cm("sc-tetto", 16))} cm`],
      ["Isolamento del pavimento", { pavimento: { cm: cm("sc-pavimento", 8), lambda: l } }, `${fmt(cm("sc-pavimento", 8))} cm`], ["Finestre nuove", { finestre: V }, `U ${fmt(V.U, 1)}`], ["Ventilazione con recupero", { recupero: 0.75 }, "75 %"]];
    s.push(["Tutto insieme", Object.assign({}, ...s.map((y) => y[1])), ""]);
    return s.map(([nome, i, nota]) => { const y = N.applica(x.inv, x.us, i, x.ed); return { nome, nota, r: N.bilancio(x.ed, y.inv, y.uso, x.b.clima, x.b.sole) }; });
  }
  function calcolaFabbisogno(x, box) {
    const r = x.r, eta = pct("rendimento", 75), gas = N.gasDaCalore(r.anno.riscaldamento, eta), R = reale(r, x.b.clima);
    box.appendChild(cifre(cifra(fmt(r.perM2.riscaldamento), "kWh/m²", "calore per il riscaldamento, all'anno", `${kwh(r.anno.riscaldamento)} in tutto`), cifra(fmt(r.perM2.raffrescamento), "kWh/m²", "freddo per l'estate, all'anno", kwh(r.anno.raffrescamento)),
      cifra(fmt(r.regime, r.regime < 20 ? 1 : 0), "kW", "potenza a regime nel freddo di progetto", `fuori ${fmt(r.tProgetto, 1)} °C, senza ripresa del mattino`), cifra(fmt(gas), "Smc", "gas equivalente all'anno", `rendimento dell'impianto ${perc(eta)}`)));
    grafico(box, "Calore e freddo, mese per mese", { unita: "kWh", serie: [{ nome: "riscaldamento", colore: "var(--serie-1)", valori: r.mensile.riscaldamento }, { nome: "raffrescamento", colore: "var(--serie-2)", valori: r.mensile.raffrescamento }] });
    const H = r.H, tot = Object.values(H).reduce((a, b) => a + b, 0), nomi = { pareti: "Pareti", tetto: "Tetto", pavimento: "Pavimento", finestre: "Finestre", infiltrazione: "Spifferi", rinnovo: "Aria di rinnovo (nelle ore d'uso)" };
    sezione(box, "Da dove esce il calore", [["Parte"], ["Dispersione W/K", 1], ["Quota", 1]], Object.entries(H).sort((a, b) => b[1] - a[1]).map(([k, v]) => ({ celle: [nomi[k], fmt(v), perc(v / tot)] })));
    if (R) sezione(box, "Confronto con il consumo vero", [["Voce"], ["kWh all'anno", 1]], [{ celle: ["Calore utile dal consumo scritto", fmt(R.calore)] }, ...(R.acs ? [{ celle: ["di cui acqua calda (stima)", fmt(R.acs)] }] : []), { celle: ["Riscaldamento vero", fmt(R.riscaldamento)] }, { celle: ["Riscaldamento stimato", fmt(r.anno.riscaldamento)] }], testoReale(R));
    const k = R && R.rapporto ? R.rapporto : 1, S = scenari(x), prezzo = num("prezzo-gas");
    sezione(box, "Che cosa cambia con gli interventi", [["Intervento"], ["kWh/m² anno", 1], ["Risparmio", 1], ["Gas Smc/anno", 1], ...(prezzo ? [["€/anno", 1]] : []), ["Freddo kWh/m²", 1, 1]],
      S.map((s) => { const d = (r.anno.riscaldamento - s.r.anno.riscaldamento) * k; return { classe: s.nome === "Tutto insieme" ? "totale" : "", celle: [s.nota ? `${s.nome} (${s.nota})` : s.nome, fmt(s.r.perM2.riscaldamento), perc(r.anno.riscaldamento ? 1 - s.r.anno.riscaldamento / r.anno.riscaldamento : 0), fmt(N.gasDaCalore(d, eta)), ...(prezzo ? [fmt(N.gasDaCalore(d, eta) * prezzo)] : []), fmt(s.r.perM2.raffrescamento)] }; }),
      (k !== 1 ? `Risparmi in gas ridotti in proporzione al consumo vero (${perc(k)} della stima). ` : "") + "Ogni riga è l'intervento da solo; insieme il risparmio non è la somma. Isolare può far salire un po' il freddo estivo.");
    M.csv = [["mese", "riscaldamento_kWh", "raffrescamento_kWh", "sole_finestre_kWh", "apporti_interni_kWh", "trasmissione_kWh", "ventilazione_kWh"], ...r.mensile.riscaldamento.map((_, m) => [m + 1, ...["riscaldamento", "raffrescamento", "sole", "interni", "trasmissione", "ventilazione"].map((q) => r.mensile[q][m].toFixed(1).replace(".", ","))])];
  }

  C.registra("fabbisogno", { collega, calcola: calcolaFabbisogno });
})();
