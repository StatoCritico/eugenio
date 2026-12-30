"use strict";
// Cogenerazione › calcoli di norma (25/12/2026): rendimenti di riferimento, PES, quota CHP, soglie CAR, risparmio e
// certificati bianchi, accise sul gas e sull'elettricità, budget di dissipazione. Modulo senza DOM, usato da
// chp_calcolo.js, dalle pagine del gruppo Cogenerazione e dalle prove con Node.
//
// I valori di norma non stanno nel codice: arrivano da fase13-cogenerazione/parametri_chp.json (atto, articolo, URL e
// stato di ciascuno). **Nessun prezzo**: il valore dei certificati lo scrive l'utente.
//
//  tabelle(json)          → { RefEl, RefTh, CorrClima, PerdUE, MappaDM, PerdDM, K, Dom, SogliaPES…, SC, AccGasEl… }
//                           con i nomi degli ingressi del foglio v5
//  refE(p, quotaImmessa)  → { base, clima, perdite, valore, annoRif }      refH(p) → frazione
//  carPes(p, mac, E, H, F, Imm)  energie in MWh → EtaGlob, E_CHP, F_CHP, PES, CAR, RISP, Kcoef, CB…
//  accisaGas(p, kWh, Sm3) · accisaGasDomestica(scaglioni, Sm3) · accisaElettricaMese(p, kWh)
//  budget({ E, H, F, etaE, etaT, … })  quanto calore si può ancora dissipare (formula chiusa, B_car_pes § 2.2)
//  budgetBisezione(…)     come budget, con RefE che cambia con la quota immessa
(function (radice) {
  const TIPI_RECUPERO = ["Acqua calda", "Vapore", "Uso diretto gas di scarico"];
  const FUMI = TIPI_RECUPERO[2];
  const valido = (x) => typeof x === "number" && Number.isFinite(x);

  // ------------------------------------------------------------------ parametri di norma
  function tabelle(json) {
    const v = {};
    for (const x of json.parametri) v[x.chiave] = x.valore;
    const th = ["prima_2016", "2016_2023", "dal_2024"].map((k) =>
      [v.ref_eta_th_gn_acqua_calda[k], v.ref_eta_th_gn_vapore[k], v.ref_eta_th_gn_gas_scarico[k]]);
    const zone = v.correzione_climatica_zone_italia, el = v.accisa_energia_elettrica_non_abitazioni;
    const grande = (x) => (x === null || x === undefined ? 1e12 : x);
    let da = 0;
    const domestico = (campo) => { da = 0; return v.accisa_gas_usi_domestici.map((s) => { const r = [da, grande(s.fino_mc), s[campo]]; da = s.fino_mc; return r; }); };
    return {
      RefEl: [[1900, v.ref_eta_el_gn_prima_2016], [2016, v.ref_eta_el_gn_2016_2023], [2024, v.ref_eta_el_gn_dal_2024]],
      RefTh: [[1900, 2016, 2024], th],
      CorrClima: { "Zona A": zone.zona_A.correzione_punti_pct, "Zona B": zone.zona_B.correzione_punti_pct },
      RegioniClima: { "Zona A": zone.zona_A.regioni, "Zona B": zone.zona_B.regioni },
      PerdUE: Object.fromEntries(v.fattori_perdite_rete_ue.map((r) => [r.tensione, [r.immessa, r.autoconsumata]])),
      MappaDM: { ...json.meta.mappa_tensioni_dm },
      PerdDM: v.fattori_perdite_rete_dm2011.map((r) => [r.immessa, r.autoconsumata]),
      K: v.k_armonizzazione_scaglioni.map((r) => [r.da_mwe, grande(r.a_mwe), r.k]),
      SogliaPESgrande: v.pes_soglia_grande, SogliaPESpiccola: v.pes_soglia_piccola_micro,
      SogliaPiccolaKW: v.soglia_piccola_cogenerazione_kwe, SogliaMicroKW: v.soglia_micro_cogenerazione_kwe,
      SogliaRendGlob: v.soglia_rendimento_globale_75, Cdefault: v.c_default_motore_ci, LimiteCO2CAR: v.co2_limite_car_nuove_unita,
      EtaERif: v.eta_e_rif_cb, EtaTRifAcqua: v.eta_t_rif_acqua_vapore, EtaTRifFumi: v.eta_t_rif_gas_scarico, TepCB: v.tep_per_mwh_termico,
      SC: v.consumo_specifico_gas_cogenerazione, AccGasEl: v.accisa_gas_produzione_elettrica, QuotaAutoprod: v.accisa_autoproduzione_quota,
      AccGasTh: v.accisa_gas_usi_non_domestici, AccEl1: el[0].eur_kwh, AccEl2: el[1].eur_kwh, AccElFisso: el[2].eur_fissi_mese,
      Dom: domestico("eur_mc"), DomMezzogiorno: domestico("eur_mc_mezzogiorno"),
      IVAord: v.iva_aliquota_ordinaria, IVArid: v.iva_gas_produzione_elettrica,
    };
  }

  // ------------------------------------------------------------------ rendimenti di riferimento
  // l'anno di costruzione vale 10 anni; dall'11° si usa quello delle unità di 10 anni (Reg. 2015/2402, art. 3)
  const annoRif = (p) => Math.max(p.AnnoCostruzione, p.AnnoEsercizio - 10);
  function rigaAnno(anni, anno) {
    let r = -1;
    for (let i = 0; i < anni.length; i++) if (anni[i] <= anno) r = i;
    if (r < 0) throw new Error(`nessun rendimento di riferimento per l'anno ${anno}`);
    return r;
  }
  function perditeUE(p, qi) {
    const f = p.PerdUE[p.Tensione];
    if (!f) throw new Error(`tensione non riconosciuta: «${p.Tensione}»`);
    return f[0] * qi + f[1] * (1 - qi);
  }
  function refE(p, qi) {
    const a = annoRif(p), base = p.RefEl[rigaAnno(p.RefEl.map((r) => r[0]), a)][1];
    if (!valido(p.CorrClima[p.ZonaClima])) throw new Error(`zona climatica non riconosciuta: «${p.ZonaClima}»`);
    const clima = base + p.CorrClima[p.ZonaClima] / 100, perdite = perditeUE(p, qi);
    return { annoRif: a, base, clima, perdite, valore: clima * perdite };
  }
  function refH(p) {
    const c = TIPI_RECUPERO.indexOf(p.TipoRecupero);
    if (c < 0) throw new Error(`tipo di recupero non riconosciuto: «${p.TipoRecupero}»`);
    return p.RefTh[1][rigaAnno(p.RefTh[0], annoRif(p))][c];
  }

  // ------------------------------------------------------------------ quota CHP, PES, certificati
  // sotto la soglia di rendimento globale: E_CHP = min(H·C; E); combustibile non CHP = elettricità non CHP / ηel medio
  function quotaChp(E, H, F, C, soglia) {
    const etaGlob = F > 0 ? (E + H) / F : 0;
    const eChp = etaGlob >= soglia ? E : Math.min(H * C, E);
    const fNon = E > 0 ? (E - eChp) / (E / F) : 0;
    return { EtaGlob: etaGlob, E_CHP: eChp, F_CHP: F - fNon, F_nonCHP: fNon };
  }
  const pes = (E, H, F, rE, rH) => (F > 0 ? 1 - 1 / ((H / F) / rH + (E / F) / rE) : 0);
  // K «per quote di potenza» (media pesata) oppure unico sull'intera potenza; P in MWe
  function kMedio(scaglioni, P, metodo = "per quote") {
    if (!(P > 0)) return 0;
    if (metodo === "unico") return scaglioni.filter((s) => s[0] <= P).pop()[2];
    let s = 0;
    for (const [a, b, k] of scaglioni) if (P > a) s += (Math.min(P, b) - a) * k;
    return s / P;
  }
  function carPes(p, mac, E, H, F, Imm) {
    const C = p.MetodoC === "di base" ? p.Cdefault : mac.Pn / mac.Pth;
    const q = quotaChp(E, H, F, C, p.SogliaRendGlob);
    const qi = E > 0 ? Imm / E : 0;
    const re = refE(p, qi), rh = refH(p);
    const PES = pes(q.E_CHP, H, q.F_CHP, re.valore, rh);
    const piccola = mac.Pn < p.SogliaPiccolaKW;
    const car = piccola ? PES > p.SogliaPESpiccola : PES >= p.SogliaPESgrande;
    let fcb = re.perdite;
    if (p.TabPerditeCB === "DM 4/8/2011 all. VII") { const d = p.PerdDM[p.MappaDM[p.Tensione] - 1]; fcb = d[0] * qi + d[1] * (1 - qi); }
    const etaE = p.EtaERif * fcb, etaT = p.TipoRecupero === FUMI ? p.EtaTRifFumi : p.EtaTRifAcqua;
    const RISP = q.E_CHP / etaE + H / etaT - q.F_CHP;
    const K = kMedio(p.K, mac.Pn / 1000, p.MetodoK);
    const CB = car && RISP > 0 ? Math.floor(RISP * p.TepCB * K + 0.5) : 0;
    return { ...q, C, RefE: re.valore, RefE1: re.clima, FPerdUE: re.perdite, RefH: rh, QuotaImm: qi, PES, CAR: car ? "Sì" : "No",
      SogliaPES: piccola ? p.SogliaPESpiccola : p.SogliaPESgrande, EtaERifC: etaE, EtaTRif: etaT, RISP, Kcoef: K, CB };
  }
  // g CO₂ per kWh utile (elettricità + calore) della parte cogenerativa, da confrontare con i 270 g della direttiva
  // 2023/1791 (criterio informativo: applicazione in Italia da verificare). fattoreGas in g/kWh di gas (PCI)
  const co2Specifica = (E, H, F, fattoreGas) => (E + H > 0 ? F * fattoreGas / (E + H) : null);

  // ------------------------------------------------------------------ accise
  // gas del cogeneratore: 0,220 Sm³ per kWh con l'aliquota per produrre elettricità, il resto come uso termico
  function accisaGas(p, kWh, Sm3) {
    const el = Math.min(Sm3, p.SC * kWh), th = Sm3 - el;
    const aEl = p.AccGasEl * p.QuotaAutoprod, aTh = p.AccGasTh + (p.AddizReg || 0);
    return { Sm3el: el, Sm3th: th, euro: el * aEl + th * aTh, vantaggioPerKWh: kWh > 0 ? el * (aTh - aEl) / kWh : 0 };
  }
  function accisaGasDomestica(scaglioni, Sm3) {
    let s = 0;
    for (const [a, b, k] of scaglioni) if (Sm3 > a) s += Math.max(0, Math.min(Sm3, b) - a) * k;
    return s;
  }
  // usi diversi dalle abitazioni, sul consumo del mese (prelevato e autoprodotto), senza IVA
  function accisaElettricaMese(p, kWh) {
    return kWh <= 1200000 ? p.AccEl1 * Math.min(kWh, 200000) + p.AccEl2 * Math.max(0, kWh - 200000) : p.AccEl1 * 200000 + p.AccElFisso;
  }

  // ------------------------------------------------------------------ budget di dissipazione
  // E, H, F in MWh a fine anno (consuntivo + previsione) senza dissipazione aggiuntiva; RefE già corretto.
  // «ore in più»: il cogeneratore produce x MWh elettrici in più e recupera solo la frazione r del loro calore.
  // «calore sostituito»: stesse E e F, calore utile che va al dissipatore (caso limite, solo confronto).
  // Infinity = quel limite non si raggiunge mai. Negativo → budget 0 e «superatoDi».
  function limitiOreInPiu({ E, H, F, etaE, etaT, r, RefE, RefH, sogliaGlob, sogliaPES }) {
    const M = E + H - sogliaGlob * F, Mp = E / RefE + H / RefH - F / (1 - sogliaPES);
    const dG = sogliaGlob / etaE - 1 - r * etaT / etaE;
    const dP = 1 / ((1 - sogliaPES) * etaE) - 1 / RefE - r * etaT / (etaE * RefH);
    const x = (m, d) => (m < 0 ? 0 : d <= 0 ? Infinity : m / d);
    return { M, Mp, xGlob: x(M, dG), xPES: x(Mp, dP) };
  }
  function budget(d) {
    const q = { r: 0, sogliaGlob: 0.75, sogliaPES: 0, potenzaKW: null, oreRimaste: null, dissipatoreKW: null, ...d };
    for (const k of ["E", "H", "F", "etaE", "etaT", "RefE", "RefH"]) if (!valido(q[k])) throw new Error(`budget: manca ${k}`);
    if (!(q.r >= 0 && q.r < 1)) throw new Error("budget: la frazione di calore recuperata va da 0 a meno di 1");
    const l = limitiOreInPiu(q);
    return chiudi(q, l, l.xGlob, l.xPES);
  }
  function chiudi(q, l, xGlob, xPES) {
    const cand = [["rendimento globale", xGlob], ["PES", xPES]];
    if (valido(q.potenzaKW) && valido(q.oreRimaste)) cand.push(["ore rimaste", q.potenzaKW * q.oreRimaste / 1000]);
    const perX = (1 - q.r) * q.etaT / q.etaE;                        // MWh dissipati per MWh elettrico in più
    if (valido(q.dissipatoreKW) && valido(q.oreRimaste)) cand.push(["dissipatore", q.dissipatoreKW * q.oreRimaste / 1000 / perX]);
    cand.sort((a, b) => a[1] - b[1]);
    const x = cand[0][1];
    const lim = [["rendimento globale", l.M], ["PES", q.RefH * l.Mp]].sort((a, b) => a[1] - b[1])[0];
    const sostituito = Math.min(q.H, Math.max(0, lim[1]));
    return {
      margineGlob: l.M, marginePES: l.Mp, superatoDi: Math.max(0, -lim[1]),
      oreInPiu: { MWhe: x, dissipati: x * perX, ore: valido(q.potenzaKW) && q.potenzaKW > 0 ? x * 1000 / q.potenzaKW : null,
        limite: cand[0][0], limiti: Object.fromEntries(cand) },
      caloreSostituito: { dissipati: sostituito, limite: sostituito < Math.max(0, lim[1]) ? "calore utile" : lim[0] },
    };
  }
  // RefE dipende dalla quota immessa, che cambia con x: refEdi(E, Imm) → RefE; Imm immessa finora, qImm = quota immessa
  // dell'elettricità in più. Bisezione dal lato sicuro; con RefE costante dà la formula chiusa.
  function budgetBisezione(d) {
    const q = { r: 0, sogliaGlob: 0.75, sogliaPES: 0, Imm: 0, qImm: 0, ...d };
    if (typeof q.refEdi !== "function") throw new Error("budget: manca refEdi(E, Imm)");
    const refEx = (x) => q.refEdi(q.E + x, q.Imm + q.qImm * x);
    q.RefE = refEx(0);
    const l = limitiOreInPiu(q);
    const margine = (x) => (q.E + x) / refEx(x) + (q.H + q.r * x * q.etaT / q.etaE) / q.RefH - (q.F + x / q.etaE) / (1 - q.sogliaPES);
    let xPES = 0;
    if (margine(0) >= 0) {
      let a = 0, b = Math.max(1, q.E);
      while (margine(b) >= 0 && b < 1e9) { a = b; b *= 2; }
      if (margine(b) >= 0) xPES = Infinity;
      else { for (let i = 0; i < 200; i++) { const m = (a + b) / 2; if (margine(m) >= 0) a = m; else b = m; } xPES = a; }
    }
    return chiudi(q, l, l.xGlob, xPES);
  }

  const API = { TIPI_RECUPERO, tabelle, annoRif, refE, refH, perditeUE, quotaChp, pes, kMedio, carPes, co2Specifica,
    accisaGas, accisaGasDomestica, accisaElettricaMese, budget, budgetBisezione };
  radice.EUGENIO_CAR = API;
  if (typeof module !== "undefined" && module.exports) module.exports = API;
})(typeof self !== "undefined" ? self : globalThis);
