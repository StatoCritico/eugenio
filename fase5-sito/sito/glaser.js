"use strict";
// Condensa dentro la parete col diagramma di Glaser, mese per mese: calcoli senza pagina (window.EUGENIO_GLASER, anche
// require in node). Gemello Python: fase14-trattamento-aria/aria/glaser.py. Ordine degli strati: dall'interno all'esterno.
//
//   temperatura lineare nella resistenza termica, pressione di vapore lineare in Sd = μ·d (strati con R > 0,25 suddivisi);
//   dove la retta supererebbe la saturazione si prende la tangente: la spezzata convessa più alta che sta sotto la
//   saturazione (inviluppo convesso inferiore dei punti di saturazione tra le due superfici). Ogni punto di contatto è un piano
//   di condensa: g = δ0·(pendenza dal lato interno − pendenza verso l'esterno). Dove c'è già acqua la pressione è quella di
//   saturazione finché l'acqua non è finita (il mese si divide nel momento in cui un piano si asciuga).
// d in m, λ W/(m·K), Sd m, pressioni Pa, quantità in g/m².
(function (radice) {
  const P = radice.EUGENIO_PSICRO || (typeof require === "function" ? require("./psicro.js") : null);
  const K = radice.EUGENIO_CONDENSA || (typeof require === "function" ? require("./condensa.js") : null);
  const DELTA0 = 2e-10, R_MAX = 0.25, M_MIN = 1e-9, G_MIN = 1e-14;     // kg/(m·s·Pa); m²K/W; kg/m²; kg/(m²·s)
  const GIORNI = [31, 28.25, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
  const fin = Number.isFinite;

  // strati: [{ d, lambda, mu, sd?, rho?, nome? }] → nodi con Sd, R e posizione (m) dall'interno
  function parete(strati, opz = {}) {
    const rsi = fin(opz.rsi) ? opz.rsi : 0.13, rse = fin(opz.rse) ? opz.rse : 0.04;
    if (!strati.length) throw new Error("serve almeno uno strato");
    const nodi = [{ s: 0, r: rsi, x: 0, strato: 0, interfaccia: true }], conti = [];
    let s = 0, r = rsi, x = 0;
    strati.forEach((q, j) => {
      const sd = fin(q.sd) && q.sd > 0 ? q.sd : q.mu * q.d, R = q.d / q.lambda;
      if (!(q.d > 0) || !(q.lambda > 0) || !(sd > 0)) throw new Error(`strato ${j + 1}: servono spessore, conducibilità e μ (o Sd) maggiori di zero`);
      const n = Math.max(1, Math.ceil(R / R_MAX - 1e-9));
      for (let k = 1; k <= n; k++) nodi.push({ s: s + sd * k / n, r: r + R * k / n, x: x + q.d * k / n, strato: j, interfaccia: k === n });
      s += sd; r += R; x += q.d; conti.push({ R, sd, d: q.d, rho: fin(q.rho) && q.rho > 0 ? q.rho : null });
    });
    return { nodi, strati: conti, rsi, rse, Rtot: r + rse, U: 1 / (r + rse), sd: s, spessore: x };
  }

  // spezzata delle pressioni: s[], ps[] (saturazione), pi, pe, bagnati[] (piani con acqua: p = saturazione)
  function pressioni(s, ps, pi, pe, bagnati) {
    const N = s.length - 1, y = Float64Array.from(ps), p = new Float64Array(N + 1), g = new Float64Array(N + 1);
    y[0] = Math.min(pi, ps[0]); y[N] = Math.min(pe, ps[N]);
    const tocca = [0];
    let da = 0;
    for (let f = 1; f <= N; f++) {
      if (f !== N && !(bagnati && bagnati[f])) continue;
      const pila = [da];                                                  // inviluppo convesso inferiore fra due punti fissi
      for (let i = da + 1; i <= f; i++) {
        while (pila.length > 1) {
          const a = pila[pila.length - 2], b = pila[pila.length - 1];
          if ((y[b] - y[a]) * (s[i] - s[a]) >= (y[i] - y[a]) * (s[b] - s[a])) pila.pop(); else break;
        }
        pila.push(i);
      }
      for (let k = 1; k < pila.length; k++) tocca.push(pila[k]);
      da = f;
    }
    for (let k = 1; k < tocca.length; k++) {
      const a = tocca[k - 1], b = tocca[k];
      for (let i = a; i <= b; i++) p[i] = y[a] + (y[b] - y[a]) * (s[i] - s[a]) / (s[b] - s[a]);
    }
    for (let k = 1; k < tocca.length - 1; k++) {
      const a = tocca[k - 1], b = tocca[k], c = tocca[k + 1];
      const q = DELTA0 * ((y[a] - y[b]) / (s[b] - s[a]) - (y[b] - y[c]) / (s[c] - s[b]));
      g[b] = Math.abs(q) < G_MIN ? 0 : q;
    }
    return { p, g, superficie: pi >= ps[0] };
  }

  function temperature(par, ti, te) { return par.nodi.map((n) => ti - (ti - te) * n.r / par.Rtot); }

  // un mese dato lo stato M (kg/m² per nodo): aggiorna M e restituisce profili e quantità
  function mese(par, c, M, secondi) {
    const s = par.nodi.map((n) => n.s), T = temperature(par, c.ti, c.te), ps = T.map(P.psat);
    let resta = secondi, primo = null, cond = 0, evap = 0;
    for (let giro = 0; giro < 200 && resta > 1e-6; giro++) {
      const q = pressioni(s, ps, c.pi, c.pe, M.map((v) => v > 0));
      if (!primo) primo = q;
      let dt = resta;
      for (let i = 0; i < M.length; i++) if (M[i] > 0 && q.g[i] < 0) dt = Math.min(dt, M[i] / -q.g[i]);
      for (let i = 0; i < M.length; i++) {
        if (!q.g[i]) continue;
        const dm = q.g[i] * dt;
        if (dm > 0) cond += dm; else evap -= dm;
        M[i] += dm; if (M[i] <= M_MIN) M[i] = 0;
      }
      resta -= dt;
    }
    return { T, psat: ps, p: Array.from(primo.p), g: Array.from(primo.g), superficie: primo.superficie, condensata: cond * 1000, evaporata: evap * 1000 };
  }

  // l'anno: mesi = 12 × { ti, pi, te, pe } da gennaio a dicembre
  function anno(par, mesi) {
    const N = par.nodi.length, asciutti = mesi.map((c, k) => mese(par, c, new Array(N).fill(0), GIORNI[k] * 86400));
    const forma = asciutti.map((q) => q.condensata > 0);
    let partenze = [];
    for (let k = 0; k < 12; k++) if (forma[k] && !forma[(k + 11) % 12]) partenze.push(k);
    if (!partenze.length) partenze = [9];
    let meglio = null;
    for (const k0 of partenze) {
      const M = new Array(N).fill(0), out = new Array(12), massimi = new Array(N).fill(0);
      for (let j = 0; j < 12; j++) {
        const k = (k0 + j) % 12, q = mese(par, mesi[k], M, GIORNI[k] * 86400);
        const acqua = M.map((v) => v * 1000), totale = acqua.reduce((a, b) => a + b, 0);
        acqua.forEach((v, i) => { if (v > massimi[i]) massimi[i] = v; });
        out[k] = { mese: k + 1, ...mesi[k], ...q, acqua, totale };
      }
      const residuo = out[(k0 + 11) % 12].totale, massimo = Math.max(...out.map((q) => q.totale));
      if (!meglio || residuo < meglio.residuo - 1e-6 || (Math.abs(residuo - meglio.residuo) <= 1e-6 && massimo > meglio.massimo)) meglio = { inizio: k0 + 1, mesi: out, massimi, residuo, massimo };
    }
    const r = meglio, som = (k) => r.mesi.reduce((a, q) => a + q[k], 0);
    r.condensata = som("condensata"); r.evaporata = som("evaporata");
    r.meseMassimo = r.massimo > 0 ? r.mesi.find((q) => q.totale === r.massimo).mese : null;
    r.piani = r.massimi.map((v, i) => ({ nodo: i, massimo: v, x: par.nodi[i].x, strato: par.nodi[i].strato, interfaccia: par.nodi[i].interfaccia })).filter((q) => q.massimo > 0);
    r.esito = !(r.condensata > 0) ? "nessuna" : r.residuo > 1e-3 ? "residua" : "asciuga";
    return r;
  }

  // condizioni interne dei 12 mesi dal clima: { modo, inverno, estate, mesiEstate, G, V, n } come condensa.js
  function condizioni(clima, o) {
    return clima.map((c) => { const d = K.interno(o, c.mese, c.t, c.pw); return { ti: d.ti, pi: d.pw, te: c.t, pe: c.pw }; });
  }

  // aumento di umidità in % della massa dello strato che ospita (o tocca) un piano, se la densità è nota
  function percentoMassa(par, piano) {
    const vicini = piano.interfaccia && piano.strato + 1 < par.strati.length ? [piano.strato, piano.strato + 1] : [piano.strato];
    return vicini.map((j) => ({ strato: j, percento: par.strati[j].rho ? piano.massimo / 1000 / (par.strati[j].rho * par.strati[j].d) * 100 : null }));
  }

  // materiali generici: valori tipici ORIENTATIVI, arrotondati, da sostituire con quelli del prodotto. [nome, λ, μ, ρ, spessore cm]
  const MATERIALI = [
    ["Intonaco interno (calce o gesso)", 0.7, 10, 1400, 1.5], ["Intonaco esterno (cemento e calce)", 0.9, 20, 1800, 2],
    ["Rasatura con finitura", 0.8, 60, 1700, 0.6], ["Mattoni pieni", 0.75, 10, 1700, 30], ["Mattoni forati", 0.4, 8, 800, 25],
    ["Blocchi alleggeriti", 0.2, 10, 800, 30], ["Calcestruzzo armato", 2.2, 100, 2400, 20], ["Pietra compatta", 2.3, 100, 2500, 40],
    ["Polistirene espanso (EPS)", 0.036, 40, 18, 12], ["Polistirene estruso (XPS)", 0.035, 120, 33, 10], ["Lana minerale", 0.036, 1.2, 50, 8],
    ["Fibra di legno", 0.042, 5, 160, 12], ["Poliuretano", 0.025, 60, 35, 8], ["Calcio silicato", 0.065, 5, 250, 5],
    ["Lastra di cartongesso", 0.22, 9, 750, 1.25], ["Legno di conifera", 0.13, 50, 450, 2.5], ["Pannello OSB", 0.13, 150, 620, 1.8],
    ["Aria ferma (intercapedine 5 cm)", 0.28, 1, null, 5], ["Freno al vapore (Sd 5 m)", 0.3, null, null, 0.03, 5],
    ["Barriera al vapore (Sd 100 m)", 0.3, null, null, 0.03, 100], ["Piastrelle di ceramica", 1.2, 200, 2200, 1],
  ].map(([nome, lambda, mu, rho, cm, sd]) => ({ nome, lambda, mu, rho, cm, sd: sd || null }));

  // pareti d'esempio: [materiale, spessore cm] dall'interno all'esterno
  const ESEMPI = {
    muratura: { nome: "Muratura non isolata", strati: [[0], [3], [1]] },
    cappotto: { nome: "Muratura con cappotto", strati: [[0], [3], [8], [2]] },
    interno: { nome: "Isolamento interno senza freno al vapore", strati: [[14], [10], [3], [1]] },
    interno_freno: { nome: "Isolamento interno con freno al vapore", strati: [[14], [18], [10], [3], [1]] },
  };
  const daMateriale = (i, cm) => { const m = MATERIALI[i]; return { nome: m.nome, d: (cm || m.cm) / 100, lambda: m.lambda, mu: m.mu, sd: m.sd, rho: m.rho }; };
  const esempio = (k) => ESEMPI[k].strati.map(([i, cm]) => daMateriale(i, cm));

  const API = { DELTA0, GIORNI, MATERIALI, ESEMPI, parete, pressioni, temperature, mese, anno, condizioni, percentoMassa, daMateriale, esempio };
  radice.EUGENIO_GLASER = API;
  if (typeof module !== "undefined" && module.exports) module.exports = API;
})(typeof self !== "undefined" ? self : globalThis);
