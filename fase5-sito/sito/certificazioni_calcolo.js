"use strict";
// Scheda «Dati per le certificazioni ambientali» (26/12/2026): rapporti e somme di aree, niente altro. Nessuna soglia, nessun punteggio,
// nessuna formula presa da un protocollo: il confronto è solo con il valore che scrive l'utente. Funzione pura (prove con Node).
//   EUGENIO_CERTIFICAZIONI.calcola(d) → { rinnovabile, emissioni, luce, superfici, clima }; null dove manca un dato
//   d = { produzione, autoconsumo, elettricita, gas (Smc), altro (kWh), obiettivo_rinnovabile, rapporto_rinnovabile,
//         fattore, fattore2 (g CO₂/kWh), orientamenti: [{ nome, cielo, ore, finestre }], pavimento, obiettivo_luce,
//         tetti, moduli (m²), materiali: [{ nome, m2, riflettanza }], riflettanza_minima, gg_oggi, gg_futuri, t_oggi, t_futura }
(function (radice) {
  const KWH_SMC = (8190 * 4.1868) / 3600;               // pci del gas usato da ISPRA: 8.190 kcal/Sm³ ≈ 9,525 kWh/Sm³
  const RAPPORTI = { prodotta_elettrico: "energia prodotta / consumo elettrico", prodotta_totale: "energia prodotta / consumo di tutti i vettori",
    autoconsumata_elettrico: "energia autoconsumata / consumo elettrico", autoconsumata_totale: "energia autoconsumata / consumo di tutti i vettori" };
  const num = (v) => (v === null || v === undefined || v === "" || !Number.isFinite(+v) ? null : +v);
  const pct = (a, b) => (num(a) === null || !(num(b) > 0) ? null : 100 * a / b);
  const confronto = (v, obiettivo) => (v === null || num(obiettivo) === null ? null : v + 1e-9 >= +obiettivo ? "sopra" : "sotto");
  const somma = (v) => v.reduce((a, b) => a + b, 0);
  function calcola(d) {
    const errori = [], ele = num(d.elettricita), gas = num(d.gas), altro = num(d.altro), prod = num(d.produzione), auto = num(d.autoconsumo);
    if (prod !== null && auto !== null && auto > prod * (1 + 1e-9)) errori.push("l'energia autoconsumata supera quella prodotta");
    if (auto !== null && ele !== null && auto > ele * (1 + 1e-9)) errori.push("l'energia autoconsumata supera il consumo elettrico");
    const totale = [ele, gas, altro].every((x) => x === null) ? null : (ele || 0) + (gas || 0) * KWH_SMC + (altro || 0);
    const r = { prodotta_elettrico: pct(prod, ele), prodotta_totale: pct(prod, totale), autoconsumata_elettrico: pct(auto, ele), autoconsumata_totale: pct(auto, totale) };
    const scelto = RAPPORTI[d.rapporto_rinnovabile] ? d.rapporto_rinnovabile : "prodotta_elettrico";
    const co2 = (f) => (prod === null || num(f) === null ? null : prod * f / 1e6);                 // kWh × g/kWh → t
    const o = (d.orientamenti || []).map((x) => ({ nome: x.nome, cielo: num(x.cielo), ore: num(x.ore), finestre: num(x.finestre) }));
    const conFinestre = o.filter((x) => x.finestre > 0), vetri = conFinestre.length ? somma(conFinestre.map((x) => x.finestre)) : null;
    const conCielo = conFinestre.filter((x) => x.cielo !== null), rapporto = pct(vetri, d.pavimento);
    const m = (d.materiali || []).map((x) => ({ nome: x.nome || "", m2: num(x.m2), riflettanza: num(x.riflettanza) })).filter((x) => x.m2 > 0);
    const area = m.length ? somma(m.map((x) => x.m2)) : null, minima = num(d.riflettanza_minima), note = m.filter((x) => x.riflettanza !== null);
    if (num(d.moduli) !== null && num(d.tetti) > 0 && d.moduli > d.tetti) errori.push("i moduli superano la superficie dei tetti");
    const diff = (a, b) => (num(a) > 0 && num(b) !== null ? 100 * (b - a) / a : null);
    return { errori,
      rinnovabile: { ...r, autoconsumo: pct(auto, prod), consumo_totale: totale, scelto, valore: r[scelto], obiettivo: num(d.obiettivo_rinnovabile), confronto: confronto(r[scelto], d.obiettivo_rinnovabile) },
      emissioni: { evitata: co2(d.fattore), evitata2: co2(d.fattore2) },
      luce: { finestre: vetri, rapporto, obiettivo: num(d.obiettivo_luce), confronto: confronto(rapporto, d.obiettivo_luce),
        cielo: conCielo.length ? somma(conCielo.map((x) => x.cielo * x.finestre)) / somma(conCielo.map((x) => x.finestre)) : null },
      superfici: { coperta: pct(d.moduli, d.tetti), area, senza_valore: area === null ? null : area - somma(note.map((x) => x.m2)),
        sopra: minima === null || !note.length ? null : pct(somma(note.filter((x) => x.riflettanza + 1e-9 >= minima).map((x) => x.m2)), area), minima },
      clima: { gg: diff(d.gg_oggi, d.gg_futuri), t: num(d.t_oggi) === null || num(d.t_futura) === null ? null : d.t_futura - d.t_oggi } };
  }
  const API = { calcola, RAPPORTI, KWH_SMC };
  radice.EUGENIO_CERTIFICAZIONI = API;
  if (typeof module !== "undefined" && module.exports) module.exports = API;
})(typeof self !== "undefined" ? self : globalThis);
