/* Numeri nel testo mostrato (20/11/2026, regola in README_stile.md, «Numeri»): sempre con il punto delle migliaia,
   anche a 4 cifre (1.234, non 1234), e la virgola dei decimali.

   EUGENIO_NUMERI.formato(v, decimali = 0, minimi = decimali, vuoto = "–")
       testo del numero v con al più `decimali` cifre decimali e almeno `minimi` (formato(1234.5, 1) = "1.234,5",
       formato(0.25, 2, 0) = "0,25", formato(3, 2, 0) = "3"); `vuoto` se v non è un numero finito (null, "", NaN).
   EUGENIO_NUMERI.raggruppa(testo)
       mette il punto ogni tre cifre nella parte intera di un numero già scritto senza raggruppamento ("-12345,6" →
       "-12.345,6").

   Intl.NumberFormat("it-IT") raggruppa da solo solo da 5 cifre (12.345 ma 1234): si chiede useGrouping: "always"; dove
   il browser non lo conosce (controllo fatto una volta sola) si formatta senza raggruppamento e si mette il punto a mano
   (lo stesso ripiego che c'era in carichi.js ed elettricita.js).

   Solo per il testo mostrato: mai nei file CSV/Excel/ODS (lì i numeri restano numeri), negli indirizzi, nei campi
   modificabili, e mai per date, anni, codici (ISTAT, CAP, catastali) e numeri di versione.

   Caricato nella testa di ogni pagina (parti/testa.html), quindi prima degli script delle pagine; funziona anche nei
   Web Worker (importScripts) e in node (require), per i moduli comuni provati con node. */
(function (radice) {
  "use strict";
  const SEMPRE = (() => {
    try { return new Intl.NumberFormat("it-IT", { useGrouping: "always" }).format(1234) === "1.234"; } catch (e) { return false; }
  })();
  const formati = new Map();

  // Segno decimale mescolato (31/12/2026): file messi insieme da mesi scritti in modi diversi, metà «17.91» e metà «17,415».
  // Scegliere un segno solo renderebbe gli altri valori mille volte più grandi. celle = testi del file, tutti e non un campione.
  // true = nessuna cella ha tutti e due i segni e ci sono decimali certi con il punto e con la virgola, oppure molti valori
  // col punto (o con la virgola) che come migliaia sarebbero di tutt'altra grandezza: allora ogni segno è un decimale.
  function mescolati(celle) {
    const punti = [], virgole = [];
    let certoP = false, certoV = false;
    for (const c of celle) {
      if (typeof c !== "string") continue;
      const p = c.includes("."), v = c.includes(",");
      if (!p && !v) continue;
      if (p && v) return false;
      const t = c.replace(/[\s\u00a0'"]/g, "").replace(",", ".");
      if (!/^[-+]?\d*\.\d+$/.test(t)) { if (/^-?[1-9]\d{0,2}([.,]\d{3}){2,}$/.test(t)) return false; continue; }
      const certo = !/^[-+]?[1-9]\d{0,2}\.\d{3}$/.test(t);
      if (p) { punti.push(Math.abs(+t)); certoP = certoP || certo; } else { virgole.push(Math.abs(+t)); certoV = certoV || certo; }
    }
    if (!punti.length || !virgole.length) return false;
    if (certoP && certoV) return true;
    if (Math.min(punti.length, virgole.length) < 20) return false;
    const med = (x) => x.sort((a, b) => a - b)[x.length >> 1], r = med(punti) / med(virgole);
    return r > 0.1 && r < 10;
  }
  // un numero di un file mescolato: il solo segno presente è quello decimale; testo non numerico → null
  function daMescolato(x) {
    const t = String(x === null || x === undefined ? "" : x).replace(/[\s\u00a0'"]/g, "").replace(",", ".");
    return /^[-+]?(\d+\.?\d*|\.\d+)(e[-+]?\d+)?$/i.test(t) ? Number(t) : null;
  }
  const AVVISO_MESCOLATI = "Il file mescola la virgola e il punto come segno decimale: li ho letti tutti e due come decimali. Controlla il totale.";

  function raggruppa(testo) {
    return String(testo).replace(/^(\D*)(\d+)/, (_, segno, intera) => segno + intera.replace(/\B(?=(\d{3})+$)/g, "."));
  }

  function formato(v, decimali = 0, minimi = decimali, vuoto = "–") {
    if (v === null || v === undefined || v === "" || typeof v === "boolean") return vuoto;
    const x = +v;
    if (!Number.isFinite(x)) return vuoto;
    const mx = Math.max(0, Math.min(20, decimali | 0)), mn = Math.max(0, Math.min(mx, minimi | 0));
    const chiave = `${mn}|${mx}`;
    let f = formati.get(chiave);
    if (!f) {
      f = new Intl.NumberFormat("it-IT", { useGrouping: SEMPRE ? "always" : false, minimumFractionDigits: mn, maximumFractionDigits: mx });
      formati.set(chiave, f);
    }
    const t = f.format(x);
    return SEMPRE ? t : raggruppa(t);
  }

  const N = { formato, raggruppa, mescolati, daMescolato, AVVISO_MESCOLATI, sempre: SEMPRE };
  radice.EUGENIO_NUMERI = N;
  if (typeof module === "object" && module.exports) module.exports = N;
})(typeof globalThis !== "undefined" ? globalThis : typeof self !== "undefined" ? self : this);
