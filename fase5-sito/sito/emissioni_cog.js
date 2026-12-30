"use strict";
// Cogenerazione › Emissioni (report 18, 05/11/2026): CO₂ del cogeneratore contro quella dell'alternativa separata
// (elettricità dalla rete + calore da una caldaia a gas), con i fattori di emissione di ISPRA (Rapporto 430/2026,
// Tabelle 1.4, 1.7 e 1.8, CC BY 4.0, in dati/ispra_fattori_emissione.json). Tutto nel browser, nessun dato inviato al server.
// **Nessun prezzo.** (30/12/2026) Il giudizio è sempre rispetto alle centrali termoelettriche, cioè agli impianti che il cogeneratore fa
// lavorare di meno; gli altri fattori di ISPRA stanno in una tabella di confronto, chiusa in partenza.
//
//   calcola({ elettrica_mwh, calore_mwh, gas_mwh_pci }, { fattore_rete_g_kwh, fattore_gas_t_tj, rendimento_caldaia })
//     → { co2_chp_t, co2_rete_t, co2_caldaia_t, co2_separata_t, evitata_t, evitata_pct, intensita_kg_mwh }
//   daTaglia({ potenza_kwe, ore, rendimento_elettrico, rendimento_termico }) → { elettrica_mwh, calore_mwh, gas_mwh_pci }
//   controlla(d) → [{ livello, testo, campo }]      altre(d, f, { etaSistema, quotaImmessa }) → energia primaria e tep
(function (radice) {
  // numeri col punto delle migliaia (numeri.js); in node (prove) lo si carica con require
  const NUMERI = () => (typeof EUGENIO_NUMERI !== "undefined" ? EUGENIO_NUMERI : require("./numeri.js"));
  const KWH_SMC = (8190 * 4.1868) / 3600;        // pci del gas di ISPRA: 8190 kcal/Sm³ ≈ 9,525 kWh/Sm³
  const TJ_MWH = 277.7778;                        // 1 TJ = 277,78 MWh
  const ETICHETTE = { termoelettrica_lorda_solo_fossili: "produzione termoelettrica lorda, solo fossili",
    termoelettrica_lorda: "produzione termoelettrica lorda", produzione_elettrica_lorda: "produzione elettrica lorda (con le rinnovabili)",
    consumi_elettrici: "consumi elettrici (con perdite di rete e importazioni)" };

  function daTaglia({ potenza_kwe, ore, rendimento_elettrico, rendimento_termico }) {
    if (!(potenza_kwe > 0) || !(ore > 0) || !(rendimento_elettrico > 0 && rendimento_elettrico < 1) || !(rendimento_termico >= 0)
        || rendimento_elettrico + rendimento_termico > 1) return null;
    const e = potenza_kwe * ore / 1000, g = e / rendimento_elettrico;
    return { elettrica_mwh: e, calore_mwh: g * rendimento_termico, gas_mwh_pci: g };
  }
  function calcola(d, f) {
    const e = +d.elettrica_mwh, q = +d.calore_mwh, g = +d.gas_mwh_pci;
    if (!(e >= 0) || !(q >= 0) || !(g > 0) || !(f.fattore_rete_g_kwh > 0) || !(f.fattore_gas_t_tj > 0)
        || !(f.rendimento_caldaia > 0 && f.rendimento_caldaia <= 1.1)) return null;
    const kgGas = f.fattore_gas_t_tj * 1000 / TJ_MWH;     // kg CO₂ per MWh di gas (pci)
    const co2Chp = g * kgGas / 1000;
    const co2Rete = e * f.fattore_rete_g_kwh / 1000;      // MWh × g/kWh = kg… /1000 → t (g/kWh = kg/MWh)
    const co2Caldaia = (q / f.rendimento_caldaia) * kgGas / 1000;
    const sep = co2Rete + co2Caldaia;
    return { co2_chp_t: co2Chp, co2_rete_t: co2Rete, co2_caldaia_t: co2Caldaia, co2_separata_t: sep, evitata_t: sep - co2Chp,
      evitata_pct: sep > 0 ? 100 * (sep - co2Chp) / sep : null, gas_kg_mwh: kgGas,
      rendimento_globale: (e + q) / g, intensita_kg_mwh: (e + q) > 0 ? 1000 * co2Chp / (e + q) : null,
      // fattore della rete sotto il quale il cogeneratore emette più dell'alternativa separata
      soglia_rete_g_kwh: e > 0 ? Math.max(0, (co2Chp - co2Caldaia) * 1000 / e) : null };
  }
  const TERMO = "termoelettrica_lorda";
  // produzione da gas naturale, g CO₂/kWh lordi: ISPRA, Rapporto 430/2026, Tabella 1.8
  const DA_GAS = { 2020: 371.7, 2021: 372.6, 2022: 369.6, 2023: 371.9, 2024: 370.6, 2025: 370.6 };
  // campi vuoti, numeri impossibili e rendimenti sospetti (sul potere calorifico inferiore)
  function controlla(d) {
    const out = [], v = (k, campo, nome, zero = true) => { const x = d[k]; if (!Number.isFinite(x)) out.push({ livello: "errore", campo, testo: `${nome}: scrivi un numero.` }); else if (x < 0 || (!zero && x === 0)) out.push({ livello: "errore", campo, testo: `${nome}: serve un numero maggiore di zero.` }); };
    v("elettrica_mwh", "elettrica", "Energia elettrica prodotta", false); v("calore_mwh", "calore", "Calore utile"); v("gas_mwh_pci", "gas", "Gas consumato", false);
    if (out.length) return out;
    const eta = (d.elettrica_mwh + d.calore_mwh) / d.gas_mwh_pci;
    if (eta > 1.05) out.push({ livello: "errore", campo: "gas", testo: `Elettricità e calore sono il ${NUMERI().formato(100 * eta)} % del gas: non è possibile. Controlla le unità di misura.` });
    else if (eta > 0.95) out.push({ livello: "avviso", campo: "gas", testo: "Il rendimento globale supera il 95 %: è possibile solo con la condensazione dei fumi." });
    return out;
  }
  // energia primaria: l'elettricità al rendimento del parco termoelettrico, il calore a quello della caldaia (non è il PES della CAR)
  function altre(d, { rendimento_caldaia, etaSistema = 0.46, quotaImmessa = 0 }) {
    const { elettrica_mwh: e, calore_mwh: q, gas_mwh_pci: g } = d, sep = e / etaSistema + q / rendimento_caldaia;
    return { primaria_mwh: sep - g, primaria_pct: 100 * (sep - g) / sep, tep_evitati: e * (1 - quotaImmessa) * 0.187 - (g - q / rendimento_caldaia) * 0.086 };
  }
  // perdite di rete evitate: solo per la quota usata sul posto e solo per i fattori riferiti alla produzione
  const conPerdite = (f, perdite, quotaImmessa) => f * (quotaImmessa + (1 - quotaImmessa) / (1 - perdite));
  const API = { KWH_SMC, TJ_MWH, ETICHETTE, TERMO, DA_GAS, daTaglia, calcola, controlla, altre, conPerdite };
  radice.EUGENIO_EMISSIONI = API;
  if (typeof module !== "undefined" && module.exports) { module.exports = API; return; }

  // ------------------------------------------------------------------ pagina
  const $ = (id) => document.getElementById(id);
  if (!$("calcola-emissioni")) return;
  const P = window.EUGENIO_COG_PAGINA, G = window.EUGENIO_FV_GRAFICI, { h, fmt } = P, stato = { dati: null, ultimo: null }, num = (id, max) => P.numero($(id).value, max);

  const modo = () => { const i = document.querySelector('input[name="modo-cog"]:checked'); return i ? i.value : "consuntivo"; };
  function mostraModo() { $("campi-consuntivo").hidden = modo() !== "consuntivo"; $("campi-taglia").hidden = modo() !== "taglia"; }
  document.querySelectorAll('input[name="modo-cog"]').forEach((i) => i.addEventListener("change", mostraModo));
  // un risultato vecchio accanto a dati nuovi inganna: sparisce finché non si ricalcola
  $("modulo-emissioni").addEventListener("input", () => { if (!$("passo-risultati").hidden) { $("passo-risultati").hidden = true; stato.ultimo = null; messaggio("I dati sono cambiati: premi «Calcola le emissioni»."); } });

  function riempiAnni() {
    const s = $("anno-fattori"); s.replaceChildren(...Object.keys(stato.dati.elettrico_g_kwh.anni).sort().reverse().map((a) => new Option(a + (stato.dati.elettrico_g_kwh.preliminari.includes(a) ? " (preliminare)" : ""), a)));
  }
  function fattori() {
    const a = $("anno-fattori").value, el = stato.dati.elettrico_g_kwh, anniGas = Object.keys(stato.dati.gas_naturale.anni).sort(), ag = anniGas.includes(a) ? a : anniGas.filter((x) => x <= a).pop() || anniGas[0];
    return { anno: a, anno_gas: ag, rete: Object.fromEntries(el.campi.map((c, i) => [c, el.anni[a][i]])), gas_t_tj: stato.dati.gas_naturale.anni[ag].t_co2_tj };
  }
  function ingressi() {
    if (modo() === "taglia") {
      const v = [num("potenza"), num("ore"), num("eta-e", 100), num("eta-t", 100)], nomi = ["Potenza elettrica", "Ore equivalenti", "Rendimento elettrico", "Rendimento termico"], i = v.findIndex((x, k) => !(k === 3 ? x >= 0 : x > 0));
      if (i >= 0) return { errore: `${nomi[i]}: serve un numero maggiore di zero.`, campo: ["potenza", "ore", "eta-e", "eta-t"][i] };
      if (v[2] + v[3] > 105) return { errore: "Rendimento elettrico e termico insieme superano il 105 %: controllali.", campo: "eta-t" };
      if (v[1] > 8784) return { errore: "Le ore in un anno sono al massimo 8.784.", campo: "ore" };
      const e = v[0] * v[1] / 1000, g = e / (v[2] / 100); return { elettrica_mwh: e, calore_mwh: g * v[3] / 100, gas_mwh_pci: g };
    }
    const gas = num("gas"); return { elettrica_mwh: num("elettrica"), calore_mwh: num("calore"), gas_mwh_pci: $("unita-gas").value === "smc" ? gas * KWH_SMC / 1000 : gas };
  }
  function messaggio(t, errore = false) { const m = $("messaggio-emissioni"); m.textContent = t; m.classList.toggle("errore", errore); }
  function ferma(t, campo) { $("passo-risultati").hidden = true; stato.ultimo = null; messaggio(t, true); document.querySelectorAll("#modulo-emissioni [aria-invalid]").forEach((e) => e.removeAttribute("aria-invalid")); if (campo && $(campo)) $(campo).setAttribute("aria-invalid", "true"); }

  function esegui() {
    if (!stato.dati) return ferma("I fattori di emissione non sono stati caricati: ricarica la pagina.");
    const d = ingressi(); if (d.errore) return ferma(d.errore, d.campo);
    const c = controlla(d), err = c.find((x) => x.livello === "errore"); if (err) return ferma(err.testo, err.campo);
    const eta = num("eta-caldaia", 110) / 100, perdite = num("perdite", 100) / 100, imm = num("quota-immessa", 100) / 100, etaS = +$("eta-sistema").value;
    if (!(eta >= 0.5 && eta <= 1.1)) return ferma("Rendimento della caldaia: scrivi un numero tra 50 e 110.", "eta-caldaia");
    if (!(perdite >= 0 && perdite <= 0.2)) return ferma("Perdite di rete evitate: scrivi un numero tra 0 e 20.", "perdite");
    if (!(imm >= 0 && imm <= 1)) return ferma("Quota immessa in rete: scrivi un numero tra 0 e 100.", "quota-immessa");
    ferma("");
    const f = fattori(), con = (g) => calcola(d, { fattore_rete_g_kwh: g, fattore_gas_t_tj: f.gas_t_tj, rendimento_caldaia: eta }), fr = conPerdite(f.rete[TERMO], perdite, imm), r = con(fr), a = altre(d, { rendimento_caldaia: eta, etaSistema: etaS, quotaImmessa: imm });
    messaggio(`${r.evitata_t >= 0 ? `Rispetto alle centrali termoelettriche e alla caldaia il cogeneratore evita ${fmt(r.evitata_t, 1)} t di CO₂ all'anno (${fmt(r.evitata_pct, 1)} %).` : `Rispetto alle centrali termoelettriche e alla caldaia il cogeneratore emette ${fmt(-r.evitata_t, 1)} t di CO₂ all'anno in più.`}${c.length ? ` ${c[0].testo}` : ""}`);
    const righe = [["Energia elettrica prodotta", d.elettrica_mwh, "MWh"], ["Calore utile", d.calore_mwh, "MWh"], ["Gas consumato (PCI)", d.gas_mwh_pci, "MWh"], ["Gas consumato", d.gas_mwh_pci * 1000 / KWH_SMC, "Sm³", 0], ["Rendimento globale", 100 * r.rendimento_globale, "%"],
      ["CO₂ del cogeneratore", r.co2_chp_t, "t"], [`CO₂ delle centrali termoelettriche per la stessa elettricità (${fmt(fr, 1)} g/kWh)`, r.co2_rete_t, "t"], [`CO₂ della caldaia per lo stesso calore (rendimento ${fmt(100 * eta)} %)`, r.co2_caldaia_t, "t"], ["CO₂ evitata (+) o aggiunta (−)", r.evitata_t, "t"], ["CO₂ evitata, in percentuale", r.evitata_pct, "%"], ["CO₂ per ogni kWh utile", r.intensita_kg_mwh, "g/kWh", 0],
      ["Fattore di pareggio: sotto questo valore il cogeneratore emette di più", r.soglia_rete_g_kwh, "g/kWh", 0], [`Energia primaria risparmiata, con centrali al ${fmt(100 * etaS, 1)} % (non è il PES)`, a.primaria_mwh, "MWh"], ["Energia primaria risparmiata, in percentuale", a.primaria_pct, "%"], ["Tep risparmiati, sull'energia che entra nell'edificio", a.tep_evitati, "tep"]].map(([voce, valore, unita, decimali = 1]) => ({ voce, valore, unita, decimali }));
    $("risultati-emissioni").replaceChildren(P.tabella([["voce", "Voce"], ["valore", "Valore", 1], ["unita", "Unità"]], righe, "Emissioni del cogeneratore in un anno"));
    const altri = [...Object.entries(f.rete).map(([k, v]) => [ETICHETTE[k], k === "consumi_elettrici" ? v : conPerdite(v, perdite, imm), k]), ...(DA_GAS[f.anno] ? [["produzione da solo gas naturale", conPerdite(DA_GAS[f.anno], perdite, imm), "gas"]] : [])].map(([nome, g, k]) => { const x = con(g); return { nome: k === TERMO ? `${nome} (usato sopra)` : nome, g, t: x.evitata_t, pct: x.evitata_pct, scelto: k === TERMO }; });
    $("sensibilita").replaceChildren(P.tabella([["nome", `Fattore di ISPRA, ${f.anno}`], ["g", "g CO₂/kWh", 1], ["t", "CO₂ evitata (t)", 1], ["pct", "%", 1]], altri, "Con altri fattori di ISPRA"));
    $("passo-risultati").hidden = false;
    const D = { tipo: "barre", etichette: ["cogeneratore", "centrali e caldaia"], unita: "t", dec: 1, pile: [{ serie: [0, 1, 2] }], serie: [{ nome: "gas del cogeneratore", colore: "#a05a2c", valori: [r.co2_chp_t, null] }, { nome: "centrali termoelettriche", colore: "#c98a5a", valori: [null, r.co2_rete_t] }, { nome: "caldaia", colore: "#e0b48c", valori: [null, r.co2_caldaia_t] }] };
    G.mostra($("grafico-emissioni"), "CO₂ del cogeneratore e dell'alternativa separata", D, { nomeFile: "emissioni-co2" });
    $("nota-anno").textContent = f.anno === f.anno_gas ? "" : `Il fattore del gas naturale del ${f.anno} non è ancora pubblicato: si usa quello del ${f.anno_gas}.`;
    stato.ultimo = { righe, altri, D, f, d };
  }
  $("calcola-emissioni").addEventListener("click", esegui);
  // collegamento: i campi sono controlli data-collegamento; calcolato=1 se il risultato era in vista
  if (window.EUGENIO_COLLEGAMENTO) window.EUGENIO_COLLEGAMENTO.registra({ chiavi: ["calcolato"], pronto: () => !!stato.dati, leggi: () => ({ calcolato: $("passo-risultati").hidden ? null : "1" }), applica: (p) => { if (p.get("calcolato") === "1") esegui(); } });
  const fonti = () => [{ testo: `${stato.dati.citazione.replace("1.4 e 1.7", "1.4, 1.7 e 1.8")} (${stato.dati.licenza})`, url: stato.dati.url }];
  P.scaricatore($("scarica-emissioni"), { file: "emissioni-cogeneratore", serve: () => !!stato.ultimo, documento: async (img) => {
    const u = stato.ultimo, sez = [{ titolo: "Emissioni", blocchi: [{ tipo: "paragrafo", testo: $("messaggio-emissioni").textContent }, { tipo: "avvertenza", testo: "Pagina sperimentale: stima da controllare." }, { tipo: "chiave_valore", voci: u.righe.map((x) => ({ nome: x.voce, valore: x.valore, unita: x.unita, decimali: x.decimali })) }] }];
    if (img) { const x = await G.immagine(u.D, "CO₂ del cogeneratore e dell'alternativa separata", "jpeg", { larghezza: 900, altezza: 330, scala: 1.5, fonte: false }); sez.push({ titolo: "Grafico", blocchi: [{ tipo: "immagine", didascalia: "CO₂ in un anno", jpeg: { byte: new Uint8Array(await x.arrayBuffer()), larghezza: x.larghezza, altezza: x.altezza } }] }); }
    sez.push({ titolo: "Altri fattori di ISPRA", blocchi: [{ tipo: "paragrafo", testo: `Solo per confronto. Fattori elettrici del ${u.f.anno}, gas naturale del ${u.f.anno_gas}.` }, { tipo: "tabella", intestazioni: ["Fattore", "g CO₂/kWh", "CO₂ evitata (t)", "%"], decimali: [null, 1, 1, 1], righe: u.altri.map((x) => [x.nome, x.g, x.t, x.pct]) }] });
    return { titolo: "Emissioni del cogeneratore", sottotitolo: "Cogenerazione", sezioni: sez, fonti: fonti() };
  } });
  // chi arriva da «Calcolo CHP in autoconsumo» o dalla simulazione trova già elettricità, calore e gas
  function daSessione() {
    const s = P.sessione(), x = s && s.sintesi; if (!x || !(x.TotEel > 0) || !(x.TotGasCHP > 0) || new URLSearchParams(location.search).has("modo")) return false;
    const t = (v, d = 1) => P.scritto(+v.toFixed(d)); document.querySelector('input[name="modo-cog"][value="consuntivo"]').checked = true;
    $("elettrica").value = t(x.TotEel / 1000); $("calore").value = t(x.TotUtile / 1000); $("gas").value = t(x.TotGasCHP, 0); $("unita-gas").value = "smc"; if (x.TotImm >= 0) $("quota-immessa").value = t(100 * x.TotImm / x.TotEel); if (s.ingressi.EtaCaldaie > 0) $("eta-caldaia").value = t(100 * s.ingressi.EtaCaldaie);
    $("ripreso-emissioni").hidden = false; return true;
  }
  (async function avvio() {
    try {
      const r = await fetch(`dati/ispra_fattori_emissione.json${P.V}`); stato.dati = await r.json(); riempiAnni();
      $("fonte-fattori").textContent = `${stato.dati.citazione} (${stato.dati.licenza}). Dati 2025 preliminari.`;
      const c = daSessione(); mostraModo(); if (c) esegui();
    } catch (e) { mostraModo(); messaggio("I fattori di emissione non si sono caricati: ricarica la pagina.", true); }
  })();
})(typeof self !== "undefined" ? self : globalThis);
