"use strict";
// Cogenerazione › Spark spread di autoconsumo (30/12/2026): valore di ogni kWh prodotto meno il gas che serve, con il calore recuperato.
// Con i prezzi scritti a mano il conto è per fascia; con i prezzi orari caricati dall'utente è ora per ora. Conti in cog_calcoli.js.
(function () {
  const P = window.EUGENIO_COG_PAGINA, K = window.EUGENIO_COG, CHP = window.EUGENIO_CHP, { CAMPI, fmt, MESI, BREVI } = P, F = ["F1", "F2", "F3"], S = ["var(--serie-1)", "var(--serie-2)", "var(--serie-3)"];
  const pre = (cat, id) => cat.campi.find((c) => c.id === id).predefinito;
  function costi(pag, v) { return { ...pag.norme, PCI: pre(pag.cat, "PCI"), AddizReg: pre(pag.cat, "AddizReg"), IVAgasCHP: pre(pag.cat, "IVAgasCHP"), ...v, IVAdet: CHP.ivaDetraibile(v.TipoSoggetto), PGchp: v.PGcald }; }
  P.crea({
    nome: "cog-spark-spread", titolo: "Spark spread di autoconsumo", file: "spark-spread",
    gruppi: [
      { titolo: "Il cogeneratore", campi: [...CAMPI.macchina, { id: "u", nome: "Calore davvero usato", unita: "%", tipo: "perc", min: 0, max: 1, aiuto: "Quota del calore recuperabile che sostituisce quello delle caldaie." }, CAMPI.caldaie, CAMPI.manutenzione] },
      { titolo: "I prezzi", aiuto: "Senza accise e IVA: le aggiunge il calcolo. Per l'elettricità comprata scrivi tutto ciò che risparmi con un kWh in meno: energia, perdite, dispacciamento, trasporto e oneri.",
        gme: { testo: "Con i prezzi orari il conto si può fare anche ora per ora." },
        campi: [CAMPI.soggetto, ...CAMPI.acquisto, ...CAMPI.gas, { id: "quotaImm", nome: "Quota di elettricità immessa in rete", unita: "%", tipo: "perc", pre: 0, min: 0, max: 1 }, ...CAMPI.immissione, { id: "PrezzoCO2", nome: "Costo della CO₂ sul gas", unita: "€/t", pre: 0, min: 0, max: 500, aiuto: "0 = non c'è. Conta il gas in più rispetto alle caldaie." }, "gme",
          { id: "OraPerOra", nome: "Fai il conto ora per ora con i prezzi che ho caricato", tipo: "casella", pre: "No", aiuto: "Il prezzo comprato diventa quello dell'ora più la quota fissa." },
          { id: "FissaEl", nome: "Quota fissa sul prezzo comprato", unita: "€/MWh", min: 0, max: 500, se: (v) => v.OraPerOra === "Sì", aiuto: "Perdite, dispacciamento, trasporto e oneri: tutto ciò che si aggiunge al prezzo di borsa." }] }],
    serve: (v, pag) => {
      const ore = v.OraPerOra === "Sì", out = P.base(v, ["kWe", "etaE", "etaT", "ManutOverride", ...(ore ? [] : ["Acq1", "Acq2", "Acq3"]), "PGcald"]);
      if (v.u === null) out.push(["quota di calore usato", "u"]); if (ore && !pag.gme.el) out.push(["file dei prezzi orari", "cog-gme-el-esempio"]); if (ore && v.FissaEl === null) out.push(["quota fissa sul prezzo comprato", "FissaEl"]);
      return out;
    },
    calcola: (pag, v) => {
      const c = costi(pag, v), ore = v.OraPerOra === "Sì", { el, gas } = pag.gme, usaGas = gas && v.OriginePrezzoGas === P.DA_FILE, anno = el ? el.anno : new Date().getFullYear() - 1, cal = CHP.calendario(anno), avvisi = [], blocchi = [];
      const Ces = [v.Ces1, v.Ces2, v.Ces3].map((x) => x || 0), medie = el && el.medie, Acq = ore ? [medie.f1, medie.f2, medie.f3].map((x) => ((x || 0) + v.FissaEl) / 1000) : [v.Acq1, v.Acq2, v.Acq3];
      if (v.etaE + v.etaT > 0.95) avvisi.push({ livello: "giallo", titolo: "Rendimenti", testo: "Elettrico più termico supera il 95 %: è possibile solo con la condensazione dei fumi. Controlla che siano sul PCI." });
      if (v.quotaImm > 0 && v.Ces1 === null) avvisi.push({ livello: "giallo", titolo: "Elettricità immessa", testo: "Il prezzo non è compilato: vale 0 €." });
      if (ore && usaGas && gas.anno !== el.anno) avvisi.push({ livello: "giallo", titolo: "Anni diversi", testo: `I prezzi dell'elettricità sono del ${el.anno}, quelli del gas del ${gas.anno}: si abbinano per giorno dell'anno.` });
      const m = K.sparkMesi(c, cal, Array.from({ length: 36 }, (_, i) => Acq[i % 3]), Array.from({ length: 36 }, (_, i) => Ces[i % 3])), o = ore ? K.sparkOre(c, cal, el.serie, usaGas ? gas.serie : null, { quotaFissa: v.FissaEl, CostoVendita: v.CostoVendita || 0, GasSpread: v.GasSpread || 0 }) : null;
      const s = [0, 1, 2].map((j) => K.spark(c, Acq[j], Ces[j])), pe = [0, 1, 2].map((j) => K.pareggi(c, Acq[j], Ces[j])), netto = o ? o.medio : m.medio.netto, conv = o ? o.oreConvenienti : m.oreConvenienti, tot = o ? o.ore : m.ore, sempre = o ? o.sempre : m.sempre, solo = o ? o.soloConvenienti : m.soloConvenienti;
      const pm = K.pareggi(c, m.celle.reduce((a, x) => a + Acq[x.fascia] * x.ore, 0) / m.ore, m.celle.reduce((a, x) => a + Ces[x.fascia] * x.ore, 0) / m.ore);
      const righe = [["Valore del kWh prodotto", "valore"], ["Gas del cogeneratore, con accisa", "gas"], ["Spark spread lordo", "lordo"], ["Gas risparmiato in caldaia", "calore"], ["Manutenzione", "manutenzione"], ...(v.PrezzoCO2 > 0 ? [["Costo della CO₂", "co2"]] : []), ["Spark spread netto", "netto"]].map(([voce, k]) => ({ voce, F1: s[0][k], F2: s[1][k], F3: s[2][k] }));
      blocchi.push({ id: "barre", titolo: "Quanto vale e quanto costa un MWh prodotto", testo: "Conviene dove la prima colonna supera la seconda. Il costo è gas, manutenzione e accise, tolto il gas risparmiato in caldaia.", grafico: { tipo: "barre", etichette: F, unita: "€/MWh", dec: 1, pile: [{ serie: [0] }, { serie: [1] }], serie: [{ nome: "valore", colore: S[0], valori: s.map((x) => x.valore) }, { nome: "costo", colore: S[1], valori: s.map((x) => x.costo) }] } });
      blocchi.push({ id: "voci", titolo: `Conto per fascia (€/MWh${s[0].kEl > 1 ? ", con l'IVA che non si detrae" : ""})`, tabella: { colonne: [["voce", "Voce"], ["F1", "F1", 1], ["F2", "F2", 1], ["F3", "F3", 1]], righe } });
      blocchi.push({ id: "pareggi", titolo: "Quando il margine si azzera", testo: "Ogni riga cambia un solo valore. «Non c'è» vuol dire che quel valore da solo non basta ad azzerare il margine.", tabella: { colonne: [["f", "Fascia"], ["e", "Elettricità comprata (€/kWh)"], ["g", "Gas (€/Sm³)"], ["u", "Calore usato"]], righe: pe.map((x, j) => ({ f: F[j], e: x.elettricita > 0 ? fmt(x.elettricita / 1000, 4) : "non c'è", g: x.gas > 0 ? fmt(x.gas, 3) : "non c'è", u: x.quotaCalore >= 0 && x.quotaCalore <= 1 ? `${fmt(100 * x.quotaCalore)} %` : "non c'è" })) } });
      if (o) {
        blocchi.push({ id: "mesi", titolo: "Spark spread netto medio per mese e fascia", testo: "Media di tutte le ore, comprese quelle in cui non conviene.", scala: { angolo: "Mese", unita: "€/MWh", colonne: F, righe: MESI, dec: 0, valori: MESI.map((_, i) => o.celle.slice(i * 3, i * 3 + 3)) } });
        blocchi.push({ id: "ore", titolo: "Spark spread netto medio per ora del giorno", testo: "Verde: conviene. Rosso: non conviene.", scala: { angolo: "Ora", unita: "€/MWh", colonne: BREVI, righe: Array.from({ length: 24 }, (_, x) => `${x}–${x + 1}`), dec: 0, valori: Array.from({ length: 24 }, (_, x) => o.oraMese.map((r) => r[x])) } });
        const n = o.durata.length, idx = Array.from({ length: 201 }, (_, i) => Math.min(n - 1, Math.round(i / 200 * (n - 1))));
        blocchi.push({ id: "durata", titolo: "Ore dell'anno, dalla più conveniente alla meno", testo: "Dove la curva passa lo zero finiscono le ore convenienti.", grafico: { tipo: "linee", unita: "€/MWh", dec: 0, x: idx, tacche: [0, 2000, 4000, 6000, 8000].filter((x) => x < n).map((x) => [x, `${fmt(x)} h`]), titoloX: (i) => `per ${fmt(idx[i] + 1)} ore almeno`, serie: [{ nome: "spark spread netto", colore: S[0], valori: idx.map((i) => o.durata[i]) }], orizzontali: [{ v: 0, nome: "zero" }] } });
        const mm = MESI.map((mese, i) => { let a = 0, b = 0, q = 0; for (let k = 0; k < 8784; k++) if (cal.valido[k] && cal.mese[k] === i && o.netto[k] !== null) { a++; if (o.netto[k] > 0) { b++; q += o.netto[k]; } } return { mese, ore: a, buone: b, margine: q * v.kWe / 1000 }; });
        blocchi.push({ id: "conv", titolo: "Ore convenienti per mese", tabella: { colonne: [["mese", "Mese"], ["ore", "Ore con il prezzo", 0], ["buone", "Ore convenienti", 0], ["margine", "Margine in quelle ore (€)", 0]], righe: mm, piede: ["anno", fmt(tot), fmt(conv), fmt(solo)] } });
      }
      const g0 = v.PGcald, xs = Array.from({ length: 41 }, (_, i) => g0 * (0.25 + i * 0.05)), med = (gx) => [0, 1, 2].map((j) => K.spark(c, Acq[j], Ces[j], { PGchp: gx, PGcald: gx }).netto), yy = xs.map(med);
      blocchi.push({ id: "gas", titolo: "Che cosa succede se cambia il prezzo del gas", testo: "Il resto rimane come l'hai scritto. La linea verticale è il prezzo di oggi.", grafico: { tipo: "linee", unita: "€/MWh", dec: 1, x: xs, tacche: xs.filter((_, i) => i % 8 === 0).map((x) => [x, fmt(x, 2)]), titoloX: (i) => `gas a ${fmt(xs[i], 3)} €/Sm³`, serie: F.map((f, j) => ({ nome: f, colore: S[j], tratto: ["linea", "tratteggio", "punti"][j], valori: yy.map((y) => y[j]) })), verticali: [{ x: g0, nome: "prezzo scritto" }], orizzontali: [{ v: 0, nome: "zero" }] } });
      const frase = netto > 0 ? `In media ogni MWh prodotto lascia ${fmt(netto, 1)} €. Conviene accendere per ${fmt(conv)} ore su ${fmt(tot)}.` : `In media ogni MWh prodotto costa ${fmt(-netto, 1)} € più di quanto vale. ${conv ? `Conviene accendere solo per ${fmt(conv)} ore su ${fmt(tot)}.` : "Con questi prezzi non conviene mai accendere."}`;
      return { frase, avvisi, blocchi, sintesi: { sparkSpreadNetto: netto, oreConvenienti: conv },
        cifre: [[fmt(netto, 1), "€/MWh", "spark spread netto medio", "tolti gas, manutenzione e accise, con il calore usato"], [fmt(m.medio.lordo, 1), "€/MWh", "spark spread lordo medio", "senza contare il calore e la manutenzione"], [fmt(conv), "ore", "convenienti in un anno", o ? `prezzi orari del ${el.anno}` : "per fasce intere"],
          [fmt(solo), "€", "margine se gira solo nelle ore convenienti", `sempre a piena potenza, ${fmt(v.kWe)} kWe`], [fmt(sempre), "€", "margine se gira sempre"], [pm.rapporto > 0 ? fmt(pm.rapporto, 2) : "–", "", "rapporto di pareggio tra elettricità e gas", "prezzo dell'elettricità diviso per quello del gas, a parità di energia"]] };
    },
    fonti: [P.FONTI.accise, { testo: "Potere calorifico del gas: ISPRA, Rapporto 430/2026 (CC BY 4.0)", url: P.FONTI.ispra.url }],
  });
})();
