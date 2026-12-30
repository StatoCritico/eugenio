"use strict";
// Cogenerazione › Calcolo CHP in autoconsumo: i conti lunghi fuori dalla pagina (30/12/2026). È un Web Worker, ma lo stesso codice
// gira anche nella pagina se il browser non ammette i worker (EUGENIO_CHP_ESECUTORE). Nessuna richiesta di rete: carica solo i due motori.
//   → { tipo: "avvio", cat, norme, modelli }      una volta sola
//   → { tipo: "calcola", id, valori, serie }      ← { id, tipo: "base", out } poi "taglie" e, a pezzi, "modelli"; ← { id, tipo: "errore", testo, mancanti }
//   → { tipo: "ore", id }                         ← { id, tipo: "ore", righe } dell'ultimo caso
// Un calcolo nuovo ferma il confronto dei modelli di quello prima.
(function (radice) {
  const DA_WORKER = typeof document === "undefined" && typeof importScripts === "function";
  if (DA_WORKER) importScripts(`car_calcolo.js${location.search}`, `chp_calcolo.js${location.search}`);
  function esecutore(manda) {
    const C = radice.EUGENIO_CHP, st = { cat: null, norme: null, modelli: {}, ultimo: 0, out: null };
    const pausa = () => new Promise((ok) => setTimeout(ok, 0));
    async function calcola({ id, valori, serie }) {
      st.ultimo = id;
      await pausa(); if (st.ultimo !== id) return;
      try {
        const ing = C.daCatalogo(st.cat, valori, serie, { modelli: st.modelli }), { p, out } = C.analizza(ing, st.norme);
        st.out = out;
        const { ore, carichi, calendario, matrice, ...leggero } = out;
        manda({ id, tipo: "base", out: { ...leggero, consumi: { el: leggero.vista.mesi.el, th: leggero.vista.mesi.th } }, usati: { PGcald: p.PGcald, PGchp: p.PGchp, PrezzoCesF: p.PrezzoCesF || null } });
        await pausa(); if (st.ultimo !== id) return;
        const x = C.contesto(p);
        manda({ id, tipo: "taglie", taglie: C.dimensiona(p, x) });
        const nomi = Object.keys(p.DB), righe = [];
        for (let i = 0; i < nomi.length; i += 8) {
          await pausa(); if (st.ultimo !== id) return;
          righe.push(...C.confrontaModelli(p, nomi.slice(i, i + 8), x));
        }
        manda({ id, tipo: "modelli", modelli: righe });
      } catch (e) { manda({ id, tipo: "errore", testo: e.message || String(e), mancanti: e.mancanti || [] }); }
    }
    return (d) => {
      if (d.tipo === "avvio") { st.cat = d.cat; st.norme = radice.EUGENIO_CAR.tabelle(d.norme); st.modelli = C.modelliDa(d.modelli); } else if (d.tipo === "calcola") calcola(d);
      else if (d.tipo === "ferma") { st.ultimo = d.id; st.out = null; } else if (d.tipo === "ore") manda({ id: d.id, tipo: "ore", righe: st.out ? C.righeOre(st.out) : null });
    };
  }
  if (DA_WORKER) { const fai = esecutore((m) => postMessage(m)); radice.onmessage = (e) => fai(e.data); } else radice.EUGENIO_CHP_ESECUTORE = esecutore;
})(typeof self !== "undefined" ? self : globalThis);
