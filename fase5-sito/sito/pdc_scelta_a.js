"use strict";
// Pompe di calore › Scelta e taglia, calcoli 1–6 (regole in formule_pdc/CONTRATTO.md; formule in formule_pdc/scelta_a.md).
(function (radice) {
  const nodo = typeof require === "function" && typeof document === "undefined";
  const B = nodo ? require("./pdc_base.js") : radice.EUGENIO_PDC_BASE, { N, S, C, T, R, F, fmt } = nodo ? require("./pdc_pagina.js") : radice.EUGENIO_PDC_PAGINA;
  const MESI = ["gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"];

  const CAMPO_MESI = () => S("mesi", "Riscaldamento acceso", [["ott-apr", "da ottobre ad aprile"], ["nov-mar", "da novembre a marzo"], ["tutto", "tutto l'anno"]], "ott-apr");

  // ------------------------------------------------------------------ 1. brina
  const brina = {
    n: 1, id: "brina", titolo: "Brina sulla batteria", clima: true,
    domanda: "Quante ore l'anno la batteria esterna si copre di ghiaccio nel tuo comune, e quanto calore costa scioglierlo.",
    gruppi: [
      { titolo: "Calore da dare", campi: [N("picco", "Potenza con il freddo di progetto [kW]", 10, 0.5, 5000, 1), N("t_progetto", "T esterna di progetto [°C]", -5, -30, 10, 1), N("t_zero", "Sopra questa T non serve calore [°C]", 16, 5, 25, 1), CAMPO_MESI()] },
      { titolo: "Macchina", campi: [N("kw", "Potenza di targa a 7/35 [kW]", 12, 0.5, 5000, 1), N("cop", "COP di targa a 7/35", 4.3, 1.5, 8, 2), N("mandata", "Acqua con il freddo di progetto [°C]", 45, 25, 75, 0)] },
      { titolo: "Batteria esterna", nota: "La superficie della batteria è più fredda dell'aria. Con 8 °C di differenza c'è brina quando fuori ci sono meno di 8 °C e l'aria è abbastanza umida. Il rendimento dello sbrinamento dice quanta parte del calore speso scioglie davvero il ghiaccio: è un'ipotesi da tarare.",
        campi: [N("salto", "Aria − superficie [°C]", 8, 2, 15, 1), N("resa_sbr", "Rendimento dello sbrinamento [%]", 50, 10, 100, 0)] },
    ],
    calcola(v, x) {
      const { t, ur, p } = x.serie, q = B.carico(t, x.ore, { picco: v.picco, tProgetto: v.t_progetto, tZero: v.t_zero, mesi: B.STAGIONI[v.mesi] }), m = B.pompa({ cop: v.cop, ts: 7, tw: 35 });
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
      "Il carico cresce in linea retta con il freddo, solo nei mesi scelti; la resa della macchina segue il ciclo di Carnot tarato sul dato di targa."],
    limiti: ["Conta l'umidità dell'aria, non una fascia fissa di temperatura: a 5 °C con nebbia c'è più brina che a −8 °C con aria secca.", "Il deposito vero dipende dalla batteria, dal ventilatore e da quando la macchina decide di sbrinare: il risultato è un ordine di grandezza."],
    fonti: [["Equazioni dell'aria umida: ASHRAE Handbook Fundamentals 2017, cap. 1", null]],
  };

  // ------------------------------------------------------------------ comuni ai calcoli 2–5
  const fin = Number.isFinite, PCI = 9.525;                 // metano: kWh/Smc sul potere calorifico inferiore (8.190 kcal/m³, ISPRA)
  const CO2 = { gas: 2.026 / PCI, el: 0.1926 };              // kg/kWh: fattori ISPRA 2024, gli stessi della pagina degli edifici
  const STAGIONI = B.STAGIONI;
  const FONTE_ISPRA = ["ISPRA, Rapporto 430/2026: nel 2024 2,026 kg di CO₂ per Smc di gas e 192,6 g per kWh elettrico consumato", "https://www.isprambiente.gov.it/it/pubblicazioni/rapporti/settore-elettrico-emissioni-di-co2-e-altri-impatti-edizione-2026"], FONTE_FISICA = ["Bilancio di energia e ciclo di Carnot", null];
  const gruppoCarico = (picco, tp = -5, tz = 16) => ({ titolo: "Calore da dare", campi: [N("picco", "Potenza con il freddo di progetto [kW]", picco, 0.5, 5000, 1), N("t_progetto", "T esterna di progetto [°C]", tp, -30, 10, 1), N("t_zero", "Sopra questa T non serve calore [°C]", tz, 5, 25, 1),
    CAMPO_MESI()] });
  const ERR_T = "La temperatura senza riscaldamento deve superare di almeno 2 °C quella di progetto.", ERR_ZERO = "In questo comune, con questi dati, non serve mai riscaldamento.";
  const euro = (v) => fmt(v, 0), perc = (x, d = 0) => `${fmt(100 * x, d)} %`;
  const rapporto = (te, tw) => B.carnotCaldo(te - B.SALTI.evapAria, tw + B.SALTI.condCaldo) / B.carnotCaldo(7 - B.SALTI.evapAria, 35 + B.SALTI.condCaldo);   // COP rispetto al punto 7/35
  const limita = (c) => Math.max(1, Math.min(9, c)), netto = (cop, perdita) => cop - perdita * (cop - 1);       // COP con lo sbrinamento: cop · (1 − perdita · (1 − 1/cop))
  // grandezze ora per ora che non dipendono dalla macchina; brina calcolata una volta sola
  function profilo(serie, ore, o) {
    const n = serie.t.length, mesi = STAGIONI[o.mesi] || null, set = mesi ? new Set(mesi) : null, q = B.carico(serie.t, ore, { picco: o.picco, tProgetto: o.t_progetto, tZero: o.t_zero, mesi });
    const acceso = new Uint8Array(n), perd = new Float32Array(n), tw = new Float32Array(n), curva = { mandata: o.mandata, tProgetto: o.t_progetto };
    for (let i = 0; i < n; i++) {
      const te = serie.t[i]; if (!fin(te)) continue; acceso[i] = !set || set.has(ore.mese[i]) ? 1 : 0; if (!acceso[i]) continue;
      tw[i] = o.fissa ? o.mandata : B.curvaAcqua(te, curva);
      if (q[i] > 0 && te < B.DT_BATTERIA && serie.ur) perd[i] = B.brina(te, serie.ur[i], { p: serie.p }).perdita;
    }
    return { te: serie.t, q, acceso, perd, tw, n };
  }
  // perdita media per la brina a ogni grado di temperatura esterna (serve per curve e temperature di pareggio)
  function brinaMedia(P) {
    const s = new Float64Array(81), c = new Uint32Array(81); for (let i = 0; i < P.n; i++) if (P.q[i] > 0) { const k = Math.max(0, Math.min(80, Math.round(P.te[i]) + 40)); s[k] += P.perd[i]; c[k]++; }
    return (te) => { const k = Math.max(0, Math.min(80, Math.round(te) + 40)); for (let d = 0; d < 80; d++) { if (c[k + d]) return s[k + d] / c[k + d]; if (c[k - d]) return s[k - d] / c[k - d]; } return 0; };
  }

  // ------------------------------------------------------------------ 2. radiatori e temperatura dell'acqua
  // resa = resa a ΔT 50 · (ΔT/50)^n, ΔT = acqua media − aria; salto proporzionale al carico (portata fissa)
  const acquaMedia = (carico, resa50, ti, n) => ti + 50 * (carico / resa50) ** (1 / n);
  const fattoreResa = (mandata, salto, ti, n) => { const d = mandata - salto / 2 - ti; return d > 0 ? (d / 50) ** n : 0; };
  // elementi in più perché una stanza (carico e rese in W) stia al caldo con quella mandata; Infinity se l'acqua è troppo fredda
  const elementiInPiu = (r, mandata, salto, ti, n) => { const f = fattoreResa(mandata, salto, ti, n), manca = r.carico - r.resa * f; return manca <= 1e-9 ? 0 : f > 0 ? Math.ceil(manca / (r.elemento * f) - 1e-9) : Infinity; };
  // ΔT medio a progetto dalla prova in un giorno freddo: il carico del giorno di prova, in quota di quello di progetto, dà l'esponente
  function daProva(o) { const phi = (o.tZero + o.tiProva - o.ti - o.teProva) / (o.tZero - o.tProgetto), d = o.mandata - o.salto / 2 - o.tiProva; return { phi, dt: d / phi ** (1 / o.n), salto: o.salto / phi }; }
  // mandata necessaria alla quota di carico phi; tangente nel punto di progetto: la retta che non sta mai sotto la curva vera
  const mandataPhi = (phi, c) => c.ti + c.dt * phi ** (1 / c.n) + c.salto * phi / 2;
  const rettaCentralina = (c) => ({ freddo: mandataPhi(1, c), mite: c.ti + c.dt + c.salto / 2 - (c.dt / c.n + c.salto / 2) });
  // mandata di progetto se la dispersione scende a una quota r di quella di oggi (stessi radiatori, stessa portata)
  const mandataIsolata = (r, c) => c.ti + c.dt * r ** (1 / c.n) + c.salto * r / 2;
  // un anno con la stessa casa (un serbatoio di calore, costante di tempo tau) e tre modi di tenerla: il carico è in quota di quello di
  // progetto; fuori orario la temperatura voluta scende di calo gradi (Infinity = spento). Ripresa con al massimo la potenza di progetto.
  function gestione(P, c, o) {
    const e = Math.exp(-1 / o.tau), D = o.tZero - o.tProgetto, rif = o.cop; let T = c.ti, calore = 0, el = 0, acqua = 0, freddo = 0, uso = 0;
    for (let i = 0; i < P.n; i++) {
      const te = P.te[i]; if (!fin(te)) continue; if (!P.acceso[i]) { T = c.ti; continue; }
      const h = P.ora[i], dentro = o.da < o.a ? h >= o.da && h < o.a : h >= o.da || h < o.a, voluta = dentro ? c.ti : c.ti - o.calo, base = te + c.ti - o.tZero, libera = base + (T - base) * e;
      const q = libera < voluta ? Math.min(Math.max(1, (o.tZero - te) / D), ((voluta - T * e) / (1 - e) - base) / D) : 0, eq = base + q * D; T = Math.min(c.ti, eq + (T - eq) * e);
      if (q > 0) { const tw = Math.max(28, mandataPhi(q, c)), k = netto(limita(rif * rapporto(te, tw)), P.perd[i]); calore += q; el += q / k; acqua += q * tw; }
      if (dentro && P.q[i] > 0) { uso++; if (T < c.ti - 1) freddo++; }
    }
    return { calore, el, scop: el > 0 ? calore / el : null, acqua: calore > 0 ? acqua / calore : null, freddo, uso };
  }
  const radiatori = {
    n: 2, id: "radiatori", titolo: "Radiatori: quanto calda l'acqua", clima: true,
    domanda: "Che temperatura dell'acqua serve ai radiatori che hai, quale curva impostare sulla centralina e quanti elementi aggiungere per scendere.",
    gruppi: [
      { titolo: "Edificio", campi: [N("ti", "T in casa [°C]", 20, 15, 25, 1), ...gruppoCarico(1).campi.slice(1)] },
      { titolo: "Come conosci i radiatori", campi: [S("modo", "Dato di partenza", [["stanze", "Resa dei radiatori, stanza per stanza"], ["prova", "Prova fatta in un giorno freddo"]], "stanze"), N("esponente", "Esponente del radiatore", 1.3, 1, 1.6, 2, { aiuto: "Dalla scheda del radiatore; spesso vicino a 1,3." }), N("salto", "Mandata − ritorno con il freddo di progetto [K]", 10, 2, 25, 0, { se: (v) => v.modo === "stanze" })] },
      { titolo: "Stanze", se: (v) => v.modo === "stanze", nota: "I valori sono un esempio. La resa di catalogo è quella con acqua media 50 °C sopra l'aria: se la scheda la dà a un altro salto, va riportata a 50.",
        campi: [R("stanze", "Dispersione e radiatori di ogni stanza", [{ k: "nome", et: "Stanza", tipo: "testo" }, { k: "carico", et: "Dispersione a progetto [W]", tipo: "num", min: 10, max: 1e6, dec: 0 }, { k: "resa", et: "Resa di catalogo a ΔT 50 [W]", tipo: "num", min: 10, max: 1e6, dec: 0 }, { k: "elemento", et: "Resa di un elemento [W]", tipo: "num", min: 5, max: 5000, dec: 0 }],
          [["Soggiorno", 2200, 3600, 120], ["Cucina", 900, 1500, 120], ["Camera", 1100, 1900, 120], ["Bagno", 700, 800, 100]], { max: 40 })] },
      { titolo: "Prova in un giorno freddo", se: (v) => v.modo === "prova", nota: "Abbassa la mandata finché la casa resta appena in temperatura, con le valvole aperte e l'impianto acceso tutto il giorno. Scrivi le medie di quelle ore.",
        campi: [N("te_prova", "T esterna media [°C]", 4, -25, 15, 1), N("tw_prova", "Mandata [°C]", 45, 22, 85, 1), N("salto_prova", "Mandata − ritorno [K]", 6, 0.5, 25, 1), N("ti_prova", "T in casa [°C]", 20, 14, 26, 1)] },
      { titolo: "Obiettivo", campi: [N("obiettivo", "Mandata massima che vorresti [°C]", 50, 28, 80, 0), N("cop", "COP di targa della pompa a 7/35", 4.3, 1.5, 8, 2), N("isolata", "Dispersione dopo l'isolamento [% di oggi]", 70, 10, 100, 0, { aiuto: "Esempio: quanto resta dopo cappotto o finestre nuove." })] },
      { titolo: "Continuo o a orari", campi: [N("da", "Acceso dalle ore", 6, 0, 23, 0), N("a", "alle ore", 22, 1, 24, 0), N("tau", "Costante di tempo della casa [ore]", 50, 5, 400, 0, { aiuto: "20–40 leggera, 50–100 in muratura, oltre 100 pesante e isolata. Ipotesi di EuGEnio." }), N("p_el", "Prezzo dell'elettricità [€/kWh]", null, 0.01, 2, 3, { facoltativo: true, se: (v) => v.modo === "stanze" })] },
    ],
    calcola(v, x) {
      if (v.t_zero <= v.t_progetto + 2) return { errore: ERR_T };
      if (v.da === v.a) return { errore: "L'ora di accensione e quella di spegnimento sono uguali." };
      if (v.ti < v.t_zero) return { errore: "La temperatura in casa non può essere più bassa di quella sopra cui non serve calore." };
      const n = v.esponente; let c, stanze = null, peggio = null;
      if (v.modo === "prova") {
        const p = daProva({ tZero: v.t_zero, tProgetto: v.t_progetto, ti: v.ti, teProva: v.te_prova, mandata: v.tw_prova, salto: v.salto_prova, tiProva: v.ti_prova, n });
        if (p.phi < 0.2) return { errore: "La prova è stata fatta in un giorno troppo mite: serve almeno un quinto del carico di progetto." };
        if (v.tw_prova - v.salto_prova / 2 - v.ti_prova <= 1) return { errore: "L'acqua della prova è troppo vicina alla temperatura di casa: controlla mandata, salto e temperatura interna." };
        c = { ti: v.ti, dt: p.dt, salto: p.salto, n, phiProva: p.phi };
      } else {
        if (!v.stanze.length) return { errore: "Scrivi almeno una stanza." };
        stanze = v.stanze.map((r) => ({ ...r, tm: acquaMedia(r.carico, r.resa, v.ti, n) })); peggio = stanze.reduce((a, b) => (b.tm > a.tm ? b : a)); c = { ti: v.ti, dt: peggio.tm - v.ti, salto: v.salto, n };
      }
      const T = mandataPhi(1, c), retta = rettaCentralina(c), q = B.carico(x.serie.t, x.ore, { picco: 1, tProgetto: v.t_progetto, tZero: v.t_zero, mesi: STAGIONI[v.mesi] });
      const soglie = [...new Set([35, 40, 45, 50, 55, 60, 65, v.obiettivo])].sort((a, b) => a - b), ore = soglie.map(() => 0), en = soglie.map(() => 0); let tot = 0, E = 0;
      const perT = new Map(); for (let i = 0; i < q.length; i++) { if (!(q[i] > 0)) continue; tot++; E += q[i]; const k = Math.round(q[i] * 500); perT.set(k, (perT.get(k) || 0) + 1); }
      if (!tot) return { errore: ERR_ZERO };
      for (const [k, m] of perT) { const phi = k / 500, w = mandataPhi(phi, c); soglie.forEach((s, j) => { if (w <= s + 1e-9) { ore[j] += m; en[j] += m * phi; } }); }
      // temperatura esterna sotto cui quella mandata non basta più
      const sotto = (s) => { if (mandataPhi(1.5, c) <= s) return -Infinity; let a = 0, b = 1.5; for (let i = 0; i < 40; i++) { const m = (a + b) / 2; if (mandataPhi(m, c) <= s) a = m; else b = m; } return v.t_zero - a * (v.t_zero - v.t_progetto); };
      const acqua = (fun) => { const r = B.simulaPdc({ t: x.serie.t, ur: x.serie.ur, p: x.serie.p, q, kw: 10, cop: v.cop, acqua: fun }); return r.scop; }, phiDi = (te) => Math.max(0, Math.min(1.5, (v.t_zero - te) / (v.t_zero - v.t_progetto)));
      const PG = profilo(x.serie, x.ore, { ...v, picco: 1, mandata: 45 }); PG.ora = x.ore.ora; const modi = [["Acceso sempre", 0], ["Un grado in meno fuori orario", 1], ["Spento fuori orario", Infinity]].map(([n, calo]) => ({ n, ...gestione(PG, c, { da: v.da, a: v.a, calo, tau: v.tau, cop: v.cop, tZero: v.t_zero, tProgetto: v.t_progetto }) }));
      const Tiso = mandataIsolata(v.isolata / 100, c), kwTot = stanze ? stanze.reduce((a, b) => a + b.carico, 0) / 1000 : null, costoEl = kwTot !== null && v.p_el !== null, menoEl = modi.reduce((a, b) => (b.el < a.el ? b : a));
      const saltoOb = c.salto, dtOb = v.obiettivo - saltoOb / 2 - v.ti, c2 = { ...c, dt: Math.min(c.dt, dtOb) }, fattibile = dtOb > 2, k = soglie.indexOf(v.obiettivo), gia = T <= v.obiettivo + 1e-9;
      const scop = acqua((te) => Math.max(28, mandataPhi(phiDi(te), c))), scopFissa = acqua(() => Math.max(28, T)), scopOb = fattibile && !gia ? acqua((te) => Math.max(28, mandataPhi(phiDi(te), c2))) : null;
      const punti = []; for (let te = Math.ceil(v.t_progetto); te < v.t_zero; te += 1) punti.push(te); if (!punti.length || punti[0] > v.t_progetto) punti.unshift(v.t_progetto);
      const retta1 = (te) => retta.freddo + (retta.mite - retta.freddo) * (te - v.t_progetto) / (v.t_zero - v.t_progetto), passo = Math.max(1, Math.round(punti.length / 9)), agg = stanze ? stanze.map((r) => elementiInPiu(r, v.obiettivo, v.salto, v.ti, n)) : null, totEl = agg ? agg.reduce((a, b) => a + b, 0) : null, piu = fattibile && !gia ? (c.dt / dtOb) ** n - 1 : 0;
      const daFare = gia ? `I radiatori bastano già con l'obiettivo di ${fmt(v.obiettivo)} °C.` : !fattibile ? `Con acqua a ${fmt(v.obiettivo)} °C questi radiatori non possono scaldare: serve un obiettivo più alto.` : agg ? `Per scendere a ${fmt(v.obiettivo)} °C servono ${fmt(totEl)} elementi in più.` : `Per scendere a ${fmt(v.obiettivo)} °C serve il ${fmt(100 * piu)} % di radiatori in più.`;
      return {
        frase: `Con il freddo di progetto serve acqua a ${fmt(T)} °C${peggio ? `: decide la stanza «${peggio.nome || "senza nome"}»` : ""}. ${daFare}`,
        cifre: [{ v: T, dec: 0, u: "°C", et: "mandata con il freddo di progetto", nota: `ritorno a ${fmt(T - c.salto)} °C${v.isolata < 100 ? `; ${fmt(Tiso)} °C se la dispersione scende al ${fmt(v.isolata)} %` : ""}` }, { v: 100 * ore[k] / tot, dec: 0, u: "%", et: `delle ore bastano ${fmt(v.obiettivo)} °C`, nota: "con i radiatori di oggi" },
          ...(agg ? [{ v: fattibile || gia ? totEl : "non basta", u: fattibile || gia ? "elementi" : "", et: `da aggiungere per ${fmt(v.obiettivo)} °C` }] : [{ v: fattibile || gia ? 100 * piu : "non basta", dec: 0, u: fattibile || gia ? "%" : "", et: `di radiatori in più per ${fmt(v.obiettivo)} °C` }]),
          { v: scop, dec: 2, et: "SCOP con la curva climatica", nota: `${fmt(scopFissa, 2)} con l'acqua sempre a ${fmt(Math.max(28, T))} °C` }, ...(scopOb ? [{ v: scopOb, dec: 2, et: `SCOP con la curva fino a ${fmt(v.obiettivo)} °C` }] : [])],
        avvisi: [...(T > 55 ? [{ testo: `A ${fmt(T)} °C molte pompe di calore non arrivano, o rendono poco: prima di comprare aggiungi elementi dove mancano, oppure isola.`, grave: true }] : []),
          ...(peggio && stanze.length > 1 && stanze.filter((r) => r.tm > v.ti + 0.85 * c.dt).length === 1 && T > 40 ? [{ testo: `Una stanza sola («${peggio.nome || "senza nome"}») alza l'acqua di tutta la casa: ingrandire quel radiatore è la spesa che rende di più.` }] : []),
          ...(c.phiProva && c.phiProva < 0.5 ? [{ testo: `La prova copre solo il ${fmt(100 * c.phiProva)} % del carico di progetto: ripetila in un giorno più freddo.` }] : []),
          { testo: `Da copiare nella centralina: ${fmt(retta.freddo)} °C di acqua con ${fmt(v.t_progetto)} °C fuori e ${fmt(retta.mite)} °C con ${fmt(v.t_zero)} °C fuori. Se hai freddo alza di 2 °C, se hai caldo abbassa.` }],
        grafici: [{ titolo: "Curva climatica", tipo: "linee", x: punti, serie: [{ nome: "acqua necessaria", y: punti.map((te) => mandataPhi(phiDi(te), c)) }, { nome: "retta per la centralina", y: punti.map(retta1), tratto: "6 4", colore: 2 }, { nome: "obiettivo", y: punti.map(() => v.obiettivo), tratto: "2 4", colore: 6 }], assex: "temperatura esterna [°C]", assey: "mandata [°C]", zero: false },
          { titolo: "Ore in cui l'acqua basta", tipo: "barre", x: soglie.map((s) => `${fmt(s)} °C`), serie: [{ nome: "ore di riscaldamento coperte", y: ore.map((o) => 100 * o / tot) }], assex: "mandata massima", assey: "%" }],
        tabelle: [...(stanze ? [{ titolo: "Stanza per stanza", testa: ["Stanza", "Acqua necessaria [°C]", `Resa a ${fmt(v.obiettivo)} °C [W]`, "Dispersione [W]", "Elementi da aggiungere"], dec: [null, 0, 0, 0, 0], righe: stanze.map((r, i) => [r.nome || "—", r.tm + c.salto / 2, r.resa * fattoreResa(v.obiettivo, v.salto, v.ti, n), r.carico, agg[i] === Infinity ? "non basta" : agg[i]]) }] : []),
          { titolo: "Quanto tempo basta un'acqua più fredda", testa: ["Mandata massima [°C]", "Ore coperte [%]", "Calore coperto [%]", "Non basta sotto [°C esterni]"], dec: [0, 0, 0, 1], righe: soglie.map((s, j) => { const t = sotto(s); return [fmt(s), 100 * ore[j] / tot, 100 * en[j] / E, t === -Infinity ? "basta sempre" : t]; }) },
          { titolo: "Acceso sempre o a orari", testa: ["Gestione", "Calore [%]", "Acqua media [°C]", "SCOP", "Elettricità [%]", ...(kwTot !== null ? ["Elettricità [kWh/anno]"] : []), ...(costoEl ? ["Spesa [€/anno]"] : []), "Ore d'uso con più di 1 °C in meno"], dec: [null, 0, 0, 2, 0, ...(kwTot !== null ? [0] : []), 0, 0],
            righe: modi.map((m) => [m.n, 100 * m.calore / modi[0].calore, m.acqua, m.scop, 100 * m.el / modi[0].el, ...(kwTot !== null ? [m.el * kwTot / x.anni] : []), ...(costoEl ? [m.el * kwTot / x.anni * v.p_el] : []), m.freddo / x.anni]), nota: `Con questi dati consuma meno: ${menoEl.n.toLowerCase()}. Non è una regola: sempre acceso vuol dire acqua meno calda e SCOP più alto, ma più calore disperso.` },
          { titolo: "Curva da copiare", testa: ["T esterna [°C]", "Acqua necessaria [°C]", "Retta per la centralina [°C]"], dec: [0, 1, 1], righe: punti.filter((_, i) => i % passo === 0).map((te) => [fmt(te, te % 1 ? 1 : 0), mandataPhi(phiDi(te), c), retta1(te)]) }],
      };
    },
    metodo: ["Resa del radiatore = resa di catalogo · (ΔT / 50) elevato all'esponente, con ΔT = temperatura media dell'acqua − temperatura della stanza. Da qui si ricava l'acqua che serve a ogni stanza; comanda la stanza che la chiede più calda.",
      "Il carico cresce in linea retta con il freddo. Con portata fissa anche il salto fra mandata e ritorno scende insieme al carico.",
      "La curva vera è un arco, le centraline usano spesso una retta: qui la retta è la tangente nel punto di progetto, l'unica che non lascia mai freddo a metà stagione.",
      "Elementi da aggiungere = potenza che manca con l'acqua voluta, divisa per la resa di un elemento con quella stessa acqua, arrotondata in su.",
      "Acceso sempre o a orari: la casa è un solo serbatoio di calore con la costante di tempo indicata; alla ripresa i radiatori danno al massimo la potenza di progetto e l'acqua sale di conseguenza.",
      "Con la prova in un giorno freddo si passa al freddo di progetto con lo stesso esponente: ΔT di progetto = ΔT della prova / (quota di carico) elevata a 1/esponente."],
    limiti: ["Le stanze sono calcolate alla stessa temperatura interna e con l'impianto acceso in continuo: chi spegne di notte ha bisogno di acqua più calda al mattino (vedi la tabella a orari, che ipotizza una ripresa veloce: una più lenta e anticipata consuma meno).", "La resa cala con tende, mobili davanti e copriradiatori.", "La dispersione delle stanze non è il carico termico di norma: se hai il progetto, usa quello."],
    fonti: [["Prova dei radiatori e resa a ΔT 50: UNI EN 442", null], FONTE_FISICA],
  };

  // ------------------------------------------------------------------ 3. confronto fra taglie
  // P = profilo(); m = { kw, cop, pmin, freddo } (freddo = kW veri dichiarati alla T di progetto con quell'acqua, facoltativo)
  const correzione = (te, k, tp) => (k === 1 ? 1 : te >= 7 ? 1 : te <= tp ? k : 1 + (k - 1) * (7 - te) / Math.max(0.1, 7 - tp));
  const kFreddo = (m, tp, mandata) => (fin(m.freddo) && m.freddo > 0 ? m.freddo / (m.kw * B.potenzaRel(tp, mandata)) : 1);
  function provaTaglia(P, m, o) {
    const k = kFreddo(m, o.t_progetto, o.mandata); let calore = 0, el = 0, int = 0, oreInt = 0, oreMin = 0, intMax = 0, ore = 0;
    for (let i = 0; i < P.n; i++) {
      const q = P.q[i]; if (!(q > 0)) continue; ore++;
      const te = P.te[i], tw = P.tw[i], cop = limita(m.cop * rapporto(te, tw)), b = P.perd[i] * (1 - 1 / cop), cap = m.kw * B.potenzaRel(te, tw) * correzione(te, k, o.t_progetto) * (1 - b), d = Math.min(q, cap);
      const cicli = m.pmin > 0 && d < m.pmin ? B.caricoParziale(d / m.pmin, { tipo: "gradini", n: 1 }) : 1;
      calore += d; el += d / (cop * (1 - b) * cicli); int += q - d; if (q - d > 1e-3 * q) oreInt++; if (q - d > intMax) intMax = q - d; if (m.pmin > 0 && d < m.pmin) oreMin++;
    }
    return { calore, el, int, oreInt, oreMin, ore, intMax, scop: el > 0 ? calore / el : null, copertura: calore + int > 0 ? calore / (calore + int) : 1 };
  }
  // temperatura in casa senza integrazione: C·dT/dt = potenza + apporti − H·(Ti − te); apporti = quelli che portano da t_zero a ti.
  // Passo esatto di un'ora; sopra ti non accumula (prudente); nei mesi spenti non si conta
  function temperaturaCasa(P, m, o) {
    const H = o.picco / (o.t_zero - o.t_progetto), e = Math.exp(-1 / o.tau), k = kFreddo(m, o.t_progetto, o.mandata); let T = o.ti, min = o.ti, sotto = 0;
    for (let i = 0; i < P.n; i++) {
      const te = P.te[i]; if (!fin(te)) continue; if (!P.acceso[i]) { T = o.ti; continue; }
      const base = te + o.ti - o.t_zero; let pot = 0;
      if (base + (T - base) * e < o.ti) { const tw = P.tw[i], cop = limita(m.cop * rapporto(te, tw)), cap = m.kw * B.potenzaRel(te, tw) * correzione(te, k, o.t_progetto) * (1 - P.perd[i] * (1 - 1 / cop)); pot = Math.min(cap, ((o.ti - T * e) / (1 - e) - base) * H); }
      const eq = base + pot / H; T = Math.min(o.ti, eq + (T - eq) * e); if (T < min) min = T; if (T < o.soglia - 1e-6) sotto++;
    }
    return { min, sotto };
  }
  // potenza di targa che serve secondo tre criteri, per una macchina con quel COP
  function criteri(P, cop, o, anni, perdita) {
    const resa = (te, tw, p) => { const c = limita(cop * rapporto(te, tw)); return B.potenzaRel(te, tw) * (1 - p * (1 - 1 / c)); };
    const picco = o.picco / resa(o.t_progetto, B.curvaAcqua(o.t_progetto, { mandata: o.mandata, tProgetto: o.t_progetto }), perdita(o.t_progetto)); let giorno = 0;
    for (let g = 0; (g + 1) * 24 <= P.n; g++) { let q = 0, r = 0; for (let i = g * 24; i < (g + 1) * 24; i++) if (fin(P.te[i])) { q += P.q[i]; r += resa(P.te[i], P.tw[i] || 28, P.perd[i]); } if (r > 0 && q / r > giorno) giorno = q / r; }
    let a = 0, b = Math.max(picco, giorno) * 2.5; for (let i = 0; i < 11; i++) { const m = (a + b) / 2; if (temperaturaCasa(P, { kw: m, cop }, o).sotto / anni <= o.ammesse) b = m; else a = m; }
    return { picco, giorno, ora: b };
  }
  const taglie = {
    n: 3, id: "taglie", titolo: "Quale taglia: confronto", clima: true,
    domanda: "Quale potenza basta davvero nel tuo comune, quanto lavora sotto il minimo e quanta integrazione serve, per più macchine insieme.",
    gruppi: [
      gruppoCarico(8),
      { titolo: "Casa e acqua", campi: [N("mandata", "Acqua con il freddo di progetto [°C]", 45, 25, 75, 0), N("ti", "T in casa [°C]", 20, 16, 25, 1), N("soglia", "T minima accettata [°C]", 19, 10, 24.5, 1), N("tau", "Costante di tempo [ore]", 50, 5, 400, 0, { aiuto: "Ore in cui la casa spenta perde circa due terzi del salto con l'esterno: 20–40 leggera, 50–100 in muratura, oltre 100 pesante e isolata. Ipotesi di EuGEnio." }), N("ammesse", "Ore l'anno ammesse sotto la minima", 10, 0, 500, 0)] },
      { titolo: "Macchine", nota: "I valori sono un esempio: copia quelli delle schede tecniche. Usa la potenza massima, non quella a carico parziale. La potenza vera nel freddo, se la scheda la dà alla tua temperatura di progetto e con la tua acqua, è meglio della stima.",
        campi: [R("macchine", "Taglie da confrontare", [{ k: "nome", et: "Nome", tipo: "testo" }, { k: "kw", et: "Potenza massima a 7/35 [kW]", tipo: "num", min: 0.5, max: 5000, dec: 1 }, { k: "cop", et: "COP a 7/35", tipo: "num", min: 1.5, max: 8, dec: 2 }, { k: "pmin", et: "Potenza minima [kW]", tipo: "num", min: 0, max: 5000, dec: 1, facoltativo: true }, { k: "freddo", et: "Potenza vera nel freddo [kW]", tipo: "num", min: 0.1, max: 5000, dec: 1, facoltativo: true }, { k: "costo", et: "Costo installata [€]", tipo: "num", min: 0, max: 1e7, dec: 0, facoltativo: true }],
          [["A", 6, 4.6, 1.8, null, null], ["B", 8, 4.6, 2.4, null, null], ["C", 10, 4.5, 3, null, null], ["D", 12, 4.4, 3.6, null, null], ["E", 14, 4.3, 4.2, null, null], ["F", 16, 4.3, 4.8, null, null]], { max: 8 })] },
      { titolo: "Integrazione e prezzi", nota: "Facoltativi: senza prezzi si vede solo l'energia.", campi: [S("integrazione", "Quando non basta", [["resistenza", "resistenza elettrica"], ["caldaia", "caldaia a gas"]], "resistenza"), N("rend", "Rendimento della caldaia [%]", 95, 50, 110, 0, { se: (v) => v.integrazione === "caldaia", aiuto: "Sul potere calorifico inferiore." }), N("p_el", "Prezzo dell'elettricità [€/kWh]", null, 0.01, 2, 3, { facoltativo: true }), N("p_gas", "Prezzo del gas [€/Smc]", null, 0.05, 10, 3, { facoltativo: true, se: (v) => v.integrazione === "caldaia" }), N("durata", "Anni per il costo totale", 15, 1, 30, 0)] },
    ],
    calcola(v, x) {
      if (v.t_zero <= v.t_progetto + 2) return { errore: ERR_T };
      if (!v.macchine.length) return { errore: "Scrivi almeno una macchina." };
      if (v.soglia > v.ti - 0.2) return { errore: "La temperatura minima accettata deve stare sotto quella di casa." };
      if (v.ti < v.t_zero) return { errore: "La temperatura in casa non può essere più bassa di quella sopra cui non serve calore." };
      const male = v.macchine.findIndex((m) => m.pmin > m.kw); if (male >= 0) return { errore: `Riga ${male + 1}: la potenza minima supera quella massima.` };
      const P = profilo(x.serie, x.ore, v), reale = x.serieReale && x.serieReale !== x.serie, PR = reale ? profilo(x.serieReale, x.oreReali, v) : P, anniR = reale ? Math.max(0.1, x.serieReale.t.length / 8766) : x.anni, br = brinaMedia(P), caldaia = v.integrazione === "caldaia";
      if (!P.q.some((q) => q > 0)) return { errore: ERR_ZERO };
      const acqua = (te) => B.curvaAcqua(te, { mandata: v.mandata, tProgetto: v.t_progetto }), carico = (te) => Math.max(0, Math.min(1.5, (v.t_zero - te) / (v.t_zero - v.t_progetto))) * v.picco;
      const conBrina = brinaMedia(PR), resa = (m, te) => { const tw = acqua(te), c = limita(m.cop * rapporto(te, tw)); return m.kw * B.potenzaRel(te, tw) * correzione(te, kFreddo(m, v.t_progetto, v.mandata), v.t_progetto) * (1 - br(te) * (1 - 1 / c)); };
      const C = criteri(PR, v.macchine[0].cop, v, anniR, conBrina), prezzi = v.p_el !== null && (!caldaia || v.p_gas !== null);
      const M = v.macchine.map((m, i) => {
        const r = provaTaglia(P, m, v), t = temperaturaCasa(PR, m, v); let biv = null; for (let te = v.t_zero; te >= v.t_progetto - 15; te -= 0.1) if (carico(te) > resa(m, te)) { biv = te; break; }
        const a = x.anni, spesa = prezzi ? (r.el * v.p_el + (caldaia ? r.int / (v.rend / 100) / PCI * v.p_gas : r.int * v.p_el)) / a : null;
        const meseMin = new Array(12).fill(0); if (m.pmin > 0) for (let j = 0; j < P.n; j++) if (P.q[j] > 0 && P.q[j] < m.pmin) meseMin[x.ore.mese[j] - 1]++;
        return { m, meseMin, sopra: m.pmin > 0 ? v.t_zero - m.pmin / v.picco * (v.t_zero - v.t_progetto) : null, nome: m.nome || `${i + 1}`, r, t, biv, freddo: resa(m, v.t_progetto), sotto: t.sotto / anniR, spesa, totale: spesa !== null && m.costo !== null ? m.costo + spesa * v.durata : null };
      });
      const vanno = M.filter((y) => y.sotto <= v.ammesse), ok = vanno.length ? vanno.reduce((a, b) => (b.m.kw < a.m.kw ? b : a)) : null, conTot = M.filter((y) => y.totale !== null), best = conTot.length > 1 ? conTot.reduce((a, b) => (b.totale < a.totale ? b : a)) : null, rif = ok || M.reduce((a, b) => (b.m.kw > a.m.kw ? b : a));
      const NOMI_MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre"], piuMin = rif.meseMin.map((h, j) => [h, NOMI_MESI[j]]).sort((a, b) => b[0] - a[0]).slice(0, 2).map((y) => y[1]), prima = (q) => { const y = [...M].sort((a, b) => a.m.kw - b.m.kw).find((z) => z.r.copertura >= q); return y ? `«${y.nome}»` : "nessuna"; };
      const ordinate = [...M].sort((a, b) => a.m.kw - b.m.kw), scelte = [...new Set([ordinate[0], rif, ordinate[ordinate.length - 1]])], xs = []; for (let te = Math.floor(v.t_progetto - 3); te <= v.t_zero; te++) xs.push(te);
      return {
        frase: ok ? `La più piccola che basta è «${ok.nome}» da ${fmt(ok.m.kw, 1)} kW: nel freddo di progetto ne dà ${fmt(ok.freddo, 1)} e copre il ${fmt(100 * ok.r.copertura, 1)} % del calore.` : `Nessuna di queste macchine tiene la casa sopra ${fmt(v.soglia, 1)} °C senza integrazione: serve una taglia più grande o un aiuto nelle ore fredde.`,
        cifre: [{ v: C.ora, dec: 1, u: "kW", et: "di targa: basta ora per ora", nota: `casa sopra ${fmt(v.soglia, 1)} °C, salvo ${fmt(v.ammesse)} ore l'anno` }, { v: C.giorno, dec: 1, u: "kW", et: "di targa: media del giorno peggiore" }, { v: C.picco, dec: 1, u: "kW", et: "di targa: picco di progetto senza aiuti" },
          { v: rif.r.scop, dec: 2, et: `SCOP di «${rif.nome}»` }, { v: 100 * rif.r.oreMin / rif.r.ore, dec: 0, u: "%", et: `delle ore «${rif.nome}» sta sotto il minimo`, nota: "si accende e si spegne" }],
        avvisi: [...(rif.r.oreMin / rif.r.ore > 0.5 ? [{ testo: `«${rif.nome}» lavora più di metà delle ore sotto la potenza minima, soprattutto in ${piuMin.join(" e ")}: serve acqua a sufficienza nell'impianto, oppure una macchina che scende di più.` }] : []),
          ...(best && best !== rif ? [{ testo: `Contando acquisto ed energia per ${fmt(v.durata)} anni costa meno «${best.nome}»: ${euro(best.totale)} €.` }] : []), { testo: "Conto di massima: non sostituisce il carico termico di norma. I kW di targa dei tre criteri usano il COP della prima riga." }],
        grafici: [{ titolo: "Calore che serve e potenza vera", tipo: "linee", x: xs, serie: [{ nome: "calore che serve", y: xs.map(carico), tratto: "6 4", colore: 6 }, ...scelte.map((y, i) => ({ nome: `${y.nome} (${fmt(y.m.kw, 1)} kW di targa)`, y: xs.map((te) => resa(y.m, te)), colore: i + 1 }))], assex: "temperatura esterna [°C]", assey: "kW" },
          { titolo: "Ore fuori campo", tipo: "barre", x: M.map((y) => `${y.nome} ${fmt(y.m.kw)} kW`), serie: [{ nome: "sotto il minimo", y: M.map((y) => y.r.oreMin / x.anni), colore: 2 }, { nome: "con integrazione", y: M.map((y) => y.r.oreInt / x.anni), colore: 1 }], assey: "ore/anno" }],
        tabelle: [{ titolo: "Che cosa fa ogni macchina", testa: ["Macchina", "Targa [kW]", "Vera nel freddo [kW]", "Bivalenza [°C]", "Calore coperto [%]", "Ore con integrazione", "Ore sotto il minimo", "A intermittenza sopra [°C]", "SCOP"], dec: [null, 1, 1, 1, 1, 0, 0, 1, 2], righe: M.map((y) => [y.nome, y.m.kw, y.freddo, y.biv === null ? "basta sempre" : y.biv, 100 * y.r.copertura, y.r.oreInt / x.anni, y.r.oreMin / x.anni, y.sopra, y.r.scop]), nota: `La più piccola che copre almeno il 95 % del calore: ${prima(0.95)}; quella che copre tutto: ${prima(0.99995)}. Bivalenza: la temperatura esterna sotto cui la macchina da sola non basta. Le ore sotto il minimo sono un indice, non il numero di accensioni.` },
          { titolo: "Temperatura in casa senza integrazione", testa: ["Macchina", "Minima in casa [°C]", `Ore l'anno sotto ${fmt(v.soglia, 1)} °C`, "Basta?"], dec: [null, 1, 0], righe: M.map((y) => [y.nome, y.t.min, y.sotto, y.sotto <= v.ammesse ? "sì" : "no"]), nota: reale ? "Calcolata sugli anni veri, non sull'anno tipo, che smussa le ondate di freddo." : undefined },
          { titolo: prezzi ? "Energia e costo all'anno" : "Energia all'anno", testa: ["Macchina", "Elettricità della pompa [kWh]", "Integrazione [kWh]", "Aiuto massimo [kW]", ...(prezzi ? ["Spesa [€/anno]"] : []), ...(conTot.length ? [`Totale in ${fmt(v.durata)} anni [€]`] : [])], dec: [null, 0, 0, 1, 0, 0], righe: M.map((y) => [y.nome, y.r.el / x.anni, y.r.int / x.anni, y.r.intMax, ...(prezzi ? [y.spesa] : []), ...(conTot.length ? [y.totale] : [])]) }],
      };
    },
    metodo: ["Potenza vera = potenza di targa, meno il 2,2 % per ogni grado d'aria sotto 7 °C e lo 0,5 % per ogni grado d'acqua sopra 35 °C, meno il calore speso per sbrinare (calcolato dall'umidità). Se scrivi la potenza vera nel freddo, la stima passa per quel punto.",
      "Tre criteri. Picco: la macchina copre da sola la potenza di progetto. Giorno medio: copre in media il giorno peggiore della serie. Ora per ora: la casa, con la sua inerzia, non scende sotto la temperatura minima più delle ore ammesse.",
      "Casa: un solo serbatoio di calore. In ogni ora la temperatura si avvicina a quella di equilibrio con la costante di tempo indicata. Il calore in eccesso non si accumula: è una scelta prudente.",
      "Sotto la potenza minima la macchina si accende e si spegne: la resa cala fino al 15 %. SCOP = calore della pompa diviso elettricità della pompa, senza integrazione."],
    limiti: ["La casa è un volume unico: una stanza esposta può avere più freddo della media.", "Nessuna ripresa dopo lo spegnimento notturno: chi attenua molto ha bisogno di più potenza al mattino.", "L'acqua calda sanitaria non è compresa."],
    fonti: [FONTE_FISICA],
  };

  // ------------------------------------------------------------------ 4. passaggio alla caldaia
  // rendimento della caldaia dalla temperatura di ritorno: retta fra 30 e 60 °C, costante fuori
  const rendCaldaia = (tr, c) => c.r30 + (c.r60 - c.r30) * Math.max(0, Math.min(1, (tr - 30) / 30));
  // COP sotto cui costa meno il gas: prezzi in €/kWh elettrico e €/Smc, rendimento 0–1 sul PCI
  const copPareggio = (pEl, pGas, rend) => pEl * rend * PCI / pGas;
  // un'ora con carico q, in tre modi: sola caldaia; sola pompa (null se non basta); pompa sul ritorno e caldaia per il resto
  function oraIbrida(te, q, tw, perd, o) {
    const S0 = o.salto * q / o.picco, tr = tw - S0, sola = q / rendCaldaia(tr, o), cop = (w) => netto(limita(o.cop * rapporto(te, w)), perd), cap = (w) => { const c = limita(o.cop * rapporto(te, w)); return o.kw * B.potenzaRel(te, w) * (1 - perd * (1 - 1 / c)); };
    if (fin(o.limite) && te < o.limite || tr >= o.twMax) return { sola, pompa: null, el: 0, gas: sola, d: 0 };
    const pompa = tw <= o.twMax && cap(tw) >= q ? q / cop(tw) : null; if (pompa !== null) return { sola, pompa, el: pompa, gas: 0, d: q };
    const mass = S0 > 1e-9 ? q * Math.min(1, (o.twMax - tr) / S0) : q; let d = Math.min(mass, cap(Math.min(tw, o.twMax))), ti = tr + S0 * d / q; d = Math.min(mass, cap(ti)); ti = tr + S0 * d / q;
    return { sola, pompa: null, el: d / cop(ti), gas: (q - d) / rendCaldaia(ti, o), d };
  }
  function ibrido(P, o) {
    const NB = 121, z = () => new Float64Array(NB), b = { ore: z(), q: z(), sola: z(), aEl: z(), aGas: z(), aD: z(), pEl: z(), pGas: z(), pD: z() }, H = new Array(P.n); let calore = 0;
    for (let i = 0; i < P.n; i++) {
      const q = P.q[i]; if (!(q > 0)) continue; const h = oraIbrida(P.te[i], q, P.tw[i], P.perd[i], o), k = Math.max(0, Math.min(NB - 1, Math.floor((P.te[i] + 30) * 2 + 1e-4))); H[i] = h; calore += q;   // la tolleranza copre le temperature in singola precisione
      b.ore[k]++; b.q[k] += q; b.sola[k] += h.sola; if (h.pompa === null) b.aGas[k] += h.sola; else { b.aEl[k] += h.pompa; b.aD[k] += q; } b.pEl[k] += h.el; b.pGas[k] += h.gas; b.pD[k] += h.d;
    }
    // soglia ts: sopra pompa (con o senza aiuto), sotto sola caldaia. modo "a" alternato, "p" insieme
    const con = (ts, modo) => { const r = { el: 0, gas: 0, d: 0 }; for (let k = 0; k < NB; k++) { if (k / 2 - 30 < ts - 1e-9) r.gas += b.sola[k]; else { r.el += b[`${modo}El`][k]; r.gas += b[`${modo}Gas`][k]; r.d += b[`${modo}D`][k]; } } return r; };
    // alternato con isteresi: passa alla caldaia sotto ts, torna alla pompa sopra ts + ist. Conta i cambi di macchina fra ore consecutive con carico
    const alterna = (ts, ist) => { const r = { el: 0, gas: 0, d: 0, cambi: 0, kwCaldaia: 0 }; let cal = false, prima = null; for (let i = 0; i < P.n; i++) { const h = H[i]; if (!h) continue; const te = P.te[i]; if (te < ts) cal = true; else if (te >= ts + ist) cal = false; const g = cal || h.pompa === null; if (g) { r.gas += h.sola; if (P.q[i] > r.kwCaldaia) r.kwCaldaia = P.q[i]; } else { r.el += h.pompa; r.d += P.q[i]; } if (prima !== null && prima !== g) r.cambi++; prima = g; } return r; };
    const insieme = (ts) => { let m = 0; for (let i = 0; i < P.n; i++) if (H[i]) { const k = P.te[i] < ts ? P.q[i] : P.q[i] - H[i].d; if (k > m) m = k; } return m; };
    return { con, alterna, insieme, calore, ore: b.ore, sola: con(Infinity, "a") };
  }
  const caldaia = {
    n: 4, id: "caldaia", titolo: "Quando passare alla caldaia", clima: true,
    domanda: "Con pompa di calore e caldaia insieme: a che temperatura esterna conviene il cambio, e se è meglio alternarle o farle lavorare insieme.",
    gruppi: [
      gruppoCarico(12),
      { titolo: "Pompa di calore", campi: [N("kw", "Potenza di targa a 7/35 [kW]", 8, 0.5, 5000, 1), N("cop", "COP di targa a 7/35", 4.3, 1.5, 8, 2), N("limite", "Si spegne sotto [°C]", null, -30, 15, 0, { facoltativo: true, aiuto: "Vuoto: mai." }), N("tw_max", "Acqua più calda che può dare [°C]", 55, 30, 80, 0)] },
      { titolo: "Impianto e caldaia", nota: "I rendimenti sono un esempio, sul potere calorifico inferiore: prendili dalla scheda. Una caldaia che non condensa ha due valori quasi uguali.", campi: [N("mandata", "Acqua con il freddo di progetto [°C]", 60, 25, 80, 0), N("salto", "Mandata − ritorno con il freddo di progetto [K]", 10, 2, 25, 0), N("r30", "Rendimento con ritorno a 30 °C [%]", 106, 60, 110, 0), N("r60", "Rendimento con ritorno a 60 °C [%]", 96, 60, 110, 0)] },
      { titolo: "Cambio", campi: [N("scambio", "Passa alla caldaia sotto [°C]", 2, -15, 15, 1), N("isteresi", "Torna alla pompa dopo altri [K]", 2, 0, 8, 1)] },
      { titolo: "Prezzi", nota: "Dalle tue bollette, con tutte le voci che dipendono dai consumi. Senza prezzi si vedono solo energia e CO₂.", campi: [N("p_el", "Prezzo dell'elettricità [€/kWh]", null, 0.01, 2, 3, { facoltativo: true }), N("p_gas", "Prezzo del gas [€/Smc]", null, 0.05, 10, 3, { facoltativo: true })] },
    ],
    calcola(v, x) {
      if (v.t_zero <= v.t_progetto + 2) return { errore: ERR_T };
      if (v.r30 < v.r60) return { errore: "Il rendimento con ritorno a 30 °C non può essere più basso di quello a 60 °C." };
      const P = profilo(x.serie, x.ore, v), o = { picco: v.picco, kw: v.kw, cop: v.cop, salto: v.salto, limite: v.limite, twMax: v.tw_max, r30: v.r30 / 100, r60: v.r60 / 100 }, I = ibrido(P, o), a = x.anni; if (!(I.calore > 0)) return { errore: ERR_ZERO };
      const prezzi = v.p_el !== null && v.p_gas !== null, costo = (r) => (r.el * v.p_el + r.gas / PCI * v.p_gas) / a, co2 = (r) => (r.el * CO2.el + r.gas * CO2.gas) / a / 1000, quota = (r) => 100 * r.d / I.calore;
      const ts = []; for (let t = -15; t <= 15; t += 0.5) ts.push(t); const sA = ts.map((t) => I.con(t, "a")), sP = ts.map((t) => I.con(t, "p")), minimo = (s, f) => { let k = 0; s.forEach((r, i) => { if (f(r) < f(s[k]) - 1e-6) k = i; }); return k; };
      let tMin = Infinity; for (let i = 0; i < P.n; i++) if (P.q[i] > 0 && P.te[i] < tMin) tMin = P.te[i];
      const alt = I.alterna(v.scambio, v.isteresi), parz = I.con(v.scambio, "p"), par = I.con(-Infinity, "p"), br = brinaMedia(P);
      const acqua = (te) => B.curvaAcqua(te, { mandata: v.mandata, tProgetto: v.t_progetto }), phi = (te) => Math.max(0, Math.min(1.5, (v.t_zero - te) / (v.t_zero - v.t_progetto))), copTe = (te) => netto(limita(v.cop * rapporto(te, acqua(te))), br(te)), parTe = (te) => copPareggio(v.p_el, v.p_gas, rendCaldaia(acqua(te) - v.salto * phi(te), o));
      let pareggio = null; if (prezzi) { pareggio = -Infinity; for (let te = v.t_zero; te >= -15; te -= 0.1) if (copTe(te) < parTe(te)) { pareggio = te; break; } }
      let oreGas = 0; if (prezzi) for (let i = 0; i < P.n; i++) if (P.q[i] > 0 && netto(limita(v.cop * rapporto(P.te[i], P.tw[i])), P.perd[i]) < parTe(P.te[i])) oreGas++;
      const kA = prezzi ? minimo(sA, costo) : null, kP = prezzi ? minimo(sP, costo) : null, modi = [["Sola caldaia", I.sola, 0, null], ["Alternate", alt, alt.cambi / a, alt.kwCaldaia], ["Insieme fino al cambio, poi caldaia", parz, null, I.insieme(v.scambio)], ["Sempre insieme", par, null, I.insieme(-Infinity)]];
      const dire = (t) => (t <= tMin ? "non passare mai alla caldaia per il freddo" : t >= 15 ? "usare quasi sempre la caldaia" : `passare alla caldaia sotto ${fmt(t, 1)} °C`), cheap = prezzi ? [["alternate", costo(sA[kA]), ts[kA]], ["insieme", costo(sP[kP]), ts[kP]]].reduce((p, c) => (c[1] < p[1] - 0.5 ? c : p)) : null;
      const xs = []; for (let te = Math.max(-15, Math.floor(tMin)); te <= Math.floor(v.t_zero); te++) xs.push(te);
      return {
        frase: prezzi ? `Con i tuoi prezzi costa meno ${dire(cheap[2])}, con le due macchine ${cheap[0]}: ${euro(cheap[1])} € l'anno contro ${euro(costo(I.sola))} € della sola caldaia.` : `Con il cambio a ${fmt(v.scambio, 1)} °C la pompa dà il ${fmt(quota(alt))} % del calore se le macchine si alternano, il ${fmt(quota(parz))} % se lavorano insieme. Scrivi i prezzi per sapere quale temperatura costa meno.`,
        cifre: [...(prezzi ? [{ v: parTe(v.t_progetto), dec: 2, et: "COP di pareggio nel freddo di progetto", nota: `${fmt(parTe(v.t_zero - 1), 2)} nelle giornate miti` }, { v: pareggio === -Infinity ? "mai" : pareggio, dec: 1, u: pareggio === -Infinity ? "" : "°C", et: "sotto, il gas costa meno", nota: pareggio === -Infinity ? "la pompa conviene sempre" : pareggio >= v.t_zero - 0.2 ? "la pompa non conviene mai" : `${fmt(oreGas / a)} ore l'anno` }] : []),
          { v: quota(alt), dec: 0, u: "%", et: "del calore dalla pompa, alternate", nota: `cambio a ${fmt(v.scambio, 1)} °C` }, { v: quota(parz), dec: 0, u: "%", et: "del calore dalla pompa, insieme", nota: "stesso cambio" }, { v: alt.cambi / a, u: "l'anno", et: "cambi di macchina, alternate", nota: `con ${fmt(v.isteresi, 1)} K di scarto` }, { v: co2(I.sola) - co2(parz), dec: 1, u: "t/anno", et: "di CO₂ in meno, insieme" }],
        avvisi: [...(quota(alt) < 30 ? [{ testo: `Con questo cambio la pompa alternata dà solo il ${fmt(quota(alt))} % del calore: controlla la soglia, la taglia e la temperatura dell'acqua.`, grave: true }] : []), ...(alt.cambi / a > 200 ? [{ testo: I.alterna(v.scambio, 5).cambi < 0.7 * alt.cambi ? "Tanti cambi di macchina: aumenta lo scarto prima di tornare alla pompa." : "Tanti cambi di macchina: succede perché la pompa da sola non basta vicino alla temperatura di cambio. Alza il cambio, oppure falle lavorare insieme." }] : []),
          ...(v.mandata > v.tw_max ? [{ testo: `Nel freddo serve acqua a ${fmt(v.mandata)} °C e la pompa arriva a ${fmt(v.tw_max)} °C: da sola non basta, insieme può solo preriscaldare il ritorno.` }] : []), { testo: "Lavorare insieme richiede che le due macchine siano compatibili: la caldaia riceve acqua già tiepida, e le portate sono diverse. Chiedi conferma ai costruttori." }],
        grafici: [prezzi ? { titolo: "Spesa al variare della temperatura di cambio", tipo: "linee", x: ts, serie: [{ nome: "alternate", y: sA.map(costo) }, { nome: "insieme fino al cambio", y: sP.map(costo), colore: 2 }], assex: "cambio alla caldaia [°C]", assey: "€/anno", zero: false } : { titolo: "Calore dalla pompa al variare del cambio", tipo: "linee", x: ts, serie: [{ nome: "alternate", y: sA.map(quota) }, { nome: "insieme fino al cambio", y: sP.map(quota), colore: 2 }], assex: "cambio alla caldaia [°C]", assey: "%" },
          { titolo: prezzi ? "COP della pompa e COP di pareggio" : "COP della pompa", tipo: "linee", x: xs, serie: [{ nome: "COP con la brina", y: xs.map(copTe) }, ...(prezzi ? [{ nome: "pareggio con il gas", y: xs.map(parTe), tratto: "6 4", colore: 6 }] : [])], assex: "temperatura esterna [°C]", decy: 1 }],
        tabelle: [{ titolo: "I modi a confronto", testa: ["Modo", "Calore dalla pompa [%]", "Elettricità [kWh/anno]", "Gas [Smc/anno]", "CO₂ [t/anno]", ...(prezzi ? ["Spesa [€/anno]"] : []), "Caldaia, almeno [kW]"], dec: [null, 0, 0, 0, 1, ...(prezzi ? [0] : []), 1], righe: modi.map(([n, r, , kw]) => [n, quota(r), r.el / a, r.gas / PCI / a, co2(r), ...(prezzi ? [costo(r)] : []), kw === null ? v.picco : kw]), nota: "Insieme: la pompa scalda per prima l'acqua di ritorno, la caldaia la porta alla temperatura voluta. «Almeno»: potenza mancante nell'ora peggiore della serie." },
          ...(prezzi ? [{ titolo: "Temperatura di cambio che costa meno", testa: ["Modo", "Cambio [°C]", "Spesa [€/anno]", "Calore dalla pompa [%]"], dec: [null, 1, 0, 0], righe: [["Alternate", kA, sA], ["Insieme fino al cambio", kP, sP]].map(([n, k, s]) => [n, ts[k] <= tMin ? "mai" : ts[k], costo(s[k]), quota(s[k])]) }] : []),
          { titolo: "Cambi di macchina all'anno, alternate", testa: ["Scarto prima di tornare alla pompa [K]", "Cambi all'anno", "Calore dalla pompa [%]"], dec: [0, 0, 1], righe: [0, 1, 2, 3, 5].map((h) => { const r = I.alterna(v.scambio, h); return [fmt(h), r.cambi / a, quota(r)]; }) }],
      };
    },
    metodo: ["COP di pareggio = prezzo dell'elettricità · rendimento della caldaia · 9,525 kWh/Smc / prezzo del gas. Se il COP dell'ora è più alto conviene la pompa, se è più basso la caldaia.",
      "Alternate: lavora una macchina alla volta. Sotto la temperatura di cambio, o quando la pompa da sola non basta, lavora solo la caldaia.",
      "Insieme: la pompa scalda il ritorno fino dove arriva, quindi lavora con acqua meno calda e rende di più; la caldaia riceve acqua più tiepida e condensa meno. Il conto tiene insieme i due effetti.",
      "La spesa è ricalcolata per ogni temperatura di cambio fra −15 e 15 °C, a passi di mezzo grado; il minimo è quello mostrato. Brina dall'umidità dell'aria."],
    limiti: ["Dati orari: i cambi dentro l'ora non si vedono.", "Non sono compresi canone del gas, manutenzione doppia, acqua calda sanitaria e perdite per accensioni e spegnimenti.", "Portata dell'impianto costante e uguale per le due macchine."],
    fonti: [FONTE_FISICA, FONTE_ISPRA],
  };

  // ------------------------------------------------------------------ 5. due macchine in serie
  // kW del primo stadio e potenze elettriche per dare q con la cascata
  const stadi = (q, c1, c2) => { const el2 = q / c2, q1 = q - el2, el1 = q1 / c1; return { q1, el1, el2, el: el1 + el2, cop: B.cascata(c1, c2) }; };
  function macchineSerie(v) {
    const uno = B.pompa({ cop: v.cop1, ts: 7, tw: 35 }), due = B.pompa({ cop: v.cop2, ts: v.ts2, tw: v.tw2, fonte: "acqua" }), una = B.pompa({ cop: v.cop_u, ts: 7, tw: v.tw_u });
    const copSerie = (te, tw, ti, perd) => { const c1 = netto(uno.cop(te, ti), perd), c2 = due.cop(ti, tw); return { c1, c2, cop: B.cascata(c1, c2), ti }; };
    const migliore = (te, tw, perd) => { let m = null; for (let ti = 15; ti <= Math.min(v.ti_max, tw - 5) + 1e-9; ti++) { const r = copSerie(te, tw, ti, perd); if (!m || r.cop > m.cop) m = r; } return m || copSerie(te, tw, Math.min(v.ti_max, tw - 5), perd); };
    // in serie, oppure la prima da sola se l'acqua è alla sua portata e rende di più
    const serie = (te, tw, perd, ti) => { const s = fin(ti) ? copSerie(te, tw, Math.min(ti, tw - 5), perd) : migliore(te, tw, perd), d = tw <= v.tw1 ? netto(uno.cop(te, tw), perd) : 0; return d >= s.cop ? { c1: d, c2: null, cop: d, ti: null } : s; };
    // una macchina fino alla sua temperatura massima, poi resistenza: quota = (T massima − ritorno)/(mandata − ritorno)
    const conResistenza = (m, tmax) => (te, tw, tr, perd) => { const f = tw <= tmax ? 1 : tr >= tmax ? 0 : (tmax - tr) / (tw - tr); return f > 0 ? 1 / (f / netto(m.cop(te, Math.min(tw, tmax)), perd) + 1 - f) : 1; };
    return { serie, sola: conResistenza(una, v.tw_u_max), prima: conResistenza(uno, v.tw1) };
  }
  // ore raggruppate a mezzo grado: calore, perdita per brina e temperatura medie pesate sul calore
  function gruppi(P) {
    const g = new Map(); for (let i = 0; i < P.n; i++) { const q = P.q[i]; if (!(q > 0)) continue; const k = Math.round(P.te[i] * 2); let x = g.get(k); if (!x) g.set(k, x = { q: 0, te: 0, perd: 0, tw: 0, ore: 0 }); x.q += q; x.te += q * P.te[i]; x.perd += q * P.perd[i]; x.tw += q * P.tw[i]; x.ore++; }
    return [...g.values()].map((x) => ({ q: x.q, ore: x.ore, te: x.te / x.q, perd: x.perd / x.q, tw: x.tw / x.q }));
  }
  const serie2 = {
    n: 5, id: "due-in-serie", titolo: "Acqua a 65–80 °C con due macchine", clima: true,
    domanda: "Quanto rendono due pompe di calore in serie per acqua molto calda, contro una macchina sola, una resistenza e la caldaia.",
    gruppi: [
      gruppoCarico(200),
      { titolo: "Acqua dell'impianto", campi: [N("mandata", "Mandata con il freddo di progetto [°C]", 70, 50, 85, 0), N("salto", "Mandata − ritorno con il freddo di progetto [K]", 10, 2, 40, 0), C("fissa", "L'acqua resta sempre a questa temperatura", false)] },
      { titolo: "Prima macchina: dall'aria all'acqua tiepida", campi: [N("cop1", "COP di targa a 7/35", 4, 1.5, 8, 2), N("tw1", "Acqua più calda che può dare [°C]", 55, 30, 70, 0)] },
      { titolo: "Seconda macchina: dall'acqua tiepida all'acqua calda", nota: "Il COP va preso dalla scheda insieme alle sue due temperature. I valori sono un esempio.", campi: [N("cop2", "COP di targa", 4, 1.5, 9, 2), N("ts2", "con acqua in ingresso a [°C]", 40, 5, 60, 0), N("tw2", "e acqua prodotta a [°C]", 70, 40, 90, 0), N("ti_max", "Acqua tiepida, al massimo [°C]", 45, 20, 60, 0), N("ti", "Acqua tiepida, valore fisso [°C]", null, 15, 60, 0, { facoltativo: true, aiuto: "Vuoto: la temperatura che rende di più, ora per ora." })] },
      { titolo: "Macchina unica ad alta temperatura", campi: [N("cop_u", "COP di targa", 2.8, 1.2, 6, 2), N("tw_u", "con aria a 7 °C e acqua a [°C]", 55, 35, 80, 0), N("tw_u_max", "Acqua più calda che può dare [°C]", 70, 45, 90, 0)] },
      { titolo: "Caldaia e prezzi", nota: "Prezzi facoltativi: senza prezzi si vedono solo energia e CO₂.", campi: [N("rend", "Rendimento della caldaia [%]", 92, 50, 110, 0, { aiuto: "Sul potere calorifico inferiore." }), N("p_el", "Prezzo dell'elettricità [€/kWh]", null, 0.01, 2, 3, { facoltativo: true }), N("p_gas", "Prezzo del gas [€/Smc]", null, 0.05, 10, 3, { facoltativo: true })] },
    ],
    calcola(v, x) {
      if (v.t_zero <= v.t_progetto + 2) return { errore: ERR_T };
      if (v.tw2 < v.ts2 + 5) return { errore: "Seconda macchina: l'acqua prodotta deve essere almeno 5 °C più calda di quella in ingresso." };
      if (v.ti !== null && v.ti > v.ti_max) return { errore: "L'acqua tiepida fissa supera il massimo che hai scritto." };
      if (v.ti_max > v.tw1) return { errore: "L'acqua tiepida non può essere più calda di quella che la prima macchina sa dare." };
      const P = profilo(x.serie, x.ore, v), G = gruppi(P), a = x.anni, M = macchineSerie(v), br = brinaMedia(P); if (!G.length) return { errore: ERR_ZERO };
      const Q = G.reduce((s, g) => s + g.q, 0), rit = (g) => g.tw - v.salto * Math.max(0, Math.min(1.5, (v.t_zero - g.te) / (v.t_zero - v.t_progetto))), totale = (f) => G.reduce((s, g) => s + g.q / f(g), 0), pr = { te: v.t_progetto, tw: v.mandata, perd: br(v.t_progetto) };
      const pick = M.serie(pr.te, pr.tw, pr.perd, v.ti), fCas = (g) => M.serie(g.te, g.tw, g.perd, v.ti).cop, fUna = (g) => M.sola(g.te, g.tw, rit(g), g.perd), fPrima = (g) => M.prima(g.te, g.tw, rit(g), g.perd), sp = pick.c2 ? stadi(v.picco, pick.c1, pick.c2) : { q1: v.picco, el: v.picco / pick.cop };
      const prezzi = v.p_el !== null && v.p_gas !== null, modi = [["Due macchine in serie", fCas], ["Macchina unica ad alta temperatura", fUna], ["Prima macchina e resistenza", fPrima], ["Solo resistenza", () => 1]].map(([n, f]) => { const el = totale(f); return { n, el, cop: Q / el, kw: v.picco / f(pr) }; }), [cas, una, prima] = modi;
      const gas = Q / (v.rend / 100), caldaiaCo2 = gas * CO2.gas / a / 1000, oreTot = G.reduce((s, g) => s + g.ore, 0), sopra = (t) => G.reduce((s, g) => s + (g.tw > t ? g.ore : 0), 0), dirette = G.reduce((s, g) => s + (M.serie(g.te, g.tw, g.perd, v.ti).c2 === null ? g.ore : 0), 0);
      const tis = []; for (let t = 15; t <= v.ti_max; t += v.ti_max - 15 > 25 ? 2 : 1) tis.push(t); const yTi = tis.map((t) => Q / totale((g) => M.serie(g.te, g.tw, g.perd, t).cop)), pari = prezzi ? copPareggio(v.p_el, v.p_gas, v.rend / 100) : null, vince = cas.el <= una.el;
      return {
        frase: `Due macchine in serie danno in media ${fmt(cas.cop, 2)} kWh di calore per ogni kWh elettrico; la macchina unica ${fmt(una.cop, 2)}. ${Math.abs(cas.el / una.el - 1) < 0.03 ? "Sono quasi pari: decidono prezzo e semplicità." : vince ? `La serie consuma il ${fmt(100 * (1 - cas.el / una.el))} % in meno.` : `La macchina unica consuma il ${fmt(100 * (1 - una.el / cas.el))} % in meno.`}`,
        cifre: [{ v: cas.cop, dec: 2, et: "COP di stagione delle due in serie", nota: `${fmt(pick.cop, 2)} nel freddo di progetto` }, { v: sp.el, dec: 0, u: "kW", et: "elettrici nel freddo di progetto", nota: "senza le pompe dell'acqua" }, { v: sp.q1, dec: 0, u: "kW", et: "di calore dalla prima macchina", nota: pick.c2 ? `su ${fmt(v.picco)} kW in tutto` : "da sola" },
          ...(pick.ti !== null ? [{ v: pick.ti, u: "°C", et: "di acqua tiepida fra le due", nota: v.ti === null ? "la migliore nel freddo di progetto" : "valore scelto" }] : []), { v: 100 * sopra(55) / oreTot, dec: 0, u: "%", et: "delle ore serve acqua sopra 55 °C" }],
        avvisi: [...(sopra(55) / oreTot < 0.3 && !v.fissa ? [{ testo: `L'acqua sopra 55 °C serve solo nel ${fmt(100 * sopra(55) / oreTot)} % delle ore: può bastare una macchina normale con un aiuto nei giorni freddi, o qualche radiatore in più.` }] : []),
          ...(v.mandata > v.tw_u_max ? [{ testo: `La macchina unica si ferma a ${fmt(v.tw_u_max)} °C: il resto è contato con una resistenza.` }] : []), ...(pari !== null && cas.cop < pari ? [{ testo: `Con i tuoi prezzi serve un COP di almeno ${fmt(pari, 2)} per spendere meno della caldaia: la serie non ci arriva.`, grave: true }] : []),
          ...(v.mandata - v.salto >= v.tw1 ? [{ testo: `Nel freddo l'acqua torna a ${fmt(v.mandata - v.salto)} °C, troppo calda per la prima macchina da sola: in quelle ore la soluzione «prima macchina e resistenza» usa solo la resistenza.` }] : []),
          { testo: `Una resistenza conviene solo con elettricità che costa meno del ${fmt(100 / cas.cop)} % di quella usata dalle macchine, per esempio l'eccesso del fotovoltaico.` }, { testo: "Non moltiplicare né fare la media dei due COP: conta quello di tutta la catena. Fra le due macchine serve un serbatoio che separi le portate." }],
        grafici: [{ titolo: "COP di stagione e temperatura dell'acqua tiepida", tipo: "linee", x: tis, serie: [{ nome: "due macchine in serie", y: yTi }], assex: "acqua tiepida fissa [°C]", zero: false, decy: 2 }, { titolo: "Elettricità all'anno", tipo: "barre", x: ["In serie", "Unica", "Prima + resistenza", "Resistenza"], serie: [{ nome: "elettricità", y: modi.map((m) => m.el / a / 1000) }], assey: "MWh/anno" }],
        tabelle: [{ titolo: "Le soluzioni a confronto", testa: ["Soluzione", "COP di stagione", "Elettricità [kWh/anno]", "Gas [Smc/anno]", "CO₂ [t/anno]", "Elettrici nel freddo [kW]", ...(prezzi ? ["Spesa [€/anno]"] : [])], dec: [null, 2, 0, 0, 1, 0, 0], righe: [...modi.map((m) => [m.n, m.cop, m.el / a, 0, m.el * CO2.el / a / 1000, m.kw, ...(prezzi ? [m.el / a * v.p_el] : [])]), ["Caldaia", "—", 0, gas / PCI / a, caldaiaCo2, 0, ...(prezzi ? [gas / PCI / a * v.p_gas] : [])]], nota: dirette ? `Nel ${fmt(100 * dirette / oreTot)} % delle ore, quelle miti, la prima macchina basta da sola e rende di più: la seconda resta ferma.` : undefined },
          { titolo: "Ore in cui serve acqua più calda di…", testa: ["Mandata [°C]", "Ore all'anno", "Quota delle ore [%]"], dec: [0, 0, 0], righe: [45, 50, 55, 60, 65, 70, 75].filter((t) => t < v.mandata).map((t) => [fmt(t), sopra(t) / a, 100 * sopra(t) / oreTot]) }],
      };
    },
    metodo: ["La seconda macchina dà il calore Q consumando Q/COP2; il resto, Q · (1 − 1/COP2), lo prende dalla prima. In tutto: COP = COP1 · COP2 / (COP1 + COP2 − 1). Con 4 e 4,3 fa 2,36.",
      "Il COP di ogni macchina segue il ciclo di Carnot tarato sul suo dato di targa. L'acqua tiepida fra le due è scelta, per ogni temperatura esterna, dove la catena rende di più.",
      "Se l'acqua richiesta è alla portata della prima macchina e da sola rende di più, la seconda resta ferma. La brina riduce la resa delle macchine ad aria.",
      "Una macchina che non arriva alla mandata scalda l'acqua fin dove può; la quota è (sua massima − ritorno) / (mandata − ritorno), il resto lo dà la resistenza."],
    limiti: ["Le macchine sono considerate abbastanza grandi per tutto il carico.", "Non sono comprese le pompe dell'acqua, le perdite della rete e quelle del serbatoio intermedio, che pesano più sulla soluzione in serie.", "Alcune macchine chiedono un ritorno freddo o un salto d'acqua grande: controlla la scheda."],
    fonti: [FONTE_FISICA, FONTE_ISPRA],
  };

  // ------------------------------------------------------------------ 6. COP di sistema
  // o = { q [kWh utili], cop, pompe: [{ nome, w, ore, compresa }], attesa: { w, ore }, perdite: [{ nome, w, ore, recupero 0–1 }] }
  // perdite = calore disperso che la macchina deve produrre in più; quota recuperata = resta utile dentro casa
  function copSistema(o) {
    const voci = [...o.perdite.map((p) => { const kwh = p.w * p.ore / 1000 * (1 - p.recupero); return { nome: p.nome, tipo: "perdita", calore: kwh, el: kwh / o.cop }; }), ...o.pompe.filter((p) => !p.compresa).map((p) => ({ nome: p.nome, tipo: "pompa", calore: 0, el: p.w * p.ore / 1000 })), { nome: "Attesa", tipo: "attesa", calore: 0, el: o.attesa.w * o.attesa.ore / 1000 }].filter((x) => x.el > 0);
    const macchina = o.q / o.cop, el = macchina + voci.reduce((s, x) => s + x.el, 0); let e = macchina;
    const scala = voci.map((x) => { e += x.el; return { ...x, cop: o.q / e, senza: o.q / (el - x.el) }; });
    return { macchina, el, cop: o.q / el, voci: scala };
  }
  const sistema = {
    n: 6, id: "cop-sistema", titolo: "COP di tutto l'impianto", clima: false,
    domanda: "Quanto resta del COP dichiarato dopo pompe, consumi in attesa e perdite di serbatoi e tubi, e quale voce pesa di più.",
    gruppi: [
      { titolo: "Macchina", campi: [N("q", "Calore utile all'anno [kWh]", 20000, 100, 1e8, 0), N("cop", "COP medio della sola macchina", 4, 1.2, 9, 2, { aiuto: "Meglio quello di stagione (SCOP) che quello di targa." }), N("w_attesa", "Consumo in attesa [W]", 30, 0, 5000, 0, { aiuto: "Scheda elettronica, riscaldatore del carter, comandi." }), N("ore_attesa", "Ore all'anno in attesa", 6500, 0, 8760, 0), N("p_el", "Prezzo dell'elettricità [€/kWh]", null, 0.01, 2, 3, { facoltativo: true })] },
      { titolo: "Pompe di circolazione", nota: "Scrivi i watt letti sulla pompa, oppure portata, prevalenza e rendimento. I valori sono un esempio. Molte schede comprendono già, in parte, la pompa interna: in quel caso segna «già nel COP».",
        campi: [R("pompe", "Pompe", [{ k: "nome", et: "Pompa", tipo: "testo" }, { k: "w", et: "Potenza [W]", tipo: "num", min: 0, max: 1e6, dec: 0, facoltativo: true }, { k: "m3h", et: "oppure portata [m³/h]", tipo: "num", min: 0, max: 1e4, dec: 2, facoltativo: true }, { k: "m", et: "prevalenza [m]", tipo: "num", min: 0, max: 200, dec: 1, facoltativo: true }, { k: "rend", et: "rendimento [%]", tipo: "num", min: 3, max: 90, dec: 0, facoltativo: true }, { k: "ore", et: "Ore all'anno", tipo: "num", min: 0, max: 8760, dec: 0 }, { k: "compresa", et: "Nel COP?", tipo: "scelta", voci: [["no", "no"], ["si", "già nel COP"]] }],
          [["Primario", 60, null, null, null, 2200, "no"], ["Impianto", null, 1.5, 4, 40, 4500, "no"]], { max: 20 })] },
      { titolo: "Calore perso da serbatoi e tubi", nota: "Per un serbatoio usa i watt dell'etichetta energetica. «Recuperato» è la parte che scalda stanze riscaldate: zero in cantina o all'aperto. I valori sono un esempio.",
        campi: [R("perdite", "Perdite", [{ k: "nome", et: "Dove", tipo: "testo" }, { k: "w", et: "Calore perso [W]", tipo: "num", min: 0, max: 1e6, dec: 0 }, { k: "ore", et: "Ore all'anno", tipo: "num", min: 0, max: 8760, dec: 0 }, { k: "recupero", et: "Recuperato [%]", tipo: "num", min: 0, max: 100, dec: 0 }], [["Serbatoio", 60, 4500, 0], ["Tubi in cantina", 100, 2200, 0]], { max: 20 })] },
    ],
    calcola(v) {
      const male = v.pompe.findIndex((p) => p.w === null && (p.m3h === null || p.m === null || p.rend === null)); if (male >= 0) return { errore: `Pompe, riga ${male + 1}: scrivi i watt, oppure portata, prevalenza e rendimento.` };
      const pompe = v.pompe.map((p, i) => ({ nome: p.nome || `Pompa ${i + 1}`, ore: p.ore, compresa: p.compresa === "si", w: p.w !== null ? p.w : 1000 * B.pompaKW(p.m3h, p.m, p.rend / 100) })), perdite = v.perdite.map((p, i) => ({ nome: p.nome || `Perdita ${i + 1}`, w: p.w, ore: p.ore, recupero: p.recupero / 100 }));
      const r = copSistema({ q: v.q, cop: v.cop, pompe, attesa: { w: v.w_attesa, ore: v.ore_attesa }, perdite }), peso = r.voci.length ? r.voci.reduce((a, b) => (b.el > a.el ? b : a)) : null, extra = r.el - r.macchina, NOMI = { perdita: "calore perso", pompa: "pompa", attesa: "attesa" };
      return {
        frase: peso ? `Il COP scende da ${fmt(v.cop, 2)} a ${fmt(r.cop, 2)}. La voce che pesa di più è «${peso.nome}»: ${fmt(peso.el)} kWh elettrici l'anno.` : `Nessun consumo in più: il COP di sistema resta ${fmt(v.cop, 2)}.`,
        cifre: [{ v: r.cop, dec: 2, et: "COP di tutto l'impianto", nota: `${fmt(v.cop, 2)} la sola macchina` }, { v: extra, u: "kWh/anno", et: "elettrici in più della macchina" }, { v: 100 * extra / r.el, dec: 0, u: "%", et: "dell'elettricità non va al riscaldamento utile" }, { v: r.el, u: "kWh/anno", et: "elettricità in tutto" }, ...(v.p_el !== null ? [{ v: extra * v.p_el, u: "€/anno", et: "costo di pompe, attese e perdite" }] : [])],
        avvisi: [...(r.cop < 0.8 * v.cop ? [{ testo: "Più di un quinto della resa si perde fuori dalla macchina: prima di cambiarla, intervieni sulle voci in cima alla tabella.", grave: true }] : []), ...(pompe.some((p) => p.ore >= 8000 && p.w > 0) ? [{ testo: "Una pompa gira quasi tutto l'anno: controlla se può fermarsi quando non serve calore." }] : []), { testo: "Chiedi al costruttore che cosa comprende il COP dichiarato: pompa interna e attese spesso ci sono già, in parte. Non toglierle due volte." }],
        grafici: [{ titolo: "COP che resta dopo ogni voce", tipo: "barre", x: ["Macchina", ...r.voci.map((y) => y.nome)], serie: [{ nome: "COP che resta", y: [v.cop, ...r.voci.map((y) => y.cop)] }], decy: 1 }],
        tabelle: [{ titolo: "Voce per voce", testa: ["Voce", "Tipo", "Calore perso [kWh/anno]", "Elettricità [kWh/anno]", "COP che resta", "COP senza questa voce"], dec: [null, null, 0, 0, 2, 2], righe: [["Macchina", "calore utile", 0, r.macchina, v.cop, null], ...r.voci.map((y) => [y.nome, NOMI[y.tipo], y.calore, y.el, y.cop, y.senza])], nota: "«COP che resta» somma le voci dall'alto in basso; «senza questa voce» dice quanto si guadagna togliendo solo quella." }],
      };
    },
    metodo: ["COP di sistema = calore utile / (elettricità della macchina + pompe + attese). Il calore perso da serbatoi e tubi va prodotto in più: la sua elettricità è il calore perso diviso il COP.",
      "Potenza di una pompa [W] = 1.000 · portata [m³/h] · prevalenza [m] / (367 · rendimento)."],
    limiti: ["Il calore che le pompe cedono all'acqua non è contato a favore: il risultato è prudente, di poco.", "Le ore in attesa sono quelle in cui la macchina è ferma ma alimentata: non vanno sommate alle ore di marcia."],
    fonti: [["Bilancio di energia", null]],
  };

  const API = { strumenti: [brina, radiatori, taglie, caldaia, serie2, sistema], profilo, brinaMedia, acquaMedia, fattoreResa, elementiInPiu, daProva, mandataPhi, mandataIsolata, rettaCentralina, gestione,
    provaTaglia, temperaturaCasa, criteri, rendCaldaia, copPareggio, oraIbrida, ibrido, stadi, macchineSerie, gruppi, copSistema };
  (radice.EUGENIO_PDC_STRUMENTI = radice.EUGENIO_PDC_STRUMENTI || []).push(...API.strumenti);
  if (typeof module !== "undefined" && module.exports) module.exports = API;
})(typeof self !== "undefined" ? self : globalThis);
