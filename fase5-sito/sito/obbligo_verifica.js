"use strict";
// Verifiche della pagina «Obbligo di rinnovabili» (26/12/2026), sopra obbligo_fer.js: superficie S, potenza prevista contro la minima,
// quote di copertura con i consumi dell'utente, testo per la relazione. Funzioni pure, senza DOM (prove con Node).
//   EUGENIO_VERIFICA_FER.superfici({ sagoma, conAggetto, aggetto, regione, mano })
//     → { nazionale, regionale, fonte, note }     quale S usare: a mano vince; aggetti secondo la definizione di Stato e Regione
//   .potenza(o, { prevista, altra, modulo_w, area_modulo })       o = risultato di EUGENIO_OBBLIGO.calcola
//     → { dovuta, prevista, totale, manca, moduli, area, copre, quota }
//   .quote(o, consumi, teleriscaldamento)     consumi = { acs, risc, raff }: { tot, rin } in kWh/anno, tot null = non c'è
//     → { righe: [{ chi, voce, dovuta, raggiunta, ok, totale, rinnovabile }], errori }
//   .daVerificare(o) → frasi di o.note da controllare prima di firmare     .testo(o, dati) → testo per la relazione
(function (radice) {
  const NUM = radice.EUGENIO_NUMERI || (typeof module !== "undefined" && module.exports ? require("./numeri.js") : null), fmt = (v, d = 0) => NUM.formato(v, d);
  const su2 = (v) => fmt(Math.ceil(Math.round(v * 1e8) / 1e6) / 100, 2);       // kW dell'unità, per eccesso
  const breve = (v) => fmt(v, Math.abs(v - Math.round(v)) < 1e-9 ? 0 : 1);
  const data = (d) => d.split("-").map(Number).reverse().join("/");
  const NOMI = { acs: "acqua calda sanitaria", risc: "riscaldamento", raff: "raffrescamento" };
  // nell'Intesa del 20/10/2016 (regolamento edilizio tipo) la sagoma comprende gli sporti oltre 1,50 m
  const SPORTO_SAGOMA = 1.5;

  function superfici({ sagoma = null, conAggetto = null, aggetto = 0, regione = null, mano = null }) {
    if (mano > 0) return { nazionale: mano, regionale: null, fonte: "scritta da te", note: [] };
    if (!(sagoma > 0)) return null;
    const largo = aggetto > 0 && conAggetto > sagoma, conta = largo && aggetto > SPORTO_SAGOMA, note = [];
    if (largo) note.push(conta ? `Sporto di ${fmt(aggetto, 2)} m contato nella sagoma perché supera 1,50 m (definizione dell'Intesa del 20/10/2016 sul regolamento edilizio tipo): che valga anche qui è una nostra lettura.`
      : `Sporto di ${fmt(aggetto, 2)} m non contato per lo Stato: fino a 1,50 m non entra nella sagoma (Intesa del 20/10/2016 sul regolamento edilizio tipo); è una nostra lettura.`);
    return { nazionale: conta ? conAggetto : sagoma, regionale: largo && regione === "03" && !conta ? conAggetto : null, fonte: "sagome dei corpi, unite", note };
  }

  function potenza(o, { prevista = 0, altra = 0, modulo_w: w = 430, area_modulo: a = 1.95 } = {}) {
    const totale = (prevista || 0) + (altra || 0), dovuta = o.kw;
    const quota = o.millesimi ? { valore: o.millesimi.valore, dovuta: o.millesimi.kw, copre: totale + 1e-6 >= o.millesimi.kw } : null;
    if (dovuta === null || o.esito === "nessuno") return { dovuta: null, prevista, altra, totale, manca: null, moduli: null, area: null, copre: null, quota: null };
    const manca = Math.max(0, dovuta - totale), moduli = manca > 1e-6 ? Math.ceil(Math.round(manca * 1e6) / (w * 1e3)) : 0;
    return { dovuta, prevista, altra, totale, manca: manca > 1e-6 ? manca : 0, moduli, area: moduli * a, copre: manca <= 1e-6, quota };
  }

  function quote(o, consumi, teleriscaldamento = false) {
    const errori = [], righe = [], c = {};
    for (const k of Object.keys(NOMI)) {
      const x = consumi[k] || {}, tot = x.tot > 0 ? x.tot : null, rin = x.rin > 0 ? x.rin : 0;
      if (rin && tot === null) errori.push(`${NOMI[k]}: manca il consumo totale`);
      else if (tot !== null && rin > tot * (1 + 1e-9)) errori.push(`${NOMI[k]}: la parte rinnovabile supera il totale`);
      c[k] = { tot, rin };
    }
    const senzaAcs = ["secondo", "impianto"].includes(o.intervento), base = senzaAcs ? ["risc", "raff"] : ["acs", "risc", "raff"];
    const raggiunta = (voci) => {
      const v = voci.filter((k) => c[k].tot !== null), tot = v.reduce((s, k) => s + c[k].tot, 0), rin = v.reduce((s, k) => s + c[k].rin, 0);
      return { totale: tot || null, rinnovabile: tot ? rin : null, raggiunta: tot && !errori.length ? 100 * rin / tot : null };
    };
    for (const [chi, r] of [["Stato", o.nazionale], [o.regione ? o.regione.nome : "Regione", o.regionale]]) {
      if (!r || r.esito === "nessuno") continue;
      if (r.quote.acs !== null) righe.push({ chi, voce: NOMI.acs, dovuta: r.quote.acs, ...raggiunta(["acs"]) });
      if (r.quote.totale !== null) righe.push({ chi, voce: `${senzaAcs ? "" : "acqua calda + "}riscaldamento + raffrescamento`, dovuta: r.quote.totale, ...raggiunta(base) });
    }
    // con riscaldamento e raffrescamento vuoti la somma sarebbe la sola acqua calda: non è la quota complessiva
    righe.forEach((r) => {
      if (/riscaldamento/.test(r.voce) && c.risc.tot === null && c.raff.tot === null) r.raggiunta = null;
      r.ok = teleriscaldamento || r.raggiunta === null ? null : r.raggiunta + 1e-9 >= r.dovuta;
    });
    return { righe, errori, teleriscaldamento };
  }

  const daVerificare = (o) => o.note.filter((n) => /nostra lettura|non è stato aperto|per analogia|non è verificat|chiedi conferma/.test(n));

  function formula(o, S) {
    const f = o.pubblico ? 1.1 : 1, r = o.regionale && o.regionale.kw === o.kw ? o.regionale : o.nazionale;
    if (!r || !r.k || r.kw === null || Math.abs(r.k * S * f - r.kw) > 1e-3) return "";
    return `P = k · S${o.pubblico ? " · 1,1" : ""} = ${r.k < 0.02 && Math.abs(1 / r.k - Math.round(1 / r.k)) < 1e-9 ? `1/${Math.round(1 / r.k)}` : fmt(r.k, Math.abs(r.k * 100 - Math.round(r.k * 100)) < 1e-9 ? 2 : 3)} · ${breve(S)}${o.pubblico ? " · 1,1" : ""} = `;
  }
  const norma = (n) => (n ? `${n.nome}, ${n.punto}` : "");
  const elenco = (v) => (v.length < 2 ? v.join("") : `${v.slice(0, -1).join(", ")} e ${v[v.length - 1]}`);

  // dati: { comune, S: superfici(), sRegione, potenza, quote, deroga: { motivi: [], note }, economia: { kwp, van, tir, pbt, lcoe } }
  function testo(o, { comune = null, S, potenza: p, quote: q = null, deroga = null, economia = null }) {
    const par = [];
    const usata = S.regionale && o.regionale && o.regionale.kw === o.kw && o.regionale.kw !== (o.nazionale || {}).kw ? S.regionale : S.nazionale;
    par.push(`Obbligo di fonti rinnovabili. L'intervento è classificato come ${o.nomeIntervento}${o.pubblico ? ", su un edificio pubblico" : ""}${comune ? `, nel comune di ${comune}${o.regione ? ` (${o.regione.nome})` : ""}` : ""}. `
      + `Il titolo edilizio è stato chiesto il ${data(o.data)}. La superficie in pianta S dell'edificio è ${breve(usata)} m² (${S.fonte === "scritta da te" ? "indicata dal progettista" : S.fonte}).`);
    if (o.esito === "nessuno") par.push(`Con queste condizioni non risulta un obbligo di fonti rinnovabili${o.nazionale ? ` (${norma(o.nazionale.norma)}${o.regionale ? `; ${norma(o.regionale.norma)}` : ""})` : ""}.`);
    else {
      if (o.kw !== null) {
        par.push(`${o.esito === "verificare" ? "Se l'obbligo si applica, la" : "La"} potenza elettrica minima da rinnovabili è ${formula(o, usata)}${fmt(o.kwMinimo, 1)} kW (${norma(o.norma)}).`
          + (o.regionale && o.nazionale && o.nazionale.kw !== null ? ` Il minimo nazionale è ${fmt(o.nazionale.kwMinimo, 1)} kW (${norma(o.nazionale.norma)}).` : "")
          + (o.millesimi ? ` La potenza riguarda l'intero edificio; all'unità, con ${breve(o.millesimi.valore)} millesimi, corrispondono ${su2(o.millesimi.kw)} kW.` : ""));
        if (p && p.totale > 0) par.push(`Il progetto prevede ${fmt(p.totale, 1)} kW${!(p.altra > 0) ? " di fotovoltaico" : p.prevista > 0 ? `, di cui ${fmt(p.prevista, 1)} kWp di fotovoltaico nuovo e ${fmt(p.altra, 1)} kW già presenti o da altre fonti` : " già presenti o da altre fonti"}: `
          + (p.copre ? "la potenza minima è raggiunta." : `mancano ${fmt(Math.ceil(p.manca * 10 - 1e-6) / 10, 1)} kW alla potenza minima.`)
          + (p.quota && !p.copre ? ` Da sola la potenza prevista ${p.quota.copre ? "copre" : "non copre"} la quota dell'unità.` : ""));
      }
      if (q && q.teleriscaldamento) par.push("L'edificio è servito da una rete di teleriscaldamento efficiente che copre tutto il fabbisogno: le quote di copertura non si applicano, la potenza sì.");
      else if (q && q.righe.some((r) => r.raggiunta !== null)) par.push(`Con i consumi di progetto la copertura da rinnovabili è: ${elenco(q.righe.filter((r) => r.raggiunta !== null).map((r) =>
        `${r.voce} ${fmt(r.raggiunta, 1)} % contro ${breve(r.dovuta)} % (${r.chi})`))}. ${q.righe.every((r) => r.ok) ? "Le quote sono raggiunte." : q.righe.some((r) => r.ok === false) ? "Le quote non sono tutte raggiunte." : "Le altre quote non sono state verificate."}`);
      else if (o.quote.acs !== null || o.quote.totale !== null) par.push("Le quote di copertura dei consumi vanno verificate con i consumi calcolati nel progetto.");
      if (deroga && (deroga.motivi.length || deroga.note)) par.push(`Motivi per cui l'obbligo non si può rispettare del tutto, dichiarati dal progettista: ${[elenco(deroga.motivi), deroga.note].filter(Boolean).join(". ").replace(/\.+$/, "")}. `
        + "Vanno documentati per tutte le tecnologie disponibili.");
      const e = economia && [["van", (v) => `VAN ${fmt(v)} €`], ["tir", (v) => `TIR ${fmt(v, 1)} %`], ["pbt", (v) => `tempo di rientro ${fmt(v, 1)} anni`], ["lcoe", (v) => `LCOE ${fmt(v, 3)} €/kWh`]]
        .filter(([k]) => economia[k] !== null && economia[k] !== undefined).map(([k, f]) => f(economia[k]));
      if (e && e.length) par.push(`Conti economici dell'impianto${economia.kwp > 0 ? ` da ${fmt(economia.kwp, 1)} kWp` : ""}: ${elenco(e)}. La norma non fissa una soglia di convenienza: il giudizio è del progettista.`);
    }
    return par.join("\n\n");
  }

  const API = { superfici, potenza, quote, daVerificare, testo, formula, SPORTO_SAGOMA };
  radice.EUGENIO_VERIFICA_FER = API;
  if (typeof module !== "undefined" && module.exports) module.exports = API;
})(typeof self !== "undefined" ? self : globalThis);
