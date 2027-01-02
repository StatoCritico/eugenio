"use strict";
// Pompe di calore › Falda e geotermia, calcoli 48–52 (regole in formule_pdc/CONTRATTO.md; formule in formule_pdc/geotermia.md).
(function (radice) {
  const nodo = typeof require === "function" && typeof document === "undefined";
  const B = nodo ? require("./pdc_base.js") : radice.EUGENIO_PDC_BASE, { N, S, C, R, fmt } = nodo ? require("./pdc_pagina.js") : radice.EUGENIO_PDC_PAGINA;
  const fin = Number.isFinite, MESI = ["gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"], ANNO = 365.25, GRADIENTE = 0.03;   // gradiente geotermico medio [K/m]
  const dataDi = (g) => { let x = Math.round(((g % 365) + 365) % 365) % 365; const l = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]; let m = 0; while (x >= l[m]) x -= l[m++]; return `${x + 1} ${MESI[m]}`; };
  const DS = 2;                                       // evaporazione e condensazione: gradi oltre l'acqua che esce dallo scambiatore [K], ipotesi
  // macchine ad acqua: resa legata alla temperatura dell'acqua in uscita. Targa: caldo 10/7 → 30/35; freddo 30/35 → 12/7
  const macchinaCaldo = (cop) => B.pompa({ cop, ts: 7, tw: 35, fonte: "acqua", saltoEvap: DS }), macchinaFreddo = (eer) => B.frigo({ eer, tw: 7, ts: 35, fonte: "acqua", saltoCond: DS, tetto: 9 });
  const AGO = (o) => ({ picco: o.picco, tProgetto: o.tp, tZero: o.tz, mesi: o.mesi });

  // ------------------------------------------------------------------ 48. acqua di falda o di superficie
  // un punto: pt [kW resi], cop o eer di macchina, salto [K], metri, rend, aus [kW], k = acqua pompata / acqua usata
  function puntoFalda(o) { const ps = o.pt * (o.freddo ? 1 + 1 / o.cop : 1 - 1 / o.cop), v = B.portata(ps, o.salto), pp = B.pompaKW(v * (o.k || 1), o.metri, o.rend), el = o.pt / o.cop; return { sorgente: ps, m3h: v, pompa: pp, el, sistema: o.pt / (el + pp + (o.aus || 0)) }; }
  const limiteScarico = (salto, limite) => (limite !== null && limite < salto ? salto / limite : 1);
  const saltoFiume = (vs, dt, vf) => vs * dt / (vs + vf);
  const tSorgente = (o, mese) => (o.estate === undefined || o.estate === null ? o.inverno : (o.inverno + o.estate) / 2 - (o.estate - o.inverno) / 2 * Math.cos(2 * Math.PI * (mese - 2) / 12));

  const CARICHI = (pc, pf) => [
    { titolo: "Calore e fresco da dare", nota: "Il carico cresce in linea retta con la temperatura esterna del tuo comune. Se non serve il fresco, scrivi 0.",
      campi: [N("picco", "Riscaldamento con il freddo di progetto [kW]", pc, 0.5, 20000, 1), N("t_progetto", "T esterna di progetto, inverno [°C]", -5, -30, 10, 1), N("t_zero", "Sopra questa T non serve calore [°C]", 16, 5, 25, 1), S("mesi", "Riscaldamento acceso", [["ott-apr", "da ottobre ad aprile"], ["nov-mar", "da novembre a marzo"], ["tutto", "tutto l'anno"]], "ott-apr"), N("picco_f", "Raffrescamento con il caldo di progetto [kW]", pf, 0, 20000, 1), N("t_progetto_f", "T esterna di progetto, estate [°C]", 34, 25, 45, 1), N("t_zero_f", "Sotto questa T non serve fresco [°C]", 24, 15, 30, 1)] }];
  const erroreCarichi = (v) => (v.t_zero <= v.t_progetto + 2 ? "La temperatura senza riscaldamento deve superare di almeno 2 °C quella di progetto." : v.picco_f > 0 && v.t_progetto_f <= v.t_zero_f + 2 ? "La temperatura estiva di progetto deve superare di almeno 2 °C quella senza raffrescamento." : v.picco_f > 0 && v.t_zero_f < v.t_zero ? "Il raffrescamento non può cominciare sotto la temperatura a cui finisce il riscaldamento." : null);
  const fino = (q, max) => { for (let i = 0; i < q.length; i++) if (q[i] > max) q[i] = max; return q; };   // oltre la T di progetto la macchina dà al massimo il picco
  const carichi = (v, x) => ({ qc: fino(B.carico(x.serie.t, x.ore, AGO({ picco: v.picco, tp: v.t_progetto, tz: v.t_zero, mesi: B.STAGIONI[v.mesi] })), v.picco), qf: v.picco_f > 0 ? fino(B.carico(x.serie.t, x.ore, AGO({ picco: v.picco_f, tp: v.t_progetto_f, tz: v.t_zero_f })), v.picco_f) : new Float64Array(x.serie.t.length) });

  const falda = {
    n: 48, id: "falda", titolo: "Acqua di falda, pompa compresa", clima: true,
    domanda: "Quanta acqua serve a una pompa di calore ad acqua di falda, quanto consuma la pompa del pozzo e se alla fine conviene rispetto all'aria.",
    gruppi: [...CARICHI(100, 60),
      { titolo: "Acqua", nota: "Temperatura e livello dell'acqua vanno chiesti al geologo o misurati.", campi: [S("sorgente", "Da dove viene", [["falda", "Pozzo in falda"], ["superficie", "Mare, lago o fiume"]], "falda"), N("t_falda", "T dell'acqua di falda [°C]", 14, 4, 30, 1, { se: (v) => v.sorgente === "falda" }), N("t_inv", "T dell'acqua a febbraio [°C]", 10, 2, 25, 1, { se: (v) => v.sorgente === "superficie" }), N("t_est", "T dell'acqua ad agosto [°C]", 25, 5, 32, 1, { se: (v) => v.sorgente === "superficie" }), N("salto", "Salto sull'acqua [°C]", 4, 1, 12, 1), N("scarto", "Gradi persi nello scambiatore intermedio [°C]", 2, 0, 10, 1, { aiuto: "0 se l'acqua entra nella macchina." })] },
      { titolo: "Pompa del pozzo", campi: [N("dislivello", "Dislivello da vincere [m]", 30, 0, 400, 0), N("perdite", "Perdite di carico a piena portata [m]", 10, 0, 100, 0), N("rend", "Rendimento della pompa, motore compreso [%]", 50, 10, 85, 0), S("giri", "Regolazione", [["variabile", "Portata variabile"], ["fissa", "Portata fissa"]], "variabile"), N("aus", "Altri ausiliari [kW]", 0.3, 0, 500, 2)] },
      { titolo: "Scarico", campi: [N("limite", "Variazione di temperatura ammessa [°C]", null, 0.2, 15, 1, { facoltativo: true, aiuto: "È scritta nell'autorizzazione." }), N("fiume", "Portata del corso d'acqua [m³/h]", null, 1, 1e7, 0, { facoltativo: true, aiuto: "Solo se scarichi in un corso d'acqua." }), N("tariffa", "Costo dell'acqua scaricata [€/m³]", null, 0, 10, 3, { facoltativo: true })] },
      { titolo: "Macchine", campi: [N("cop", "COP di targa, acqua 10/7 e 30/35", 5.2, 2, 9, 2), N("eer", "EER di targa, acqua 30/35 e 12/7", 4.8, 2, 9, 2), N("mandata", "Acqua con il freddo di progetto [°C]", 45, 25, 65, 0), N("fredda", "Acqua fredda d'estate [°C]", 7, 5, 20, 0), N("cop_aria", "Confronto: COP della macchina ad aria a 7/35", 4.2, 1.5, 8, 2), N("eer_aria", "Confronto: EER ad aria a 35/7", 3.1, 1.5, 7, 2)] },
      { titolo: "Costi", campi: [N("prezzo", "Prezzo elettricità [€/kWh]", null, 0.01, 2, 3, { facoltativo: true }), N("pulizie", "Pulizie dello scambiatore all'anno", 0, 0, 365, 0), N("costo_pulizia", "Costo di una pulizia [€]", null, 0, 100000, 0, { facoltativo: true })] },
    ],
    calcola(v, x) {
      const e = erroreCarichi(v); if (e) return { errore: e };
      const { t, ur, p } = x.serie, { qc, qf } = carichi(v, x), mc = macchinaCaldo(v.cop), mf = macchinaFreddo(v.eer), sor = v.sorgente === "falda" ? { inverno: v.t_falda } : { inverno: v.t_inv, estate: v.t_est }, ts = MESI.map((_, k) => tSorgente(sor, k + 1)), k = limiteScarico(v.salto, v.limite);
      const acqua = (te) => B.curvaAcqua(te, { mandata: v.mandata, tProgetto: v.t_progetto }), a = x.anni, n = t.length, ps = new Float32Array(n), mese = MESI.map(() => ({ q: 0, m: 0, v: 0 })); let Qc = 0, Qf = 0, Em = 0, Emc = 0, vmax = 0, fredde = 0, ore = 0, Eaf = 0;
      const ma = B.frigo({ eer: v.eer_aria, tw: 7, ts: 35, fonte: "aria" });
      for (let i = 0; i < n; i++) {
        const q = qc[i], f = qf[i]; if (!(q > 0) && !(f > 0)) continue; const m = x.ore.mese[i] - 1, T = ts[m]; let s = 0, el = 0; ore++;
        if (q > 0) { const out = T - v.scarto - v.salto, c = mc.cop(out, acqua(t[i])); el += q / c; Emc += q / c; s += q * (1 - 1 / c); Qc += q; if (out < 3) fredde++; }
        if (f > 0) { const c = mf.eer(T + v.scarto + v.salto, v.fredda); el += f / c; s += f * (1 + 1 / c); Qf += f; Eaf += f / ma.eer(t[i], v.fredda); }
        Em += el; ps[i] = s; mese[m].q += q + f; mese[m].m += el; if (s > vmax) vmax = s;
      }
      if (!(vmax > 0)) return { errore: "In questo comune, con questi dati, non serve mai né calore né fresco." };
      const Vp = B.portata(vmax, v.salto), H = v.dislivello + v.perdite, rend = v.rend / 100; let Ep = 0, m3 = 0;
      for (let i = 0; i < n; i++) { if (!(ps[i] > 0)) continue; const r = v.giri === "fissa" ? 1 : Math.max(0.2, ps[i] / vmax), V = Vp * k * r, kw = B.pompaKW(V, v.dislivello + v.perdite * r * r, rend), m = x.ore.mese[i] - 1; Ep += kw; m3 += V; mese[m].v += V; mese[m].p = (mese[m].p || 0) + kw; }
      const Ea = v.aus * ore, aria = B.simulaPdc({ t, ur, p, q: qc, kw: 2 * v.picco, cop: v.cop_aria, acqua, twMax: v.mandata }), Earia = aria.elettrica + aria.integrazione + Eaf, Etot = Em + Ep + Ea, utile = Qc + Qf, hMax = Ep > 0 ? H * (Earia - Em - Ea) / Ep : null;
      const avvisi = [], out = Math.min(...ts) - v.scarto - v.salto, kwp = B.pompaKW(Vp * k, H, rend), tab = [["Energia resa [kWh/anno]", utile / a, utile / a], ["Elettricità della macchina [kWh/anno]", Em / a, Earia / a], ["Pompa del pozzo e ausiliari [kWh/anno]", (Ep + Ea) / a, 0], ["Elettricità totale [kWh/anno]", Etot / a, Earia / a], ["Resa media della macchina", utile / Em, utile / Earia], ["Resa media con tutte le pompe", utile / Etot, utile / Earia]];
      if (v.prezzo !== null) tab.push(["Elettricità [€/anno]", Etot / a * v.prezzo, Earia / a * v.prezzo]); const pul = v.costo_pulizia !== null ? v.pulizie * v.costo_pulizia : null; if (pul !== null) tab.push(["Pulizie [€/anno]", pul, 0]); if (v.tariffa !== null) tab.push(["Acqua scaricata [€/anno]", m3 / a * v.tariffa, 0]);
      if (out < 3 && Qc > 0) avvisi.push({ testo: `L'acqua uscirebbe dalla macchina a ${fmt(out, 1)} °C: sotto i 3 °C c'è rischio di gelo nell'evaporatore (${fmt(fredde / a)} ore l'anno). Riduci il salto o i gradi persi nello scambiatore.`, grave: true });
      if (k > 1) avvisi.push({ testo: `Il limite allo scarico di ${fmt(v.limite, 1)} °C è più stretto del salto: bisogna pompare ${fmt(k, 1)} volte l'acqua che serve alla macchina e miscelarla prima di scaricare.`, grave: k > 2 });
      if (Etot > Earia) avvisi.push({ testo: "Con questi dati la macchina ad acqua, pompe comprese, consuma più di quella ad aria.", grave: true });
      if (v.giri === "fissa") avvisi.push({ testo: "Con la portata fissa la pompa lavora a pieno anche quando la macchina rende poco: prova la portata variabile." });
      if (v.fiume !== null) { const d = saltoFiume(Vp * k, v.salto / k, v.fiume); avvisi.push({ testo: `Nel corso d'acqua, a valle dello scarico e dopo il mescolamento, la temperatura cambia al massimo di ${fmt(d, 2)} °C.` }); }
      if (v.prezzo !== null && v.costo_pulizia) { const np = (Earia - Etot) / a * v.prezzo - (v.tariffa !== null ? m3 / a * v.tariffa : 0); avvisi.push({ testo: np > 0 ? `Il risparmio rispetto all'aria paga al massimo ${fmt(Math.floor(np / v.costo_pulizia))} pulizie l'anno.` : "Il risparmio rispetto all'aria non paga nemmeno una pulizia all'anno." }); }
      if (v.sorgente === "falda" && v.picco_f > 0 && v.t_falda + v.scarto <= 15) avvisi.push({ testo: "D'estate un'acqua così fredda può raffrescare anche da sola, con la macchina spenta: qui non è contato." });
      avvisi.push({ testo: "Prelievo e scarico chiedono permessi: vedi «Sonde e pozzi: quali permessi»." });
      const prof = [10, 20, 30, 40, 60, 80, 100, 130, 160, 200];
      return {
        frase: `A ${x.comune} servono fino a ${fmt(Vp * k, 1)} m³/h d'acqua. Ogni kWh elettrico ne dà ${fmt(utile / Etot, 2)} con tutte le pompe (${fmt(utile / Em, 2)} la sola macchina), contro ${fmt(utile / Earia, 2)} della macchina ad aria.`,
        cifre: [{ v: Vp * k, dec: 1, u: "m³/h", et: "portata massima" }, { v: m3 / a, u: "m³/anno", et: "acqua pompata" }, { v: kwp, dec: 1, u: "kW", et: "pompa del pozzo" }, { v: Ep / a, u: "kWh/anno", et: "consumati dalla pompa", nota: `${fmt(100 * Ep / Etot)} % del totale` }, { v: (Earia - Etot) / a, u: "kWh/anno", et: "risparmiati rispetto all'aria" }, { v: hMax === null ? "—" : hMax > 400 ? "oltre 400" : Math.max(0, hMax), u: "m", et: "di prevalenza oltre cui il vantaggio sparisce" }],
        avvisi,
        grafici: [{ titolo: "Elettricità mese per mese", tipo: "barre", x: MESI, serie: [{ nome: "macchina", y: mese.map((m) => m.m / a), colore: 2 }, { nome: "pompa del pozzo", y: mese.map((m) => (m.p || 0) / a), colore: 1 }], assey: "kWh/mese" },
          { titolo: "Resa totale e prevalenza della pompa", tipo: "linee", x: prof, serie: [{ nome: "acqua, pompe comprese", y: prof.map((h) => utile / (Em + Ea + (H > 0 ? Ep * h / H : 0))) }, { nome: "aria", y: prof.map(() => utile / Earia), tratto: "6 4" }], assex: "prevalenza totale [m]", assey: "kWh resi per kWh elettrico", nota: "A parità di portata e con dislivello e perdite nella stessa proporzione." }],
        tabelle: [{ titolo: "Acqua contro aria", testa: ["Grandezza", "Acqua", "Aria"], righe: tab.map((r) => [r[0], ...r.slice(1).map((y) => (r[0].startsWith("Resa") ? fmt(y, 2) : fmt(y)))]), nota: "La macchina ad aria ha la stessa curva dell'acqua, gli sbrinamenti compresi e nessuna resistenza." },
          { titolo: "Acqua mese per mese", testa: ["Mese", "T dell'acqua [°C]", "Acqua pompata [m³]", "Pompa [kWh]"], dec: [null, 1, 0, 0], righe: mese.map((m, i) => [MESI[i], ts[i], m.v / a, (m.p || 0) / a]) }],
      };
    },
    metodo: ["Il riscaldamento conta solo nei mesi scelti, il raffrescamento tutto l'anno. Calore preso dall'acqua = calore reso · (1 − 1/COP); d'estate calore ceduto = fresco reso · (1 + 1/EER). Portata [m³/h] = calore scambiato / (1,163 · salto).",
      "Pompa [kW] = m³/h · metri / (367 · rendimento). Con portata variabile le perdite di carico calano con il quadrato della portata, il dislivello no; la portata non scende sotto il 20 % della massima.",
      "COP ed EER ora per ora seguono il ciclo di Carnot tarato sulla targa, con la temperatura dell'acqua in uscita dallo scambiatore della macchina: T dell'acqua ∓ gradi persi ∓ salto.",
      "Limite allo scarico: acqua da pompare = acqua della macchina · salto / limite. Corso d'acqua: variazione = portata scaricata · variazione allo scarico / (portata scaricata + portata del corso d'acqua).",
      "Mare, lago o fiume: temperatura mensile a onda, minima a febbraio e massima ad agosto."],
    limiti: ["Le rese delle due macchine, ad acqua e ad aria, sono a pieno carico: accensioni e spegnimenti non sono contati.", "L'abbassamento dell'acqua nel pozzo durante il pompaggio va aggiunto al dislivello.", "Se l'acqua resa torna al pozzo di prelievo la temperatura cambia negli anni: serve lo studio del geologo."],
    fonti: [["Bilancio di energia, lavoro di una pompa e ciclo di Carnot", null]],
  };

  // ------------------------------------------------------------------ 49. campo sonde
  // integrale esponenziale E1(x), x > 0: serie fino a 1, poi frazione continua (Lentz)
  function e1(x) {
    if (!(x > 0)) return Infinity; if (x > 700) return 0;
    if (x <= 1) { let s = -0.5772156649015329 - Math.log(x), t = 1; for (let k = 1; k < 40; k++) { t *= -x / k; const d = -t / k; s += d; if (Math.abs(d) < 1e-17) break; } return s; }
    let b = x + 1, c = 1e300, d = 1 / b, h = d; for (let i = 1; i < 200; i++) { const a = -i * i; b += 2; d = 1 / (a * d + b); c = b + a / c; const k = c * d; h *= k; if (Math.abs(k - 1) < 1e-15) break; } return h * Math.exp(-x);
  }
  // funzione degli errori: serie fino a 2,5, poi frazione continua di erfc
  function erf(x) {
    if (x < 0) return -erf(-x); if (x > 6) return 1;
    if (x <= 2.5) { let s = x, t = x; for (let k = 1; k < 80; k++) { t *= -x * x / k; const d = t / (2 * k + 1); s += d; if (Math.abs(d) < 1e-17) break; } return 2 / Math.sqrt(Math.PI) * s; }
    let f = 0; for (let k = 60; k > 0; k--) f = k / 2 / (x + f); return 1 - Math.exp(-x * x) / Math.sqrt(Math.PI) / (x + f);
  }
  const ierf = (x) => x * erf(x) - (1 - Math.exp(-x * x)) / Math.sqrt(Math.PI);
  // sorgente lineare finita, superficie a temperatura costante: risposta media sulla profondità h a distanza r [m], t [s], a [m²/s]; con h → ∞ è E1(r²/4at)
  function rispostaSonda(t, r, h, a) {
    const s0 = 1 / Math.sqrt(4 * a * t), fine = Math.log(6 / (r * s0)); if (!(fine > 0)) return 0;
    const n = 2 * Math.ceil(fine * 5) + 4, du = fine / n, f = (u) => { const s = s0 * Math.exp(u), y = h * s; return Math.exp(-r * r * s * s) * (4 * ierf(y) - ierf(2 * y)) / y; };
    let z = f(0) + f(fine); for (let i = 1; i < n; i++) z += f(i * du) * (i % 2 ? 4 : 2); return z * du / 3;
  }
  // campo di n sonde a distanza b: coppie di uguale distanza { r, quante } esclusa la sonda stessa
  function distanze(n, b, forma) {
    const col = forma === "fila" ? n : Math.ceil(Math.sqrt(n) - 1e-9), m = new Map();
    for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) { const dx = Math.abs(i % col - j % col), dy = Math.abs(Math.floor(i / col) - Math.floor(j / col)), k = dx * dx + dy * dy; m.set(k, (m.get(k) || 0) + 2); }
    return [...m].map(([k, q]) => ({ r: b * Math.sqrt(k), quante: q / n }));
  }
  const MESE_S = 730 * 3600;
  // resistenze del terreno [m·K/W] ai mesi 1…nMesi: sonda sola e vicine, per sovrapposizione
  function resistenze(o, n, nMesi) {
    const d = distanze(n, o.b, o.forma), nodi = [], k4 = 4 * Math.PI * o.lambda; for (let i = 0; i < 26; i++) nodi.push(Math.exp(Math.log(nMesi) * i / 25));
    const y = nodi.map((m) => { const t = m * MESE_S; return (rispostaSonda(t, o.r, o.h, o.a) + d.reduce((s, x) => s + x.quante * rispostaSonda(t, x.r, o.h, o.a), 0)) / k4; }), R = new Float64Array(nMesi + 1);
    let j = 0; for (let m = 1; m <= nMesi; m++) { while (j < 24 && nodi[j + 1] < m) j++; const q = Math.log(m / nodi[j]) / Math.log(nodi[j + 1] / nodi[j]); R[m] = y[j] + (y[j + 1] - y[j]) * q; } return R;
  }
  // carico = 12 mesi: { media [kW presi dal terreno, negativi se ceduti], caldo, freddo [kW di punta scambiati, ≥ 0] }
  // o = { t0, h, r, rb, lambda, a, b, forma, anni, orePunta }. → temperatura media del fluido, minima e massima per anno
  function campoSonde(o, carico, n) {
    const nm = o.anni * 12, R = resistenze(o, n, nm), m = n * o.h / 1000, r6 = rispostaSonda(o.orePunta * 3600, o.r, o.h, o.a) / (4 * Math.PI * o.lambda), anni = [];   // m = km di sonda: kW/km = W/m
    for (let j = 0; j < nm; j++) {
      let tb = o.t0; for (let k = 0; k <= j; k++) tb -= carico[(j - k) % 12].media / m * (R[k + 1] - R[k]);
      const c = carico[j % 12], y = Math.floor(j / 12); if (!anni[y]) anni[y] = { min: Infinity, max: -Infinity, parete: 0 };
      if (c.caldo > 0) anni[y].min = Math.min(anni[y].min, tb - (c.caldo - c.media) / m * r6 - c.caldo / m * o.rb);
      if (c.freddo > 0) anni[y].max = Math.max(anni[y].max, tb + (c.freddo + c.media) / m * r6 + c.freddo / m * o.rb);
      anni[y].parete += tb / 12;
    }
    return { anni, min: anni.reduce((s, y) => Math.min(s, y.min), Infinity), max: anni.reduce((s, y) => Math.max(s, y.max), -Infinity), metri: n * o.h };
  }
  function sondeNecessarie(o, carico, tmin, tmax, nMax = 150) {
    const ok = (n) => { const c = campoSonde(o, carico, n); return c.min >= tmin && c.max <= tmax; }; let a = 0, b = 1; while (b < nMax && !ok(b)) { a = b; b = Math.min(nMax, b * 2); } if (b === nMax && !ok(b)) return null;
    while (b - a > 1) { const m = (a + b) >> 1; if (ok(m)) b = m; else a = m; } return b;
  }
  // controllo a mano: tre impulsi (10 anni, 1 mese, 6 ore) con la sorgente infinita, sonde senza vicine. qa, qm, qh in W; metri
  function treImpulsi(o) { const G = (s) => e1(o.r * o.r / (4 * o.a * s)) / (4 * Math.PI * o.lambda), h6 = 6 * 3600, r6 = G(h6), rm = G(MESE_S + h6) - r6, ra = G(10 * 12 * MESE_S + MESE_S + h6) - G(MESE_S + h6); return { r6, rm, ra, metri: (o.qa * ra + o.qm * rm + o.qh * (r6 + o.rb)) / (o.t0 - o.tf) }; }

  const sonde = {
    n: 49, id: "sonde", titolo: "Campo sonde: metri e deriva negli anni", clima: true,
    domanda: "Quanti metri di sonde verticali servono e di quanto si raffredda il terreno negli anni. È una prima stima, non un progetto.",
    gruppi: [...CARICHI(12, 6),
      { titolo: "Macchina", campi: [N("cop", "COP medio d'inverno", 4.2, 2, 8, 2), N("eer", "EER medio d'estate", 5, 2, 12, 2), N("t_min", "Fluido più freddo ammesso, media [°C]", 1, -8, 12, 1, { aiuto: "Media fra andata e ritorno dalle sonde." }), N("t_max", "Fluido più caldo ammesso, media [°C]", 30, 18, 45, 1)] },
      { titolo: "Sonde", campi: [N("h", "Profondità di una sonda [m]", 100, 20, 300, 0), N("fori", "Numero di sonde", null, 1, 150, 0, { facoltativo: true, aiuto: "Vuoto: il minimo che basta." }), N("b", "Distanza fra le sonde [m]", 7, 3, 30, 1), S("forma", "Disposizione", [["griglia", "A griglia"], ["fila", "In fila"]], "griglia"), N("diametro", "Diametro del foro [mm]", 150, 80, 300, 0), N("rb", "Resistenza del foro [m·K/W]", 0.1, 0.03, 0.3, 3)] },
      { titolo: "Terreno", nota: "I valori veri vengono dalla prova di risposta termica o dal geologo. Conducibilità: circa 1 per argille asciutte, 1,5–2,5 per ghiaie e sabbie in falda, 2–4 per rocce.", campi: [N("lambda", "Conducibilità [W/mK]", 1.8, 0.4, 5, 2), N("cap", "Capacità termica [MJ/m³K]", 2.3, 1, 4, 2), N("t0", "T del terreno indisturbato [°C]", null, 2, 30, 1, { facoltativo: true, aiuto: "Vuoto: media dell'aria più 3 °C ogni 100 m." }), N("anni_conto", "Anni da simulare", 25, 2, 30, 0)] },
    ],
    calcola(v, x) {
      const e = erroreCarichi(v); if (e) return { errore: e };
      const { qc, qf } = carichi(v, x), a = x.anni, kc = 1 - 1 / v.cop, kf = 1 + 1 / v.eer, mesi = MESI.map(() => ({ c: 0, f: 0, caldo: 0, freddo: 0 })); let ta = 0, nt = 0;
      for (let i = 0; i < qc.length; i++) { const m = mesi[x.ore.mese[i] - 1], c = qc[i], f = qf[i]; m.c += c; m.f += f; if (c * kc > m.caldo) m.caldo = c * kc; if (f * kf > m.freddo) m.freddo = f * kf; if (fin(x.serie.t[i])) { ta += x.serie.t[i]; nt++; } }
      const carico = mesi.map((m) => ({ media: (m.c * kc - m.f * kf) / a / 730, caldo: m.caldo, freddo: m.freddo })), preso = mesi.reduce((s, m) => s + m.c, 0) * kc / a, ceduto = mesi.reduce((s, m) => s + m.f, 0) * kf / a;
      if (!(preso + ceduto > 0)) return { errore: "In questo comune, con questi dati, non serve mai né calore né fresco." };
      const t0 = v.t0 !== null ? v.t0 : ta / nt + GRADIENTE * v.h / 2, o = { t0, h: v.h, r: v.diametro / 2000, rb: v.rb, lambda: v.lambda, a: v.lambda / (v.cap * 1e6), b: v.b, forma: v.forma, anni: Math.round(v.anni_conto), orePunta: 6 };
      if (t0 <= v.t_min + 1) return { errore: `Il terreno è a ${fmt(t0, 1)} °C: il fluido più freddo ammesso deve stare almeno 1 °C sotto.` }; if (ceduto > 0 && t0 >= v.t_max - 1) return { errore: `Il terreno è a ${fmt(t0, 1)} °C: il fluido più caldo ammesso deve stare almeno 1 °C sopra.` };
      const serve = sondeNecessarie(o, carico, v.t_min, v.t_max), n = v.fori !== null ? Math.round(v.fori) : serve;
      if (!n) return { errore: "Non bastano 150 sonde: aumenta la profondità o la distanza, oppure dividi il campo. Per impianti così grandi serve un progetto specifico." };
      const r = campoSonde(o, carico, n), solo = carico.map((c, i) => ({ media: mesi[i].c * kc / a / 730, caldo: c.caldo, freddo: 0 })), rs = preso > 0 ? campoSonde(o, solo, n) : null, serveSolo = preso > 0 ? sondeNecessarie(o, solo, v.t_min, v.t_max) : null, L = r.metri, punta = Math.max(...carico.map((c) => c.caldo)), puntaF = Math.max(...carico.map((c) => c.freddo)), deriva = r.anni[r.anni.length - 1].parete - r.anni[0].parete, sbil = 100 * (preso - ceduto) / Math.max(preso, ceduto), avvisi = [];
      const fuori = v.fori !== null && (r.min < v.t_min || r.max > v.t_max), g = (t) => (fin(t) ? t : null), ult = r.anni[r.anni.length - 1], anniT = r.anni.map((_, i) => i).filter((i) => i === 0 || i === 1 || (i + 1) % 5 === 0 || i === r.anni.length - 1);
      if (fuori) avvisi.push({ testo: `${n === 1 ? "La sonda scritta non basta" : `Le ${fmt(n)} sonde scritte non bastano`}: il fluido esce dai limiti.${serve ? ` Ne servono ${fmt(serve)}.` : ""}`, grave: true });
      if (r.min < 0) avvisi.push({ testo: "Il fluido scende sotto 0 °C: serve antigelo, e il terreno intorno alle sonde può gelare.", grave: true });
      if (Math.abs(deriva) > 2) avvisi.push({ testo: `Fra il primo anno e il ${fmt(o.anni)}° il terreno intorno alle sonde ${deriva < 0 ? "si raffredda" : "si scalda"} di ${fmt(Math.abs(deriva), 1)} °C: ${deriva < 0 ? "ricaricalo d'estate, allontana le sonde o aumenta i metri" : "riduci il calore ceduto d'estate o allontana le sonde"}.`, grave: true });
      if (v.picco >= 50 || v.picco_f >= 50) avvisi.push({ testo: "Da 50 kW in su il decreto del 2 aprile 2026 (art. 4) chiede la prova di risposta termica o una campagna di indagini sul terreno." });
      if (v.h > 80) avvisi.push({ testo: "Oltre gli 80 m di profondità le sonde non sono più in attività libera: vedi «Sonde e pozzi: quali permessi»." });
      if (ceduto > 0 && t0 > 17) avvisi.push({ testo: "Con il terreno sopra i 17 °C il raffrescamento gratuito, a macchina spenta, rende poco." });
      const qh = punta * 1000, tre = preso > 0 ? treImpulsi({ ...o, qa: (preso - ceduto) / 8760 * 1000, qm: Math.max(...carico.map((c) => c.media)) * 1000, qh, tf: v.t_min }) : null, nb = [3, 5, 7, 10, 15];
      return {
        frase: `${v.fori === null ? `Per ${fmt(v.picco, 1)} kW servono circa ${fmt(L)} metri: ${fmt(n)} ${n === 1 ? "sonda" : "sonde"} da ${fmt(v.h)} m` : `${n === 1 ? "La sonda scritta" : `Le ${fmt(n)} sonde scritte`} (${fmt(L)} metri) ${fuori ? `non ${n === 1 ? "basta" : "bastano"}` : n === 1 ? "basta" : "bastano"} per ${fmt(v.picco, 1)} kW${serve && serve !== n ? `: ${fuori ? (serve === 1 ? "ne serve" : "ne servono") : serve === 1 ? "ne basterebbe" : "ne basterebbero"} ${fmt(serve)} da ${fmt(v.h)} m` : ""}`}. Fra il primo anno e il ${fmt(o.anni)}° il terreno intorno alle sonde ${Math.abs(deriva) < 0.05 ? "non cambia temperatura" : `${deriva < 0 ? "si raffredda" : "si scalda"} di ${fmt(Math.abs(deriva), 1)} °C`}.`,
        cifre: [{ v: L, u: "m", et: "di sonde in tutto", nota: `${fmt(n)} × ${fmt(v.h)} m` }, { v: punta > 0 ? punta * 1000 / L : puntaF * 1000 / L, u: "W/m", et: `${punta > 0 ? "presi dal" : "ceduti al"} terreno alla punta` }, { v: punta > 0 ? r.min : "—", dec: 1, u: "°C", et: "fluido più freddo in tutti gli anni" }, { v: puntaF > 0 ? r.max : "—", dec: 1, u: "°C", et: "fluido più caldo in tutti gli anni" }, { v: preso - ceduto, u: "kWh/anno", et: "presi dal terreno più di quelli resi", nota: `squilibrio ${fmt(sbil)} %` }, { v: t0, dec: 1, u: "°C", et: "terreno indisturbato" }],
        avvisi,
        grafici: [{ titolo: "Temperatura del fluido anno per anno", tipo: "linee", x: r.anni.map((_, i) => i + 1), zero: false, decx: 0, serie: [...(punta > 0 ? [{ nome: "più fredda dell'anno", y: r.anni.map((y) => y.min), colore: 2 }] : []), { nome: "parete del foro, media", y: r.anni.map((y) => y.parete), colore: 5 }, ...(puntaF > 0 ? [{ nome: "più calda dell'anno", y: r.anni.map((y) => y.max), colore: 1 }] : []), ...(rs && ceduto > 0 ? [{ nome: "più fredda senza ricarica estiva", y: rs.anni.map((y) => y.min), tratto: "6 4", colore: 4 }] : [])], assex: "anno", assey: "°C" },
          { titolo: "Calore preso e reso al terreno", tipo: "barre", x: MESI, serie: [{ nome: "preso", y: mesi.map((m) => m.c * kc / a), colore: 2 }, { nome: "reso", y: mesi.map((m) => m.f * kf / a), colore: 1 }], assey: "kWh/mese" }],
        tabelle: [{ titolo: "Deriva negli anni", testa: ["Anno", "Fluido più freddo [°C]", "Parete del foro, media [°C]", "Fluido più caldo [°C]"], dec: [0, 1, 1, 1], righe: anniT.map((i) => [String(i + 1), g(r.anni[i].min), r.anni[i].parete, g(r.anni[i].max)]) },
          { titolo: "Quanto conta la distanza fra le sonde", testa: ["Distanza [m]", `Fluido più freddo dopo ${fmt(o.anni)} anni [°C]`, "Fluido più caldo [°C]"], dec: [0, 1, 1], righe: n > 1 ? nb.map((b) => { const c = campoSonde({ ...o, b }, carico, n); return [b, g(c.anni[o.anni - 1].min), g(c.max)]; }) : [["una sola sonda", g(ult.min), g(r.max)]] },
          { titolo: "Controlli", testa: ["Controllo", "Valore"], righe: [...(serveSolo ? [["Sonde se d'estate non si ricaricasse il terreno", `${fmt(serveSolo)} (${fmt(serveSolo * v.h)} m)`]] : []), ...(tre ? [["Metri con la formula a tre impulsi, 10 anni, sonde lontane", `${fmt(Math.max(0, tre.metri))} m`]] : []), ["Diffusività del terreno", `${fmt(o.a * 86400, 3)} m²/giorno`]] }],
      };
    },
    metodo: ["Calore preso dal terreno = calore reso · (1 − 1/COP); ceduto d'estate = fresco · (1 + 1/EER). Carichi medi di ogni mese e punte di 6 ore, dal clima del comune; il riscaldamento conta solo nei mesi scelti, il raffrescamento tutto l'anno.",
      "Ogni sonda è una linea che scambia calore lungo la sua profondità, con la superficie a temperatura costante (sorgente lineare finita). Con una profondità infinita la formula diventa E1(r² / (4 · a · t)) / (4π · λ). Gli effetti dei mesi passati e delle sonde vicine si sommano.",
      "Temperatura media del fluido = parete del foro ∓ punta · (risposta a 6 ore + resistenza del foro) / metri. Il numero di sonde è il più piccolo che tiene il fluido nei limiti in tutti gli anni.",
      "Terreno indisturbato, se non lo scrivi: media annua dell'aria più 0,03 °C per metro, a metà profondità."],
    limiti: ["L'acqua di falda che scorre non è contata: di solito aiuta.", "COP ed EER restano fissi, mentre calano se il fluido si allontana dai valori di targa: correggili guardando la temperatura trovata.", "La punta può durare più di 6 ore in un'ondata di freddo: per la stima si prende la media del mese più 6 ore di punta.", "Non sostituisce il progetto con la prova di risposta termica."],
    fonti: [["Claesson J., Javed S., An analytical method to calculate borehole fluid temperatures for time-scales from minutes to decades, ASHRAE Transactions 117 (2), 2011", null], ["Carslaw H.S., Jaeger J.C., Conduction of Heat in Solids, Oxford University Press, 1959", null]],
  };

  // ------------------------------------------------------------------ 50. scambiatore sporco
  // costo medio al giorno con lavaggio ogni t giorni: cl/t + k·t/2; minimo a √(2·cl/k). k = aumento del costo al giorno, per ogni giorno
  const intervalloLavaggio = (cl, k) => (k > 0 ? Math.sqrt(2 * cl / k) : Infinity);
  const sporco = {
    n: 50, id: "sporco", titolo: "Scambiatore sporco: quando lavarlo", clima: false,
    domanda: "Quanto costa lasciare sporco lo scambiatore fra il pozzo e la macchina, e ogni quanto conviene lavarlo.",
    gruppi: [
      { titolo: "Temperature dell'acqua", nota: "Ingresso e uscita sono quelli dell'evaporatore, a macchina accesa. I valori di partenza sono un esempio.", campi: [N("pozzo", "T dell'acqua di pozzo [°C]", 15, 4, 30, 1), N("in_pulito", "Ingresso con scambiatore pulito [°C]", 13, 2, 30, 1), N("out_pulito", "Uscita con scambiatore pulito [°C]", 9, 1, 28, 1), N("in_oggi", "Ingresso oggi [°C]", 9, -5, 30, 1), N("out_oggi", "Uscita oggi [°C]", 5, -8, 28, 1), N("giorni", "Giorni di marcia dall'ultimo lavaggio", 120, 1, 3650, 0)] },
      { titolo: "Macchina", campi: [N("cop", "COP con scambiatore pulito", 4.8, 1.5, 9, 2), N("mandata", "Acqua calda prodotta [°C]", 40, 25, 65, 0), N("kwh", "Calore reso in un anno [kWh]", 60000, 100, 5e7, 0), N("giorni_anno", "Giorni di marcia all'anno", 180, 10, 365, 0), N("blocco", "Uscita a cui la macchina si ferma [°C]", 3, -8, 10, 1)] },
      { titolo: "Costi", campi: [N("prezzo", "Prezzo elettricità [€/kWh]", null, 0.01, 2, 3, { facoltativo: true }), N("lavaggio", "Costo di un lavaggio [€]", null, 1, 100000, 0, { facoltativo: true })] },
    ],
    calcola(v) {
      if (v.in_pulito <= v.out_pulito || v.in_oggi <= v.out_oggi) return { errore: "L'acqua deve entrare nell'evaporatore più calda di come esce." };
      if (v.in_pulito >= v.pozzo) return { errore: "L'ingresso alla macchina deve essere più freddo dell'acqua di pozzo." };
      if (v.in_oggi > v.in_pulito) return { errore: "Oggi l'ingresso è più caldo che con lo scambiatore pulito: non risulta sporco." };
      if (v.blocco >= v.out_pulito) return { errore: "La temperatura di blocco deve essere più bassa dell'uscita con lo scambiatore pulito." };
      if (v.mandata <= v.out_pulito + 5) return { errore: "L'acqua calda prodotta deve essere molto più calda di quella del pozzo." };
      const m = B.pompa({ cop: v.cop, ts: v.out_pulito, tw: v.mandata, fonte: "acqua", saltoEvap: DS }), c1 = m.cop(v.out_pulito), c2 = Math.min(c1, m.cop(v.out_oggi)), giorno = v.kwh / v.giorni_anno, piu = giorno * (1 / c2 - 1 / c1), perso = piu * v.giorni / 2, ve = (v.in_pulito - v.in_oggi) / v.giorni, vo = (v.out_pulito - v.out_oggi) / v.giorni, kE = piu / v.giorni, blocco = vo > 0 ? (v.out_pulito - v.blocco) / vo : Infinity, avvisi = [];
      const d1 = v.pozzo - v.in_pulito, d2 = v.pozzo - v.in_oggi, soldi = v.prezzo !== null && v.lavaggio !== null, t = soldi ? intervalloLavaggio(v.lavaggio, kE * v.prezzo) : null, resta = fin(blocco) ? blocco - v.giorni : Infinity, utile = t === null ? null : Math.min(t, 0.8 * blocco), costo = (g) => v.lavaggio / g + kE * v.prezzo * g / 2;
      if (v.out_oggi <= v.blocco) avvisi.push({ testo: "L'uscita è già alla temperatura di blocco: lava subito, prima di rischiare il gelo nell'evaporatore.", grave: true }); else if (resta < 60) avvisi.push({ testo: `Di questo passo la macchina si ferma fra circa ${fmt(resta)} giorni di marcia: programma il lavaggio.`, grave: true });
      if (t !== null && t > 0.8 * blocco) avvisi.push({ testo: "Non è il costo a decidere, ma il blocco: lava prima che l'uscita scenda troppo." });
      if (!(kE > 0)) avvisi.push({ testo: "La resa non è ancora calata: per ora il lavaggio non dà risparmio." }); if (!soldi) avvisi.push({ testo: "Scrivi prezzo dell'elettricità e costo del lavaggio per sapere ogni quanto conviene lavare." });
      avvisi.push({ testo: "Il segnale da sorvegliare è la differenza fra acqua di pozzo e ingresso alla macchina, a parità di portata: un filtro autopulente prima dello scambiatore e uno scambiatore apribile rendono il lavaggio più raro e più semplice." });
      const fine = Math.max(v.giorni * 1.5, utile ? utile * 1.6 : 0, 30), gx = Array.from({ length: 31 }, (_, i) => fine * (i + 1) / 31);
      return {
        frase: `Lo scambiatore sporco toglie oggi il ${fmt(100 * (1 - c2 / c1))} % di resa: ${fmt(piu, 1)} kWh elettrici in più ogni giorno di marcia${utile !== null && fin(utile) ? `. Conviene lavarlo ogni ${fmt(utile)} giorni di marcia` : ""}.`,
        cifre: [{ v: c2, dec: 2, et: "COP di oggi", nota: `pulito: ${fmt(c1, 2)}` }, { v: d2, dec: 1, u: "°C", et: "fra pozzo e macchina oggi", nota: `pulito: ${fmt(d1, 1)} °C` }, { v: v.prezzo !== null ? piu * v.prezzo : piu, dec: v.prezzo !== null ? 2 : 1, u: v.prezzo !== null ? "€/giorno" : "kWh/giorno", et: "in più per lo sporco" }, { v: perso, u: "kWh", et: "già persi dall'ultimo lavaggio" }, { v: fin(resta) ? Math.max(0, resta) : Infinity, u: "giorni", et: "di marcia prima del blocco" }, ...(utile !== null ? [{ v: utile, u: "giorni", et: "di marcia fra due lavaggi, al minor costo" }] : [])],
        avvisi,
        grafici: [soldi && kE > 0 ? { titolo: "Costo medio secondo l'intervallo fra i lavaggi", tipo: "linee", x: gx, serie: [{ nome: "lavaggi più elettricità", y: gx.map(costo) }, { nome: "solo elettricità in più", y: gx.map((g) => kE * v.prezzo * g / 2), tratto: "6 4" }], assex: "giorni di marcia fra due lavaggi", assey: "€/giorno" }
          : { titolo: "Resa che cala con lo sporco", tipo: "linee", zero: false, x: gx, serie: [{ nome: "COP", y: gx.map((g) => m.cop(Math.max(v.out_pulito - vo * g, v.blocco - 2))) }], assex: "giorni di marcia dal lavaggio", assey: "COP" }],
        tabelle: [{ titolo: "Da pulito a oggi", testa: ["Grandezza", "Pulito", "Oggi"], dec: [null, 1, 1], righe: [["Ingresso evaporatore [°C]", v.in_pulito, v.in_oggi], ["Uscita evaporatore [°C]", v.out_pulito, v.out_oggi], ["Pozzo meno ingresso [°C]", d1, d2], ["Elettricità al giorno [kWh]", giorno / c1, giorno / c2]] },
          ...(ve > 0 ? [{ titolo: "Soglia di allarme", testa: ["Quando", "Ingresso alla macchina [°C]", "Pozzo meno ingresso [°C]"], dec: [null, 1, 1], righe: [...(utile !== null && fin(utile) ? [["Al lavaggio consigliato", v.in_pulito - ve * utile, d1 + ve * utile]] : []), ...(fin(blocco) ? [["Alla temperatura di blocco", v.in_pulito - ve * blocco, d1 + ve * blocco]] : [])] }].filter((q) => q.righe.length) : [])],
      };
    },
    metodo: ["La resa segue il ciclo di Carnot tarato sul COP con lo scambiatore pulito: l'evaporazione sta 2 °C sotto l'acqua che esce dall'evaporatore.",
      "Lo sporco cresce in linea retta con i giorni di marcia. Costo medio al giorno con un lavaggio ogni t giorni = lavaggio / t + k · t / 2, con k = aumento del costo giornaliero per ogni giorno. Il minimo è a t = √(2 · lavaggio / k).",
      "L'intervallo consigliato non supera l'80 % dei giorni che portano al blocco (ipotesi di EuGEnio)."],
    limiti: ["Con portate diverse fra pulito e oggi il confronto delle temperature inganna: misura alla stessa portata.", "Lo sporco può crescere di colpo dopo lavori o periodi di fermo.", "Lo stesso conto vale a grandi linee per i condensatori ad acqua, ma con le temperature del lato caldo."],
    fonti: [["Bilancio di energia e ciclo di Carnot", null]],
  };

  // ------------------------------------------------------------------ 51. temperatura del terreno
  // prima armonica dell'anno ai minimi quadrati: T = tm − a·cos(2π/365,25·(g − g0)); g = giorni dal 1° gennaio
  function armonica(t, inizio) {
    const w = 2 * Math.PI / ANNO, g1 = (inizio - Date.UTC(new Date(inizio).getUTCFullYear(), 0, 1)) / 864e5, M = [0, 0, 0, 0, 0, 0], y = [0, 0, 0];
    for (let i = 0; i < t.length; i++) { const v = t[i]; if (!fin(v)) continue; const f = w * (g1 + i / 24), c = Math.cos(f), s = Math.sin(f); M[0]++; M[1] += c; M[2] += s; M[3] += c * c; M[4] += c * s; M[5] += s * s; y[0] += v; y[1] += v * c; y[2] += v * s; }
    const A = [[M[0], M[1], M[2], y[0]], [M[1], M[3], M[4], y[1]], [M[2], M[4], M[5], y[2]]];
    for (let i = 0; i < 3; i++) for (let j = 0; j < 3; j++) if (j !== i) { const k = A[j][i] / A[i][i]; for (let q = i; q < 4; q++) A[j][q] -= k * A[i][q]; }
    const [tm, c, s] = A.map((r, i) => r[3] / r[i]); return { tm, a: Math.hypot(c, s), g0: ((Math.atan2(-s, -c) / w) + ANNO) % ANNO };
  }
  const smorzamento = (diff) => Math.sqrt(ANNO * diff / Math.PI);   // m, diff in m²/giorno
  const tTerreno = (z, g, f, diff) => { const d = smorzamento(diff); return f.tm + GRADIENTE * z - f.a * Math.exp(-z / d) * Math.cos(2 * Math.PI / ANNO * (g - f.g0) - z / d); };
  const ariaTubo = (tin, tt, u, m2, m3h) => tt + (tin - tt) * Math.exp(-u * m2 / (0.34 * m3h));
  const TERRENI = [["secco", "Sabbia o ghiaia asciutta (0,025)"], ["medio", "Terreno umido (0,05)"], ["bagnato", "Terreno bagnato (0,07)"], ["roccia", "Roccia (0,1)"], ["scrivo", "Lo scrivo io"]], DIFF = { secco: 0.025, medio: 0.05, bagnato: 0.07, roccia: 0.1 };
  const terreno = {
    n: 51, id: "terreno", titolo: "Temperatura del terreno nel comune", clima: true,
    domanda: "Quanti gradi ha il terreno nel tuo comune, alle varie profondità e nei vari mesi: per sonde orizzontali, tubi interrati e cantine.",
    gruppi: [
      { titolo: "Terreno", campi: [S("tipo", "Tipo di terreno, diffusività [m²/giorno]", TERRENI, "medio"), N("diff", "Diffusività termica [m²/giorno]", 0.05, 0.01, 0.2, 3, { se: (v) => v.tipo === "scrivo" }), N("suolo", "Superficie più calda dell'aria, media [°C]", 1, -5, 8, 1, { aiuto: "Ipotesi: circa 1 per un prato al sole, 0 in ombra, 3–5 per l'asfalto." })] },
      { titolo: "Profondità", campi: [R("prof", "Profondità da mostrare", [{ k: "z", et: "Metri", tipo: "num", min: 0, max: 200, dec: 1 }], [[1], [1.5], [2], [4], [10]], { max: 8 })] },
      { titolo: "Aria in un tubo interrato", campi: [C("tubo", "Calcola anche l'aria di ventilazione preriscaldata", false), N("m3h", "Portata d'aria [m³/h]", 250, 20, 50000, 0, { se: (v) => v.tubo }), N("lungo", "Lunghezza del tubo [m]", 35, 1, 2000, 0, { se: (v) => v.tubo }), N("diam", "Diametro del tubo [mm]", 200, 60, 2000, 0, { se: (v) => v.tubo }), N("z_tubo", "Profondità del tubo [m]", 2, 0.5, 10, 1, { se: (v) => v.tubo }), N("u", "Trasmittanza aria–terreno [W/m²K]", 5, 1, 20, 1, { se: (v) => v.tubo, aiuto: "Ipotesi: dipende dalla velocità dell'aria." }), N("rec", "Recuperatore dell'impianto [%]", 0, 0, 95, 0, { se: (v) => v.tubo }), N("watt", "Ventilatore in più [W]", 10, 0, 20000, 0, { se: (v) => v.tubo })] },
    ],
    calcola(v, x) {
      if (!v.prof.length) return { errore: "Scrivi almeno una profondità." };
      const { t, inizio } = x.serie, f0 = armonica(t, inizio); if (!fin(f0.tm) || !fin(f0.a)) return { errore: "La serie del comune non basta per calcolare l'andamento annuo." };
      const f = { ...f0, tm: f0.tm + v.suolo }, diff = v.tipo === "scrivo" ? v.diff : DIFF[v.tipo], d = smorzamento(diff), zs = [...new Set(v.prof.map((r) => r.z))].sort((a, b) => a - b), tt = (z, g) => tTerreno(z, g, f, diff), rit = (z) => z / d * ANNO / (2 * Math.PI), escl = (z) => f.a * Math.exp(-z / d);
      const ferma = Math.max(0, d * Math.log(f.a / 0.5)), z0 = zs.reduce((a, z) => (Math.abs(z - 1.5) < Math.abs(a - 1.5) ? z : a)), giorni = Array.from({ length: 74 }, (_, i) => i * 5), avvisi = [], mese = MESI.map((_, k) => (k + 0.5) * ANNO / 12), prof = Array.from({ length: 31 }, (_, i) => i * 0.5), tabelle = [], minZ = tt(z0, f.g0 + rit(z0));
      tabelle.push({ titolo: "Alle profondità scelte", testa: ["Profondità [m]", "Media [°C]", "Più fredda [°C]", "Giorno più freddo", "Più calda [°C]", "Giorno più caldo"], dec: [1, 1, 1, null, 1, null], righe: zs.map((z) => { const fermo = escl(z) < 0.1, q = f.g0 + rit(z); return [z, f.tm + GRADIENTE * z, tt(z, q), fermo ? "quasi costante" : dataDi(q), tt(z, q + ANNO / 2), fermo ? "quasi costante" : dataDi(q + ANNO / 2)]; }) },
        { titolo: "Mese per mese [°C]", testa: ["Mese", ...zs.map((z) => `${fmt(z, z % 1 ? 1 : 0)} m`)], dec: [null, ...zs.map(() => 1)], righe: mese.map((g, k) => [MESI[k], ...zs.map((z) => tt(z, g))]) });
      const cifre = [{ v: f.tm, dec: 1, u: "°C", et: "media annua della superficie", nota: `aria: ${fmt(f0.tm, 1)} °C` }, { v: f.a, dec: 1, u: "°C", et: "sopra e sotto la media, in superficie" }, { v: minZ, dec: 1, u: "°C", et: `minimo a ${fmt(z0, 1)} m`, nota: escl(z0) < 0.1 ? undefined : `intorno al ${dataDi(f.g0 + rit(z0))}` }, { v: ferma, dec: 1, u: "m", et: "oltre cui cambia meno di mezzo grado" }];
      if (v.tubo) {
        const m2 = Math.PI * v.diam / 1000 * v.lungo, ef = 1 - Math.exp(-v.u * m2 / (0.34 * v.m3h)), a = x.anni, g1 = (inizio - Date.UTC(new Date(inizio).getUTCFullYear(), 0, 1)) / 864e5; let inv = 0, est = 0, ore = 0, dir = 0, minA = Infinity, minT = Infinity, pieno = 0;
        for (let i = 0; i < t.length; i++) { const te = t[i]; if (!fin(te)) continue; const o = te + ef * (tt(v.z_tubo, g1 + i / 24) - te); if (te < minA) { minA = te; minT = o; } if (te < 16) { if (o > te) { const k = 0.34 * v.m3h * (Math.min(o, 20) - te) / 1000; pieno += k; inv += k * (1 - v.rec / 100); ore++; } else dir++; } else if (te > 24) { if (o < te) { est += 0.34 * v.m3h * (te - o) / 1000; ore++; } else dir++; } }
        cifre.push({ v: inv / a, u: "kWh/anno", et: "di calore risparmiato con il tubo interrato" }, { v: est / a, u: "kWh/anno", et: "di calore tolto all'aria d'estate" });
        tabelle.push({ titolo: "Aria nel tubo interrato", testa: ["Grandezza", "Valore"], righe: [["Superficie del tubo", `${fmt(m2, 1)} m²`], ["Efficacia dello scambio", `${fmt(100 * ef)} %`], ["Nell'ora più fredda", `da ${fmt(minA, 1)} a ${fmt(minT, 1)} °C`], ["Calore d'inverno, prima del recuperatore", `${fmt(pieno / a)} kWh/anno`], ["Calore risparmiato davvero", `${fmt(inv / a)} kWh/anno`], ["Calore tolto d'estate", `${fmt(est / a)} kWh/anno`], ["Ventilatore in più", `${fmt(v.watt * ore / 1000 / a)} kWh/anno`], ["Ore in cui conviene il tubo", `${fmt(ore / a)} h/anno`], ["Ore in cui conviene l'aria diretta", `${fmt(dir / a)} h/anno`]] });
        if (v.rec >= 70) avvisi.push({ testo: "Con un buon recuperatore il tubo interrato fa risparmiare poco: serve soprattutto a evitare il gelo nello scambiatore." }); if (v.m3h / 3600 / (Math.PI * (v.diam / 1000) ** 2 / 4) > 4) avvisi.push({ testo: "Nel tubo l'aria supera i 4 m/s: crescono rumore e consumo del ventilatore. Usa un diametro più grande o più tubi." });
        avvisi.push({ testo: "D'estate nel tubo si forma condensa: serve pendenza, scarico e pulizia possibile, altrimenti crescono muffe e batteri. Un circuito ad acqua con una batteria evita il problema." });
      }
      if (zs.some((z) => z > 20)) avvisi.push({ testo: "Sotto i 20 m conta il calore che sale dal profondo: qui 3 °C ogni 100 m, ma in zone geotermiche o con falda profonda cambia molto." });
      avvisi.push({ testo: "È il terreno indisturbato: intorno a sonde e tubi che lavorano la temperatura si sposta." });
      return {
        frase: `A ${x.comune}, a ${fmt(z0, 1)} m di profondità, il terreno va da ${fmt(minZ, 1)} a ${fmt(tt(z0, f.g0 + rit(z0) + ANNO / 2), 1)} °C; più in basso si avvicina alla media di ${fmt(f.tm, 1)} °C.`,
        cifre, avvisi, tabelle,
        grafici: [{ titolo: "Temperatura del terreno durante l'anno", tipo: "linee", zero: false, decx: 0, x: giorni, serie: zs.slice(0, 6).map((z, i) => ({ nome: `${fmt(z, z % 1 ? 1 : 0)} m`, y: giorni.map((g) => tt(z, g)), colore: i + 1 })), assex: "giorno dell'anno", assey: "°C" },
          { titolo: "Fra quali valori oscilla, scendendo", tipo: "linee", zero: false, x: prof, serie: [{ nome: "più fredda", y: prof.map((z) => f.tm + GRADIENTE * z - escl(z)), colore: 2 }, { nome: "media", y: prof.map((z) => f.tm + GRADIENTE * z), tratto: "6 4", colore: 6 }, { nome: "più calda", y: prof.map((z) => f.tm + GRADIENTE * z + escl(z)), colore: 1 }], assex: "profondità [m]", assey: "°C" }],
      };
    },
    metodo: ["Dalle temperature orarie del comune si ricava l'onda annua: media, ampiezza e giorno più freddo (minimi quadrati).",
      "T(z, giorno) = media − ampiezza · e^(−z/d) · cos(2π · (giorno − giorno più freddo)/365,25 − z/d), con d = √(365,25 · diffusività / π) in metri. Si aggiungono 0,03 °C per metro di profondità.",
      "Tubo interrato: T in uscita = T terreno + (T aria − T terreno) · e^(−U · S / (0,34 · m³/h)). Il calore conta solo sotto 16 °C e sopra 24 °C fuori, e solo nelle ore in cui il tubo aiuta; d'inverno si toglie la quota che il recuperatore avrebbe già dato."],
    limiti: ["Neve, ombra, asfalto, irrigazione e falda vicina alla superficie spostano i valori.", "Con serie di pochi anni la media a 10 m può differire da quella di lungo periodo.", "L'umidità dell'aria nel tubo non è calcolata."],
    fonti: [["Kusuda T., Achenbach P.R., Earth temperature and thermal diffusivity at selected stations in the United States, National Bureau of Standards, 1965", null]],
  };

  // ------------------------------------------------------------------ 52. permessi. Regole nazionali controllate il 02/01/2027
  const GU87 = "https://www.gazzettaufficiale.it/eli/gu/2026/04/15/87/sg/pdf", TUA = "https://www.isprambiente.gov.it/files/sostanze-pericolose/d.-lgs-152-2006.pdf", V = "02/01/2027";
  const REGOLE = {
    limiti: { libera: { kw: 50, verticali: 80, orizzontali: 2 }, pas: { kw: 500, verticali: 250, orizzontali: 3 }, confine: 4, aperto: { kw: 2000, m: 400 }, rispetto: 200, ispra: 30 },
    libera: { testo: "Sonde a circuito chiuso in attività libera: sotto 50 kW, fino a 80 m in verticale o 2 m in orizzontale, su edifici esistenti senza cambi di uso, strutture, unità o parametri urbanistici", articolo: "DM 2 aprile 2026, n. 108, art. 3, commi 1 e 3 (ha sostituito il DM 30 settembre 2022)", url: GU87, verifica: V, verificata: true },
    pas: { testo: "Sonde a circuito chiuso con procedura abilitativa semplificata (PAS): sotto 500 kW, fino a 250 m in verticale o 3 m in orizzontale", articolo: "DM 2 aprile 2026, n. 108, art. 3, comma 4", url: GU87, verifica: V, verificata: true },
    distanza: { testo: "Distanza dal confine: 4 m per le sonde verticali, pari alla profondità dello scavo per le orizzontali", articolo: "DM 2 aprile 2026, n. 108, art. 4, comma 1", url: GU87, verifica: V, verificata: true },
    indagini: { testo: "Da 50 a 500 kW: prova di risposta termica o campagna di indagini sul terreno", articolo: "DM 2 aprile 2026, n. 108, art. 4, commi 2 e 3", url: GU87, verifica: V, verificata: true },
    registro: { testo: "Dati dell'impianto nel registro telematico della Regione", articolo: "DM 2 aprile 2026, n. 108, art. 9", url: GU87, verifica: V, verificata: true },
    nuovo: { testo: "Nelle nuove costruzioni le sonde rientrano nel titolo edilizio dell'edificio", articolo: "DM 2 aprile 2026, n. 108, art. 3, comma 5", url: "https://www.infobuildenergia.it/wp-content/uploads/2026/04/decreto-geotermic.pdf", verifica: V, verificata: false, nota: "letto su una copia del testo" },
    oltre: { testo: "Sonde da 500 kW in su o più profonde di 250 m: fuori dalla PAS; il titolo va chiesto a Regione o Comune", articolo: "D.Lgs. 25 novembre 2024, n. 190, allegati A, B e C", url: "https://www.normattiva.it/eli/id/2024/12/12/24G00205/CONSOLIDATED/20261110", verifica: V, verificata: false, nota: "gli allegati, letti su una copia, non nominano questo caso" },
    vincoli: { testo: "Beni culturali, aree naturali protette e siti Natura 2000: l'attività libera diventa PAS; per alcuni vincoli paesaggistici serve l'autorizzazione (30 giorni)", articolo: "D.Lgs. 25 novembre 2024, n. 190, art. 7", url: "https://documenti.camera.it/leg19/dossier/testi/AP0055.htm?_1726063620758=", verifica: V, verificata: false, nota: "letto nel dossier della Camera del 1° agosto 2025, prima delle modifiche del D.Lgs. 178/2025" },
    piccole: { testo: "Piccole utilizzazioni locali: pozzi fino a 400 m e meno di 2 MW termici; le concede la Regione con le regole del testo unico sulle acque. Le sonde seguono la disciplina regionale", articolo: "D.Lgs. 11 febbraio 2010, n. 22, art. 10, commi 1–5", url: "https://www.gazzettaufficiale.it/atto/serie_generale/caricaArticolo?art.progressivo=0&art.idArticolo=10&art.versione=1&art.codiceRedazionale=010G0037&art.dataPubblicazioneGazzetta=2010-02-24&art.idGruppo=3&art.idSottoArticolo1=10&art.idSottoArticolo=1&art.flagTipoArticolo=0", verifica: V, verificata: false, nota: "testo del 2010; limiti confermati dalle premesse del DM 2 aprile 2026" },
    concessione: { testo: "Vietato prelevare acqua pubblica senza concessione o autorizzazione; libero solo l'uso domestico del proprietario (casa, orto, giardino, animali)", articolo: "R.D. 11 dicembre 1933, n. 1775, artt. 17 e 93", url: "https://www.mase.gov.it/sites/default/files/R.D._11-12-1933_n._1775.pdf", verifica: V, verificata: true, nota: "testo sul sito MASE; modifiche recenti da controllare" },
    ricerca: { testo: "Scavo di pozzi e ricerca d'acqua: autorizzazione nei comprensori tutelati; l'acqua trovata va comunicata", articolo: "R.D. 11 dicembre 1933, n. 1775, artt. 94, 95 e 103", url: "https://www.mase.gov.it/sites/default/files/R.D._11-12-1933_n._1775.pdf", verifica: V, verificata: true, nota: "testo sul sito MASE; modifiche recenti da controllare" },
    scarico: { testo: "Scaricare in falda è vietato; l'acqua degli impianti di scambio termico può tornare nella stessa falda con autorizzazione, dopo un'indagine preventiva", articolo: "D.Lgs. 3 aprile 2006, n. 152, art. 104, commi 1 e 2", url: TUA, verifica: V, verificata: true, nota: "testo sul sito ISPRA; modifiche recenti da controllare" },
    scarichi: { testo: "Ogni scarico va autorizzato prima", articolo: "D.Lgs. 3 aprile 2006, n. 152, art. 124, comma 1", url: TUA, verifica: V, verificata: true, nota: "testo sul sito ISPRA; modifiche recenti da controllare" },
    rispetto: { testo: "Zona di rispetto dei pozzi potabili (200 m se la Regione non l'ha disegnata): vietato aprire pozzi, salvo poche eccezioni", articolo: "D.Lgs. 3 aprile 2006, n. 152, art. 94, commi 4 e 6", url: TUA, verifica: V, verificata: true, nota: "testo sul sito ISPRA; modifiche recenti da controllare" },
    aperto: { testo: "Circuito aperto sotto 2 MW e 400 m: tanta acqua resa quanta presa, relazione geologica, prove di portata, misure continue di temperatura e portata, registro telematico. Nessuna soglia nazionale per attività libera o PAS", articolo: "DM 11 novembre 2026, n. 364, artt. 1, 3, 5–10", url: "https://www.rinnovabili.it/wp-content/uploads/2026/11/dd_364_11-11-2026.pdf", verifica: V, verificata: false, nota: "letto su una copia; l'avviso ufficiale è nella Gazzetta Ufficiale n. 274 del 24 novembre 2026" },
    ispra: { testo: "Perforazioni oltre 30 m: comunicazione all'ISPRA prima di cominciare ed entro 30 giorni dalla fine", articolo: "Legge 4 agosto 1984, n. 464, art. 1", url: "https://www.isprambiente.gov.it/it/attivita/suolo-e-territorio/archivio-dei-sondaggi/trasmissione-informazioni-legge-464-84", verifica: V, verificata: false, nota: "pagina dell'ISPRA sulla legge" },
  };
  // percorso: o = { tipo, kw, m, edificio, cambia, vincolo, rispetto, confine } → { titolo, passi: [[che cosa, a chi, chiave]], chiavi, blocchi }
  function percorso(o) {
    const L = REGOLE.limiti, chiuso = o.tipo === "verticali" || o.tipo === "orizzontali", passi = [], blocchi = [], chiavi = [], add = (che, chi, k) => { passi.push([che, chi, k]); if (!chiavi.includes(k)) chiavi.push(k); }; let titolo, regime;
    if (chiuso) {
      const dentro = (q) => o.kw < q.kw && o.m <= q[o.tipo];
      if (!dentro(L.pas)) { regime = "oltre"; titolo = "Fuori dalla procedura semplificata: il titolo lo indica la Regione"; add("Chiedere quale autorizzazione serve", "Regione, Comune", "oltre"); }
      else if (o.edificio === "nuovo") { regime = "edilizio"; titolo = "Compreso nel titolo edilizio del nuovo edificio"; add("Inserire le sonde nel progetto e nel titolo edilizio", "Comune", "nuovo"); }
      else if (o.cambia) { regime = "edilizio"; titolo = "Né attività libera né PAS: serve il titolo edilizio dei lavori sull'edificio"; add("Titolo edilizio per i lavori che cambiano uso, strutture, unità o parametri", "Comune", "libera"); }
      else if (dentro(L.libera) && !o.vincolo) { regime = "libera"; titolo = "Attività libera"; add("Nessun titolo abilitativo; comunicazione a impianto in esercizio", "Piattaforma SUER o Comune", "libera"); }
      else { regime = "pas"; titolo = "Procedura abilitativa semplificata (PAS)"; add("Presentare la PAS con il progetto prima dei lavori", "Comune, piattaforma SUER", "pas"); }
      if (o.vincolo) add("Controllare il vincolo e chiedere l'eventuale autorizzazione", "Comune, autorità paesaggistica o ente del parco", "vincoli");
      if (o.kw >= L.libera.kw) add("Prova di risposta termica o indagini sul terreno", "Progettista, geologo", "indagini");
      add("Verificare le regole regionali sulle sonde", "Regione", "piccole"); add("Inserire i dati e il collaudo", "Registro telematico regionale", "registro");
      const d = o.tipo === "verticali" ? L.confine : o.m; if (!chiavi.includes("distanza")) chiavi.push("distanza"); if (o.confine !== null && o.confine < d) blocchi.push(`Le sonde sono a ${fmt(o.confine, 1)} m dal confine: ne servono almeno ${fmt(d, 1)}, salvo accordo con il vicino.`);
      if (o.rispetto) { chiavi.push("rispetto"); blocchi.push("Sei vicino a pozzi potabili: il divieto nazionale parla di pozzi, ma molte regole locali limitano anche le sonde. Chiedi prima a Regione e gestore dell'acqua."); }
    } else {
      const piccolo = o.kw < L.aperto.kw && o.m <= L.aperto.m; regime = piccolo ? "concessione" : "geotermico"; titolo = piccolo ? "Concessione dell'acqua e autorizzazione allo scarico" : "Oltre le piccole utilizzazioni locali: serve il titolo per le risorse geotermiche";
      if (!piccolo) add("Permesso di ricerca e concessione per risorse geotermiche", "Regione", "piccole");
      add("Autorizzazione a cercare l'acqua e a scavare il pozzo", "Regione o ente delegato", "ricerca"); if (piccolo) add("Concessione della piccola utilizzazione locale", "Regione o ente delegato", "piccole"); add("Concessione per il prelievo: il riscaldamento non è fra gli usi domestici liberi elencati", "Regione o ente delegato", "concessione");
      if (o.tipo === "falda") add("Autorizzazione a rimandare l'acqua nella stessa falda, con indagine preventiva", "Provincia, Città metropolitana o Regione", "scarico"); add(o.tipo === "fogna" ? "Autorizzazione allo scarico in fognatura e tariffa" : o.tipo === "superficie" ? "Autorizzazione allo scarico nel corso d'acqua, con limite di temperatura" : "Limiti di temperatura e controlli scritti nell'autorizzazione", o.tipo === "fogna" ? "Gestore del servizio idrico" : "Ente che autorizza lo scarico", "scarichi");
      if (piccolo && o.tipo !== "fogna") add("Progetto, prove di portata, misure e registro", "Progettista, geologo, registro telematico", "aperto"); if (o.vincolo) add("Controllare il vincolo e chiedere l'eventuale autorizzazione", "Comune, autorità paesaggistica o ente del parco", "vincoli");
      if (o.rispetto) { chiavi.push("rispetto"); blocchi.push("Nella zona di rispetto di un pozzo potabile non si possono aprire altri pozzi, salvo poche eccezioni: con ogni probabilità il progetto non passa."); }
    }
    if (o.m > L.ispra) add("Comunicare la perforazione", "ISPRA", "ispra");
    return { titolo, regime, passi, chiavi, blocchi };
  }
  const permessi = {
    n: 52, id: "permessi", titolo: "Sonde e pozzi: quali permessi", clima: false,
    domanda: "Quale strada amministrativa serve per sonde geotermiche e pozzi d'acqua, secondo le regole nazionali. Le regole regionali vanno sempre controllate.",
    gruppi: [
      { titolo: "Impianto", campi: [S("tipo", "Che cosa vuoi fare", [["verticali", "Sonde verticali"], ["orizzontali", "Sonde orizzontali"], ["falda", "Pozzo, acqua resa alla falda"], ["superficie", "Pozzo, scarico in un corso d'acqua"], ["fogna", "Pozzo, scarico in fognatura"]], "verticali"), N("kw", "Potenza termica [kW]", 12, 1, 10000, 0), N("m", "Profondità del foro o del pozzo [m]", 100, 5, 3000, 0, { se: (v) => v.tipo !== "orizzontali" }), N("m_scavo", "Profondità dello scavo [m]", 1.5, 0.5, 20, 1, { se: (v) => v.tipo === "orizzontali" })] },
      { titolo: "Edificio e luogo", campi: [S("edificio", "Edificio", [["esistente", "Esistente"], ["nuovo", "Nuova costruzione"]], "esistente"), C("cambia", "I lavori cambiano uso, strutture, numero di unità o parametri urbanistici", false, { se: (v) => v.edificio === "esistente" }), C("vincolo", "C'è un vincolo: bene culturale, paesaggio, parco, sito Natura 2000", false), C("rispetto", "C'è un pozzo di acqua potabile a meno di 200 m", false), N("confine", "Distanza dal confine [m]", null, 0, 1000, 1, { facoltativo: true, se: (v) => v.tipo === "verticali" || v.tipo === "orizzontali" })] },
    ],
    calcola(v) {
      const m = v.tipo === "orizzontali" ? v.m_scavo : v.m, p = percorso({ ...v, m, cambia: v.edificio === "esistente" && v.cambia }), L = REGOLE.limiti, chiuso = v.tipo === "verticali" || v.tipo === "orizzontali", avvisi = p.blocchi.map((testo) => ({ testo, grave: true })), lim = (q) => `sotto ${fmt(q.kw)} kW e fino a ${fmt(q[v.tipo])} m`, incerte = p.chiavi.filter((k) => !REGOLE[k].verificata);
      if (p.regime === "pas" && !v.vincolo) avvisi.push({ testo: `Resti in attività libera se stai ${lim(L.libera)}: a volte bastano più sonde, meno profonde.` });
      if (v.tipo === "fogna") avvisi.push({ testo: "Mandare acqua di falda pulita in fognatura spesso non è ammesso e si paga a metro cubo: chiedi prima al gestore." });
      avvisi.push({ testo: "Le Regioni possono avere regole, moduli e divieti propri: controlla il sito della tua Regione e chiedi allo sportello unico del Comune prima di firmare un contratto.", grave: true }, { testo: `Regole nazionali controllate il ${V}, da verificare sul testo consolidato.${incerte.length ? ` ${incerte.length === 1 ? "Una voce non è" : `${fmt(incerte.length)} voci non sono`} ancora verificat${incerte.length === 1 ? "a" : "e"} sul testo ufficiale: nella tabella c'è scritto dove.` : ""}` });
      return {
        frase: `${p.titolo}.`,
        cifre: chiuso ? [{ v: `${fmt(L.libera.kw)} kW, ${fmt(L.libera[v.tipo])} m`, et: "limiti dell'attività libera" }, { v: `${fmt(L.pas.kw)} kW, ${fmt(L.pas[v.tipo])} m`, et: "limiti della PAS" }, { v: v.tipo === "verticali" ? L.confine : m, dec: v.tipo === "verticali" ? 0 : 1, u: "m", et: "distanza minima dal confine" }] : [{ v: `${fmt(L.aperto.kw)} kW, ${fmt(L.aperto.m)} m`, et: "limiti delle piccole utilizzazioni locali" }, { v: L.rispetto, u: "m", et: "zona di rispetto di un pozzo potabile, se non disegnata dalla Regione" }],
        avvisi,
        tabelle: [{ titolo: "Che cosa fare", testa: ["Passo", "A chi", "Regola"], righe: p.passi.map(([a, b, k], i) => [`${i + 1}. ${a}`, b, REGOLE[k].articolo]) },
          { titolo: "Regole usate", testa: ["Regola", "Articolo", "Controllo"], righe: p.chiavi.map((k) => { const r = REGOLE[k]; return [r.testo, r.articolo, `${r.verificata ? "controllata" : "non verificata"} il ${r.verifica}${r.nota ? `: ${r.nota}` : ""}`]; }), nota: "Gli indirizzi dei testi sono sotto, fra le fonti." },
          { titolo: "Documenti da preparare", testa: ["Documento", "Chi lo fa"], righe: [["Progetto dell'impianto con carichi, potenza e profondità", "progettista termotecnico"], [chiuso ? "Relazione sul terreno e, se serve, prova di risposta termica" : "Relazione geologica e idrogeologica, con gli effetti sulla falda e sui pozzi vicini", "geologo"], ["Mappa con confini, vincoli e pozzi potabili vicini", "progettista"], [chiuso ? "Collaudo e dati per il registro" : "Prove di portata, piano di controllo delle temperature, collaudo", "impresa, direttore dei lavori"]] }],
      };
    },
    metodo: ["Domande a bivio sulle soglie nazionali: circuito chiuso o aperto, potenza, profondità, edificio, vincoli. A 50 kW esatti si prende la strada più severa, la PAS."],
    limiti: ["Solo regole nazionali: nessun elenco delle regole regionali, comunali o di bacino.", "Non è un parere legale. Le soglie cambiano: guarda la data del controllo."],
    fonti: [...new Map(Object.values(REGOLE).filter((r) => r.url).map((r) => [r.url, [`${r.articolo.replace(/, artt?\. .*$/, "")}${r.verificata ? "" : " (copia o da verificare)"}`, r.url]])).values()],
  };

  const API = { strumenti: [falda, sonde, sporco, terreno, permessi], REGOLE, macchinaCaldo, macchinaFreddo, puntoFalda, limiteScarico, saltoFiume, tSorgente, e1, erf, rispostaSonda, distanze, resistenze, campoSonde, sondeNecessarie, treImpulsi, intervalloLavaggio, armonica, smorzamento, tTerreno, ariaTubo, percorso };
  (radice.EUGENIO_PDC_STRUMENTI = radice.EUGENIO_PDC_STRUMENTI || []).push(...API.strumenti);
  if (typeof module !== "undefined" && module.exports) module.exports = API;
})(typeof self !== "undefined" ? self : globalThis);
