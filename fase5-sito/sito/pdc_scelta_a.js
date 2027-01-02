"use strict";
// Pompe di calore › Scelta e taglia, calcoli 1–6 (regole in formule_pdc/CONTRATTO.md; formule in formule_pdc/scelta_a.md).
(function (radice) {
  const nodo = typeof require === "function" && typeof document === "undefined";
  const B = nodo ? require("./pdc_base.js") : radice.EUGENIO_PDC_BASE, { N, S, C, T, R, F, fmt } = nodo ? require("./pdc_pagina.js") : radice.EUGENIO_PDC_PAGINA;
  const MESI = ["gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"];

  // ------------------------------------------------------------------ 1. brina
  const brina = {
    n: 1, id: "brina", titolo: "Brina sulla batteria", clima: true,
    domanda: "Quante ore l'anno la batteria esterna si copre di ghiaccio nel tuo comune, e quanto calore costa scioglierlo.",
    gruppi: [
      { titolo: "Calore da dare", campi: [N("picco", "Potenza con il freddo di progetto [kW]", 10, 0.5, 5000, 1), N("t_progetto", "T esterna di progetto [°C]", -5, -30, 10, 1), N("t_zero", "Sopra questa T non serve calore [°C]", 16, 5, 25, 1)] },
      { titolo: "Macchina", campi: [N("kw", "Potenza di targa a 7/35 [kW]", 12, 0.5, 5000, 1), N("cop", "COP di targa a 7/35", 4.3, 1.5, 8, 2), N("mandata", "Acqua con il freddo di progetto [°C]", 45, 25, 75, 0)] },
      { titolo: "Batteria esterna", nota: "La superficie della batteria è più fredda dell'aria. Con 8 °C di differenza c'è brina quando fuori ci sono meno di 8 °C e l'aria è abbastanza umida. Il rendimento dello sbrinamento dice quanta parte del calore speso scioglie davvero il ghiaccio: è un'ipotesi da tarare.",
        campi: [N("salto", "Aria − superficie [°C]", 8, 2, 15, 1), N("resa_sbr", "Rendimento dello sbrinamento [%]", 50, 10, 100, 0)] },
    ],
    calcola(v, x) {
      const { t, ur, p } = x.serie, q = B.carico(t, x.ore, { picco: v.picco, tProgetto: v.t_progetto, tZero: v.t_zero }), m = B.pompa({ cop: v.cop, ts: 7, tw: 35 });
      if (v.t_zero <= v.t_progetto + 2) return { errore: "La temperatura senza riscaldamento deve superare di almeno 2 °C quella di progetto." };
      const ore = new Array(12).fill(0), kwh = new Array(12).fill(0), cl = [-10, -7, -4, -2, 0, 2, 4, 6, 8, 10], perT = cl.map(() => ({ ore: 0, brina: 0, kg: 0 })); let tot = 0, calore = 0, ghiaccio = 0, el = 0;
      for (let i = 0; i < t.length; i++) {
        if (!(q[i] > 0) || !(ur[i] >= 0)) continue;
        const tw = B.curvaAcqua(t[i], { mandata: v.mandata, tProgetto: v.t_progetto }), d = Math.min(q[i], v.kw * B.potenzaRel(t[i], tw)), cop = m.cop(t[i], tw), b = B.brina(t[i], ur[i], { dT: v.salto, rendimento: v.resa_sbr / 100, p });
        const preso = d * (1 - 1 / cop), perso = preso * b.perdita, k = x.ore.mese[i] - 1, c = cl.findIndex((a, j) => t[i] < a && (j === 0 || t[i] >= cl[j - 1]));
        calore += d; el += d / cop; if (c >= 0) perT[c].ore++;
        if (b.perdita > 0) { ore[k]++; kwh[k] += perso; tot += perso; ghiaccio += preso * b.kgPerKwh; if (c >= 0) { perT[c].brina++; perT[c].kg += b.kgPerKwh; } }
      }
      if (!(calore > 0)) return { errore: "In questo comune, con questi dati, non serve mai riscaldamento." };
      const a = x.anni, O = ore.reduce((s, y) => s + y, 0) / a, quota = 100 * tot / calore, ordine = [8, 9, 10, 11, 0, 1, 2, 3, 4];
      return {
        frase: `A ${x.comune} la batteria prende brina per circa ${fmt(O)} ore l'anno e lo sbrinamento costa il ${fmt(quota, 1)} % del calore prodotto.`,
        cifre: [{ v: O, u: "ore/anno", et: "con brina sulla batteria" }, { v: tot / a, u: "kWh/anno", et: "di calore speso per sbrinare" }, { v: quota, dec: 1, u: "%", et: "del calore prodotto" }, { v: ghiaccio / a, u: "kg/anno", et: "di ghiaccio da sciogliere e scaricare" }, { v: calore / el, dec: 2, et: "COP stagionale senza brina", nota: `con la brina circa ${fmt(calore / el * (1 - tot / calore), 2)}` }],
        avvisi: [...(quota > 8 ? [{ testo: "Lo sbrinamento pesa molto: chiedi al costruttore la resa a 2 °C con gli sbrinamenti compresi e prevedi lo scarico dell'acqua.", grave: true }] : []), { testo: "Se la scheda tecnica dà già COP e potenza a 2 °C con gli sbrinamenti compresi, non togliere la brina una seconda volta." }],
        grafici: [{ titolo: "Calore speso per sbrinare, mese per mese", tipo: "barre", x: ordine.map((k) => MESI[k]), serie: [{ nome: "sbrinamento", y: ordine.map((k) => kwh[k] / a) }], assey: "kWh/mese" },
          { titolo: "Quando si forma la brina", tipo: "barre", x: cl.map((c, j) => (j ? `${cl[j - 1]}/${c}` : `<${c}`)), serie: [{ nome: "ore di riscaldamento", y: perT.map((y) => y.ore / a), colore: 2 }, { nome: "ore con brina", y: perT.map((y) => y.brina / a), colore: 1 }], assex: "temperatura esterna [°C]", assey: "ore/anno" }],
        tabelle: [{ titolo: "Brina per temperatura esterna", testa: ["T esterna [°C]", "Ore di riscaldamento all'anno", "Ore con brina all'anno", "Ghiaccio per kWh preso dall'aria [kg]"], dec: [null, 0, 0, 2], righe: cl.map((c, j) => [j ? `da ${cl[j - 1]} a ${c}` : `sotto ${c}`, perT[j].ore / a, perT[j].brina / a, perT[j].brina ? perT[j].kg / perT[j].brina : 0]) }],
      };
    },
    metodo: ["Per ogni ora: la superficie della batteria sta sotto l'aria dei gradi indicati. Se è sotto zero e l'aria contiene più acqua di quanta ne regge sul ghiaccio a quella temperatura, la differenza si deposita come brina.",
      "Ghiaccio per ogni kWh preso dall'aria = 3.600 · Δx / (1,006 · ΔT + 2.834 · Δx), con Δx in kg di acqua per kg d'aria. Per scioglierlo servono 0,093 kWh per kg, divisi per il rendimento dello sbrinamento.",
      "Il carico cresce in linea retta con il freddo; la resa della macchina segue il ciclo di Carnot tarato sul dato di targa."],
    limiti: ["Conta l'umidità dell'aria, non una fascia fissa di temperatura: a 5 °C con nebbia c'è più brina che a −8 °C con aria secca.", "Il deposito vero dipende dalla batteria, dal ventilatore e da quando la macchina decide di sbrinare: il risultato è un ordine di grandezza."],
    fonti: [["Equazioni dell'aria umida: ASHRAE Handbook Fundamentals 2017, cap. 1", null]],
  };

  const API = { strumenti: [brina] };
  (radice.EUGENIO_PDC_STRUMENTI = radice.EUGENIO_PDC_STRUMENTI || []).push(...API.strumenti);
  if (typeof module !== "undefined" && module.exports) module.exports = API;
})(typeof self !== "undefined" ? self : globalThis);
