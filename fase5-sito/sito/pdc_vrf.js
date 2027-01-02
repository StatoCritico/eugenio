"use strict";
// Pompe di calore › VRF e split, calcoli 37–42 (regole in formule_pdc/CONTRATTO.md; formule in formule_pdc/vrf.md).
(function (radice) {
  const nodo = typeof require === "function" && typeof document === "undefined";
  const B = nodo ? require("./pdc_base.js") : radice.EUGENIO_PDC_BASE, P = nodo ? require("./psicro.js") : radice.EUGENIO_PSICRO, { N, S, T, R, fmt } = nodo ? require("./pdc_pagina.js") : radice.EUGENIO_PDC_PAGINA;
  const MESI = ["gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"], fin = Number.isFinite, somma = (v) => v.reduce((a, b) => a + b, 0);
  const GIORNI = [["tutti", "tutti i giorni"], ["feriali", "da lunedì a venerdì"]], RHO_CP = 0.34;   // aria: Wh/(m³·K)
  const acceso = (h, da, a) => (da < a ? h >= da && h < a : da > a ? h >= da || h < a : true);

  // ------------------------------------------------------------------ macchina aria-aria: targa 7/20 °C in caldo, 35/27 °C in freddo
  // Il gas condensa 22 °C sopra l'aria della stanza (caldo) ed evapora 17 °C sotto (freddo): ipotesi di EuGEnio, non salti di macchine ad acqua.
  const SALTO_CALDO = 22, SALTO_FREDDO = 17;
  const caldo = (cop, ts = 7) => B.pompa({ cop, ts, tw: 20, saltoEvap: B.SALTI.evapAria, saltoCond: SALTO_CALDO });
  const freddo = (eer) => B.frigo({ eer, ts: 35, tw: 27, fonte: "aria", saltoEvap: SALTO_FREDDO, saltoCond: B.SALTI.condAria });
  // potenza a pieno carico [kW] a te da punti [[°C, kW]…]: retta fra i punti, costante dal lato facile, pendenza dell'ultimo tratto dal lato difficile
  const PENDENZA = { caldo: 0.022, freddo: 0.01 };   // con un solo punto: quota persa per grado, ipotesi
  function potenzaA(modo, punti, te) {
    const s = modo === "caldo" ? -1 : 1, a = punti.map(([t, k]) => [s * t, k]).sort((x, y) => x[0] - y[0]), x = s * te, n = a.length;   // x cresce verso il lato difficile
    if (x <= a[0][0]) return a[0][1];
    for (let i = 1; i < n; i++) if (x <= a[i][0]) return a[i - 1][1] + (a[i][1] - a[i - 1][1]) * (x - a[i - 1][0]) / (a[i][0] - a[i - 1][0]);
    const u = a[n - 1], pend = n > 1 ? Math.max(0, (a[n - 2][1] - u[1]) / (u[0] - a[n - 2][0])) : PENDENZA[modo] * u[1];
    return Math.max(0.2 * a[0][1], u[1] - pend * (x - u[0]));
  }

  // ------------------------------------------------------------------ 37. potenza vera
  const lunghezzaEq = (principale, k, ramo) => principale * k + ramo;
  const tubiPrudente = (leq) => Math.max(0.6, 1 - 0.0025 * leq);      // senza il dato del manuale: limite basso della forbice, ipotesi
  // o = { modo, punti, te, fTubi, fAltro, ur, cop, brina (calcolarla), tara [0–1], interne [kW in funzione] }
  function potenzaVera(o) {
    const nom = o.nominale, t = potenzaA(o.modo, o.punti, o.te), i = t * o.fAltro, tub = i * o.fTubi;
    let b = 0; if (o.modo === "caldo" && o.brina) b = B.brina(o.te, o.ur).perdita * (1 - 1 / caldo(o.cop).cop(o.te, 20));
    const br = tub * (1 - b), vera = br * (1 - o.tara), utile = Math.min(vera, o.interne);
    return { passi: [nom, t, i, tub, br, vera, utile], brina: b, vera, utile, perUnita: Math.min(1, vera / o.interne) };
  }
  // controllo di coerenza dei punti di catalogo: [{ modo, t, carico %, kw, cop }] → [{ i, testo }]
  function controllaPunti(p) {
    const e = [], di = (m) => (m === "caldo" ? "in caldo" : "in freddo");
    const eta = p.map((q) => { if (!fin(q.cop)) return null; const f = Math.max(0.3, Math.min(1, q.carico / 100)); return q.cop / (q.modo === "caldo" ? B.carnotCaldo(q.t - B.SALTI.evapAria * f, 20 + SALTO_CALDO * f) : B.carnotFreddo(27 - SALTO_FREDDO * f, q.t + B.SALTI.condAria * f)); });
    p.forEach((q, i) => {
      const pari = p.filter((z) => z.modo === q.modo && Math.abs(z.t - q.t) < 0.5), pieno = pari.find((z) => z.carico === 100);
      if (q.carico < 100 && pieno && q.kw > pieno.kw) e.push({ i, testo: `${di(q.modo)} a ${fmt(q.t, 0)} °C dà ${fmt(q.kw, 1)} kW al ${fmt(q.carico)} % e solo ${fmt(pieno.kw, 1)} kW a pieno carico: le due righe non parlano della stessa marcia del compressore` });
      if (eta[i] !== null && (eta[i] < 0.2 || eta[i] > 0.7)) e.push({ i, testo: `${di(q.modo)} a ${fmt(q.t, 0)} °C e ${fmt(q.carico)} % la resa ${fmt(q.cop, 2)} è il ${fmt(100 * eta[i])} % del massimo teorico: di solito sta fra 20 e 70 %` });
      if (q.carico < 25 && fin(q.cop) && pari.some((z) => z !== q && fin(z.cop)) && pari.every((z) => z === q || !fin(z.cop) || z.cop < q.cop)) e.push({ i, testo: `${di(q.modo)} a ${fmt(q.t, 0)} °C la resa è la più alta proprio al ${fmt(q.carico)} % del carico: chiedi se comprende gli accendi e spegni` });
    });
    for (const m of ["caldo", "freddo"]) {
      const s = p.map((q, i) => ({ ...q, i })).filter((q) => q.modo === m && q.carico === 100).sort((a, b) => (m === "caldo" ? b.t - a.t : a.t - b.t));
      for (let k = 1; k < s.length; k++) { const a = s[k - 1], b = s[k], d = Math.abs(b.t - a.t), v = (b.kw / a.kw - 1) / Math.max(d, 0.1);
        if (d < 0.01) { if (Math.abs(b.kw - a.kw) > 0.01) e.push({ i: b.i, testo: `${di(m)} a ${fmt(b.t, 0)} °C ci sono due potenze diverse a pieno carico` }); }
        else if (v > 0.002) e.push({ i: b.i, testo: `${di(m)} la potenza piena cresce passando da ${fmt(a.t, 0)} a ${fmt(b.t, 0)} °C, mentre dovrebbe calare` });
        else if (v < -0.04) e.push({ i: b.i, testo: `${di(m)} la potenza piena crolla del ${fmt(-100 * (b.kw / a.kw - 1))} % fra ${fmt(a.t, 0)} e ${fmt(b.t, 0)} °C` }); }
    }
    return { segnalati: e, eta };
  }
  const potenza = {
    n: 37, id: "potenza", titolo: "Potenza vera, non di catalogo", clima: false,
    domanda: "Quanti kW restano davvero di un VRF o di uno split con il freddo e il caldo di progetto, i tubi lunghi, la brina e le unità interne collegate.",
    gruppi: [
      { titolo: "Potenza che serve", campi: [N("carico_f", "D'estate [kW]", 22, 0.5, 2000, 1), N("te_f", "T esterna di progetto d'estate [°C]", 36, 25, 50, 1), N("carico_c", "D'inverno [kW]", 20, 0.5, 2000, 1), N("te_c", "T esterna di progetto d'inverno [°C]", -5, -25, 10, 1), N("t_zero", "Sopra questa T non serve calore [°C]", 16, 10, 22, 1)] },
      { titolo: "Unità esterna, dati di targa", nota: "Valori di esempio. La targa è a 35 °C fuori e 27 °C dentro in freddo, a 7 °C fuori e 20 °C dentro in caldo.", campi: [N("pf", "Potenza in freddo [kW]", 28, 0.5, 2000, 1), N("pc", "Potenza in caldo [kW]", 31.5, 0.5, 2000, 1), N("cop", "COP a 7/20", 4, 1.5, 7, 2)] },
      { titolo: "Altri punti del catalogo", nota: "Punti di esempio: metti quelli del manuale. Le righe al 100 % servono alla potenza, le altre solo al controllo della tabella. Senza righe EuGEnio toglie il 2,2 % per grado sotto i 7 °C e l'1 % per grado sopra i 35 °C.",
        campi: [R("punti", "Punti del catalogo", [{ k: "modo", et: "Modo", tipo: "scelta", voci: [["caldo", "caldo"], ["freddo", "freddo"]] }, { k: "t", et: "T esterna [°C]", tipo: "num", min: -30, max: 55, dec: 1 }, { k: "carico", et: "Carico [%]", tipo: "num", min: 5, max: 100, dec: 0 }, { k: "kw", et: "Potenza [kW]", tipo: "num", min: 0.1, max: 2000, dec: 1 }, { k: "cop", et: "COP o EER", tipo: "num", min: 0.5, max: 15, dec: 2, facoltativo: true }],
          [["caldo", 2, 100, 28.5, 3.3], ["caldo", -5, 100, 25.5, 2.8], ["freddo", 40, 100, 26.6, 2.9]], { max: 30 })] },
      { titolo: "Tubi del gas", nota: "La lunghezza equivalente comprende le curve. I fattori stanno nei grafici del manuale: se li lasci vuoti il calcolo usa una stima prudente.",
        campi: [N("l_princ", "Tubo principale, lunghezza equivalente [m]", 40, 0, 300, 1), N("k_princ", "Quanto conta il principale", 1, 0.3, 1, 2, { aiuto: "1 = tutto. Meno di 1 solo se il manuale lo ammette con il tubo principale maggiorato." }), N("l_ramo", "Dal primo giunto all'unità più lontana [m]", 20, 0, 150, 1), N("disl", "Dislivello [m]", 12, 0, 120, 1),
          N("f_tubi_f", "Fattore dei tubi in freddo", null, 0.4, 1.05, 2, { facoltativo: true }), N("f_tubi_c", "Fattore dei tubi in caldo", null, 0.4, 1.05, 2, { facoltativo: true }), N("l_max", "Lunghezza massima del manuale [m]", null, 5, 500, 0, { facoltativo: true }), N("h_max", "Dislivello massimo del manuale [m]", null, 1, 150, 0, { facoltativo: true })] },
      { titolo: "Unità interne", nota: "Per uno split scrivi la potenza della sua unità interna.", campi: [N("int_f", "Somma delle potenze in freddo [kW]", 33.6, 0.5, 4000, 1), N("int_c", "Somma delle potenze in caldo [kW]", 37.5, 0.5, 4000, 1), N("accese", "Accese insieme [%]", 100, 5, 100, 0), N("ind_max", "Rapporto massimo interne/esterna del manuale [%]", null, 50, 250, 0, { facoltativo: true })] },
      { titolo: "Brina e cautela", campi: [S("sbrina", "Sbrinamenti", [["compresi", "già compresi nei dati di catalogo"], ["calcola", "non compresi: calcolali"]], "calcola"), N("ur", "Umidità dell'aria esterna d'inverno [%]", 85, 20, 100, 0, { se: (v) => v.sbrina === "calcola" }), N("f_alt_f", "Altro fattore in freddo", null, 0.5, 1.3, 2, { facoltativo: true, aiuto: "Dal manuale: per esempio temperatura interna diversa dalla targa." }), N("f_alt_c", "Altro fattore in caldo", null, 0.5, 1.3, 2, { facoltativo: true }), N("tara", "Cautela sul catalogo [%]", 0, 0, 30, 0)] },
    ],
    calcola(v) {
      if (v.t_zero <= v.te_c + 2) return { errore: "La temperatura senza riscaldamento deve superare di almeno 2 °C quella di progetto d'inverno." };
      const leq = lunghezzaEq(v.l_princ, v.k_princ, v.l_ramo), prud = tubiPrudente(leq), acc = v.accese / 100;
      const tutti = [{ modo: "caldo", t: 7, carico: 100, kw: v.pc, cop: v.cop }, { modo: "freddo", t: 35, carico: 100, kw: v.pf, cop: null }, ...v.punti], ctr = controllaPunti(tutti);
      const curva = (m) => { const q = new Map([[m === "caldo" ? 7 : 35, m === "caldo" ? v.pc : v.pf]]); v.punti.forEach((r) => { if (r.modo === m && r.carico === 100) q.set(r.t, r.kw); }); return [...q]; };
      const di = (modo, te, f) => { const c = modo === "caldo"; return potenzaVera({ modo, nominale: c ? v.pc : v.pf, punti: curva(modo), te, fTubi: f, fAltro: (c ? v.f_alt_c : v.f_alt_f) ?? 1, ur: v.ur, cop: v.cop, brina: v.sbrina === "calcola", tara: v.tara / 100, interne: acc * (c ? v.int_c : v.int_f) }); };
      const ff = v.f_tubi_f ?? prud, fc = v.f_tubi_c ?? prud, F = di("freddo", v.te_f, ff), Cc = di("caldo", v.te_c, fc), mF = 100 * (F.utile / v.carico_f - 1), mC = 100 * (Cc.utile / v.carico_c - 1);
      const copV = caldo(v.cop).cop(v.te_c, 20) * (1 - Cc.brina), carico = (te) => v.carico_c * Math.max(0, (v.t_zero - te) / (v.t_zero - v.te_c));
      let te = v.t_zero; while (te > -25 && di("caldo", te, fc).utile >= carico(te)) te -= 0.1; const basta = te <= -25;
      const teq = te + 0.1, ind = 100 * v.int_f / v.pf, xs = []; for (let x = Math.min(-15, Math.floor(v.te_c) - 3); x <= Math.ceil(v.t_zero); x++) xs.push(x);
      const senza = v.f_tubi_f === null || v.f_tubi_c === null, esito = (m) => (m < 0 ? `manca il ${fmt(-m, 1)} % di quanto serve` : `il margine è del ${fmt(m, 1)} %`);
      const nomi = ["catalogo", "temperatura esterna", "altro fattore", "tubi", "brina", "cautela", "unità interne accese"];
      const av = [];
      if (mF < 0 || mC < 0) av.push({ testo: `La macchina non copre ${mF < 0 && mC < 0 ? "né l'estate né l'inverno" : mF < 0 ? "l'estate" : "l'inverno"} di progetto.`, grave: true });
      if (senza) av.push({ testo: `Manca un fattore dei tubi: per ${fmt(leq)} m equivalenti il calcolo usa ${fmt(prud, 2)}, stima prudente di EuGEnio. Senza nessuna perdita avresti ${fmt(di("freddo", v.te_f, 1).utile, 1)} kW d'estate e ${fmt(di("caldo", v.te_c, 1).utile, 1)} kW d'inverno: prendi il valore vero dal manuale.` });
      if (v.l_max !== null && v.l_princ + v.l_ramo > v.l_max) av.push({ testo: `I tubi (${fmt(v.l_princ + v.l_ramo)} m) superano il massimo del manuale (${fmt(v.l_max)} m).`, grave: true });
      if (v.h_max !== null && v.disl > v.h_max) av.push({ testo: `Il dislivello (${fmt(v.disl)} m) supera il massimo del manuale (${fmt(v.h_max)} m).`, grave: true });
      if (v.ind_max !== null && ind > v.ind_max) av.push({ testo: `Le unità interne sono il ${fmt(ind)} % dell'esterna: il manuale ammette il ${fmt(v.ind_max)} %.`, grave: true });
      if (Math.min(F.perUnita, Cc.perUnita) < 0.995) av.push({ testo: `Con il ${fmt(v.accese)} % delle unità interne acceso, ognuna riceve al massimo il ${fmt(100 * F.perUnita)} % della sua potenza di targa d'estate e il ${fmt(100 * Cc.perUnita)} % d'inverno.` });
      if (ctr.segnalati.length) av.push({ testo: `Tabella di catalogo da chiarire con il costruttore: ${ctr.segnalati.slice(0, 4).map((x) => x.testo).join("; ")}.`, grave: true });
      return {
        frase: `Con ${fmt(v.te_c, 1)} °C fuori restano ${fmt(Cc.utile, 1)} kW dei ${fmt(v.pc, 1)} di targa: ${esito(mC)}. Con ${fmt(v.te_f, 1)} °C ne restano ${fmt(F.utile, 1)} su ${fmt(v.pf, 1)}: ${esito(mF)}.`,
        cifre: [{ v: Cc.utile, dec: 1, u: "kW", et: "potenza vera d'inverno", nota: `margine ${fmt(mC, 1)} %` }, { v: F.utile, dec: 1, u: "kW", et: "potenza vera d'estate", nota: `margine ${fmt(mF, 1)} %` }, { v: basta ? "sotto −25" : fmt(teq, 1), u: "°C", et: "fuori, fin dove basta da sola" }, { v: copV, dec: 2, et: "COP con il freddo di progetto", nota: `di targa ${fmt(v.cop, 2)}` }, { v: ind, u: "%", et: "unità interne rispetto all'esterna" }],
        avvisi: av,
        grafici: [{ titolo: "Dal catalogo alla potenza vera", tipo: "barre", x: nomi, serie: [{ nome: "inverno", y: Cc.passi, colore: 1 }, { nome: "estate", y: F.passi, colore: 2 }], assey: "kW" },
          { titolo: "D'inverno: potenza e richiesta", tipo: "linee", x: xs, serie: [{ nome: "potenza vera", y: xs.map((x) => di("caldo", x, fc).utile) }, { nome: "richiesta", y: xs.map(carico), tratto: "6 4" }], assex: "temperatura esterna [°C]", assey: "kW" }],
        tabelle: [{ titolo: "Passo per passo", testa: ["Dopo aver contato", "Inverno [kW]", "Estate [kW]"], dec: [null, 1, 1], righe: nomi.map((x, i) => [x, Cc.passi[i], F.passi[i]]), nota: `Lunghezza equivalente ${fmt(leq, 1)} m. Dislivello ${fmt(v.disl, 1)} m: la colonna di liquido pesa circa ${fmt(v.disl * 0.098, 1)} bar.` },
          { titolo: "Controllo dei punti di catalogo", testa: ["Modo", "T esterna [°C]", "Carico [%]", "Potenza [kW]", "COP o EER", "Quota del massimo teorico [%]", "Esito"], dec: [null, 1, 0, 1, 2, 0, null], righe: tutti.map((q, i) => [q.modo, q.t, q.carico, q.kw, q.cop, ctr.eta[i] === null ? null : 100 * ctr.eta[i], ctr.segnalati.some((x) => x.i === i) ? "da chiarire" : "coerente"]) }],
      };
    },
    metodo: ["Potenza vera = potenza di catalogo alla temperatura esterna · altro fattore · fattore dei tubi · (1 − brina) · (1 − cautela). Non può superare la somma delle unità interne accese.",
      "Fra due punti di catalogo la potenza segue una retta. Oltre l'ultimo punto continua con la stessa pendenza; dal lato facile resta costante.",
      "Lunghezza equivalente = tubo principale · quanto conta + ramo più lungo. Senza il fattore del manuale si toglie lo 0,25 % per metro, al massimo il 40 %: ipotesi prudente di EuGEnio.",
      "Brina: si calcola dall'umidità dell'aria, con la batteria 8 °C più fredda dell'aria e metà del calore di sbrinamento perso.",
      "Controllo della tabella: la resa di ogni punto è divisa per quella di Carnot fra le temperature del gas. I salti fra gas e aria (7 °C fuori e 22 °C dentro in caldo; 12 e 17 °C in freddo) calano con il carico, fino al 30 %. Le soglie 20 e 70 % sono ipotesi di EuGEnio."],
    limiti: ["I fattori cambiano da modello a modello: vale il manuale.", "Se il catalogo comprende già gli sbrinamenti, non toglierli due volte.", "Il dislivello si confronta con il limite del manuale, ma non cambia da solo la potenza calcolata: il suo effetto è nel fattore dei tubi.", "Verifica di massima, non sostituisce il programma di selezione del costruttore."],
    fonti: [["Ciclo di Carnot e bilancio di energia e di massa", null]],
  };

  // ------------------------------------------------------------------ 38. una macchina o più
  // o = { t, ur, p, qc, qf [kW per ora], kwc, kwf (totali di targa), cop, eer, phiMin, cd, guadagno, logica: "migliore"|"cascata"|"insieme", avvii, attesa [W], anni }
  function piuMacchine(o, quante) {
    const n = o.t.length, mc = caldo(o.cop), mf = freddo(o.eer), ris = quante.map((N_) => ({ n: N_, el: 0, oreC: 0, oreF: 0, minC: 0, minF: 0, avvii: 0, scoperto: 0, oreScoperte: 0, attesa: 0, elC: 0, elF: 0, resoC: 0, resoF: 0, fasce: new Array(6).fill(0) }));
    let calore = 0, fr = 0; const pc = [[7, o.kwc]], pf = [[35, o.kwf]];
    for (let i = 0; i < n; i++) {
      const te = o.t[i]; if (!fin(te)) continue;
      const c = o.qc[i] > 0, q = c ? o.qc[i] : o.qf[i]; let P0 = 0, resa = 1;
      if (q > 0) { if (c) { const cop = mc.cop(te, 20), b = B.brina(te, o.ur ? o.ur[i] : NaN, { p: o.p }).perdita * (1 - 1 / cop); P0 = potenzaA("caldo", pc, te) * (1 - b); resa = cop * (1 - b); calore += q; } else { P0 = potenzaA("freddo", pf, te); resa = mf.eer(te, 27); fr += q; } }
      for (const r of ris) {
        if (!(q > 0)) { r.attesa += r.n * o.attesa / 1000; continue; }
        const Pu = P0 / r.n, minN = Math.min(r.n, Math.max(1, Math.ceil(q / Pu - 1e-9))), d = Math.min(q, r.n * Pu), costo = (k) => d / (resa * B.caricoParziale(d / (k * Pu), { phiMin: o.phiMin, cd: o.cd, guadagno: o.guadagno }));
        let acc = o.logica === "insieme" ? r.n : minN, e = costo(acc);
        if (o.logica === "migliore") for (let k = minN + 1; k <= r.n; k++) { const z = costo(k); if (z < e + (k - acc) * o.attesa / 1000 - 1e-9) { acc = k; e = z; } }
        const phi = d / (acc * Pu); r.el += e; if (c) { r.elC += e; r.resoC += d; } else { r.elF += e; r.resoF += d; } r.attesa += (r.n - acc) * o.attesa / 1000;
        if (q - d > 1e-6) { r.scoperto += q - d; r.oreScoperte++; }
        if (c) { r.oreC++; r.fasce[Math.min(5, phi < 0.1 ? 0 : phi < 0.25 ? 1 : phi < 0.5 ? 2 : phi < 0.75 ? 3 : phi < 0.999 ? 4 : 5)]++; } else r.oreF++;
        if (phi < o.phiMin) { const x = phi / o.phiMin; r.avvii += acc * 4 * o.avvii * x * (1 - x); if (c) r.minC++; else r.minF++; }
      }
    }
    return { ris, calore, freddo: fr };
  }
  const macchine = {
    n: 38, id: "macchine", titolo: "Una macchina grande o più piccole", clima: true,
    domanda: "Se la taglia è scelta sull'estate, quante ore d'inverno la macchina lavora sotto il suo minimo, e che cosa cambia con due o tre più piccole.",
    gruppi: [
      { titolo: "Che cosa serve all'edificio", campi: [N("picco_f", "Freddo nel giorno più caldo [kW]", 100, 1, 5000, 1), N("te_f", "T esterna di progetto d'estate [°C]", 35, 25, 48, 1), N("zero_f", "Sotto questa T non serve freddo [°C]", 22, 12, 30, 1), N("picco_c", "Caldo nel giorno più freddo [kW]", 45, 1, 5000, 1), N("te_c", "T esterna di progetto d'inverno [°C]", -5, -25, 10, 1), N("zero_c", "Sopra questa T non serve caldo [°C]", 16, 5, 22, 1), N("da", "Acceso dalle ore", 7, 0, 23, 0), N("a", "Alle ore", 20, 1, 24, 0), S("giorni", "Giorni", GIORNI, "tutti")] },
      { titolo: "Impianto, somma di tutte le unità esterne", campi: [N("kwf", "Potenza di targa in freddo, 35/27 [kW]", 112, 1, 10000, 1), N("kwc", "Potenza di targa in caldo, 7/20 [kW]", 125, 1, 10000, 1), N("eer", "EER di targa", 3.6, 1.5, 7, 2), N("cop", "COP di targa", 4, 1.5, 7, 2), S("logica", "Come partono", [["migliore", "quante ne conviene, ora per ora"], ["cascata", "la successiva solo quando la prima è piena"], ["insieme", "sempre tutte insieme"]], "migliore")] },
      { titolo: "Carico parziale", nota: "Ipotesi da sostituire con i dati del costruttore. Fino al minimo lo scambio migliora e la resa può salire; sotto il minimo la macchina accende e spegne.", campi: [N("minimo", "Minimo di ogni macchina [% della potenza]", 25, 5, 80, 0), N("guadagno", "Resa in più al carico minimo [%]", 15, -30, 60, 0), N("cd", "Perdita per accendi e spegni [%]", 15, 0, 50, 0), N("avvii", "Avviamenti massimi all'ora", 6, 1, 20, 0), N("attesa", "Assorbimento da ferma, ogni macchina [W]", 80, 0, 2000, 0)] },
      { titolo: "Unità interne", campi: [N("interne", "Somma delle potenze in freddo [kW]", 150, 1, 20000, 1, { facoltativo: true }), N("piccola", "Unità interna più piccola [kW]", 2.2, 0.5, 100, 1, { facoltativo: true })] },
    ],
    calcola(v, x) {
      if (v.zero_c <= v.te_c + 2 || v.te_f <= v.zero_f + 2) return { errore: "Le temperature senza carico devono distare almeno 2 °C da quelle di progetto." };
      if (v.zero_f < v.zero_c) return { errore: "La temperatura sotto cui non serve freddo non può stare sotto quella sopra cui non serve caldo." };
      const { t, ur, p } = x.serie, qc = B.carico(t, x.ore, { picco: v.picco_c, tProgetto: v.te_c, tZero: v.zero_c, oraDa: v.da, oraA: v.a, giorni: v.giorni }), qf = B.carico(t, x.ore, { picco: v.picco_f, tProgetto: v.te_f, tZero: v.zero_f, oraDa: v.da, oraA: v.a, giorni: v.giorni });
      const { ris, calore, freddo: fr } = piuMacchine({ t, ur, p, qc, qf, kwc: v.kwc, kwf: v.kwf, cop: v.cop, eer: v.eer, phiMin: v.minimo / 100, cd: v.cd / 100, guadagno: v.guadagno / 100, logica: v.logica, avvii: v.avvii, attesa: v.attesa }, [1, 2, 3, 4]), a = x.anni;
      if (!(ris[0].oreC > 0)) return { errore: "In questo comune, con questi dati, non serve mai riscaldamento." };
      const tot = (r) => (r.el + r.attesa) / a, pcMin = potenzaA("caldo", [[7, v.kwc]], v.te_c), pfMax = potenzaA("freddo", [[35, v.kwf]], v.te_f), [u, d] = ris, migliore = ris.reduce((m, r) => (tot(r) < tot(m) ? r : m)), quota = (r) => 100 * r.minC / r.oreC, diff = tot(u) - tot(d);
      const av = [], sovra = v.interne === null ? null : 100 * v.interne / v.picco_f;
      if (quota(u) > 30) av.push({ testo: `Una macchina sola è troppo grande per l'inverno: accende e spegne per il ${fmt(quota(u))} % delle ore di riscaldamento.`, grave: true });
      if (v.logica === "insieme") av.push({ testo: "Se partono sempre tutte insieme, più macchine piccole hanno lo stesso minimo di una grande: il vantaggio c'è solo se la regolazione ne ferma qualcuna." });
      if (sovra > 150) av.push({ testo: `Le unità interne sommano il ${fmt(sovra)} % del picco estivo: controlla che non abbiano gonfiato la taglia dell'esterna.` });
      if (u.oreScoperte / a >= 1) av.push({ testo: `Per ${fmt(u.oreScoperte / a)} ore l'anno la potenza non basta: mancano ${fmt(u.scoperto / a)} kWh.`, grave: u.scoperto > 0.01 * (calore + fr) });
      return {
        frase: `A ${x.comune} una macchina sola lavora sotto il minimo per ${fmt(u.minC / a)} ore l'anno di riscaldamento (${fmt(quota(u))} %); con due ${d.minC < u.minC ? "scendono a" : "restano"} ${fmt(d.minC / a)} (${fmt(quota(d))} %).`,
        cifre: [{ v: quota(u), u: "%", et: "ore di riscaldamento sotto il minimo, una macchina" }, { v: quota(d), u: "%", et: "le stesse ore con due macchine" }, { v: Math.abs(diff) / tot(u) * 100, dec: 1, u: "%", et: `elettricità in ${diff >= 0 ? "meno" : "più"} con due macchine`, nota: `${fmt(Math.abs(diff))} kWh/anno` }, { v: migliore.n, et: "il numero di macchine che consuma meno", nota: `${fmt(tot(migliore))} kWh/anno` }, { v: 100 * v.kwf / v.picco_f, u: "%", et: "potenza di targa sul picco estivo", nota: `d'inverno ${fmt(100 * v.kwc / v.picco_c)} %` }],
        avvisi: av,
        grafici: [{ titolo: "D'inverno, a quale carico lavora la macchina accesa", tipo: "barre", x: ["<10 %", "10–25", "25–50", "50–75", "75–100", "piena"], serie: ris.slice(0, 3).map((r) => ({ nome: r.n === 1 ? "una macchina" : `${fmt(r.n)} macchine`, y: r.fasce.map((z) => z / a) })), assex: "carico della macchina [%]", assey: "ore/anno" }],
        tabelle: [{ titolo: "Da una a quattro macchine, stessa potenza totale", testa: ["Macchine", "Ore sotto il minimo, caldo", "Ore sotto il minimo, freddo", "Avviamenti per macchina all'anno", "Elettricità [kWh/anno]", "di cui a macchina ferma", "Resa media in caldo", "Resa media in freddo"], dec: [0, 0, 0, 0, 0, 0, 2, 2], righe: ris.map((r) => [r.n, r.minC / a, r.minF / a, r.avvii / a / r.n, tot(r), r.attesa / a, r.elC > 0 ? r.resoC / r.elC : null, r.elF > 0 ? r.resoF / r.elF : null]), nota: "Le rese non contano l'assorbimento a macchina ferma." },
          { titolo: "Minimo e guasto", testa: ["Macchine", "Minimo di una macchina in freddo [kW]", "Unità interne piccole da tenere accese", "Con una ferma: estate coperta [%]", "Con una ferma: inverno coperto [%]"], dec: [0, 1, 0, 0, 0], righe: ris.map((r) => { const m = v.kwf / r.n * v.minimo / 100, k = (r.n - 1) / r.n; return [r.n, m, v.piccola === null ? null : Math.ceil(m / v.piccola - 1e-9), Math.min(100, 100 * k * pfMax / v.picco_f), Math.min(100, 100 * k * pcMin / v.picco_c)]; }) }],
      };
    },
    metodo: ["Ogni ora il caldo o il freddo richiesto cresce in linea retta con la temperatura esterna. Il carico della macchina è la richiesta divisa per la potenza delle macchine accese a quella temperatura.",
      "Potenza: meno 2,2 % per grado sotto i 7 °C, meno 1 % per grado sopra i 35 °C, meno la brina. Resa: ciclo di Carnot tarato sulla targa, con il gas che in caldo condensa 22 °C sopra l'aria della stanza e in freddo evapora 17 °C sotto.",
      "Fra il minimo e il pieno carico la resa passa in linea retta dal guadagno indicato a zero. Sotto il minimo si toglie la perdita per accendi e spegni, in proporzione a quanto si sta sotto.",
      "«Quante ne conviene» confronta ogni ora tutti i numeri di macchine che coprono la richiesta e sceglie il consumo più basso. Se la prima deve riempirsi prima che parta la seconda, lavora a carico alto e perde il guadagno del carico parziale.",
      "Avviamenti all'ora ≈ 4 · massimo · x · (1 − x), dove x è il carico diviso il minimo: il massimo si ha a metà."],
    limiti: ["A carico parziale si può rendere di più o di meno: dipende da quanto si sta sopra o sotto il minimo. Cambia i due valori e guarda l'effetto.", "Sbrinamenti e avviamenti veri dipendono dalla regolazione del costruttore.", "Non conta i tubi: le potenze vanno già corrette con il calcolo «Potenza vera»."],
    fonti: [["Ciclo di Carnot e bilancio di energia e di massa", null]],
  };

  // ------------------------------------------------------------------ 39. umidità
  const CP = 1.02, R_VAP = 2500;                                     // kJ/(kg·K), kJ/kg
  // temperatura della superficie della batteria dal rapporto sensibile/totale di targa a 27 °C e 19 °C di bulbo umido
  function superficie(shr, p = 101325) {
    const xi = P.xBulboUmido(27, 19, p), f = (T_) => R_VAP * (xi - P.xSat(T_, p)) / (CP * (27 - T_)) - (1 / shr - 1); let a = 2, b = P.tRugiada(xi, p);
    if (f(a) < 0) return 2; for (let i = 0; i < 50; i++) { const m = (a + b) / 2; if (f(m) > 0) a = m; else b = m; } return (a + b) / 2;
  }
  // equilibrio di un'ora: gv vapore [kg/h], me aria esterna [kg/h], xe, qs sensibile [kW], ti, tb superficie [°C] → x interna e acqua tolta [kg/h]
  function equilibrio(o) {
    const k = o.qs > 0 && o.ti > o.tb ? 3600 * o.qs / (CP * (o.ti - o.tb)) : 0, xb = P.xSat(o.tb, o.p), xs = P.xSat(o.ti, o.p);
    let xi = o.me + k > 0 ? (o.gv + o.me * o.xe + k * xb) / (o.me + k) : xs, tolta = k * (xi - xb);
    if (tolta < 0 || k === 0) { xi = o.me > 0 ? o.xe + o.gv / o.me : xs; tolta = 0; }
    return { x: Math.min(xi, xs), tolta: Math.max(0, tolta), k, xb };
  }
  function umiditaOre(o) {   // o = { te, xe, ore indici, p, ti, persone, sens, vap [g/h], aria [m³/h pers], altri [kW], h [kW/K], recS, recL, xTratta, shr, kw, ventola, urMax }
    const tb0 = superficie(o.shr, o.p), ps = P.psat(o.ti), rho = o.p / (287.055 * (o.ti + 273.15)), V = o.persone * o.aria, me = V * rho, xLim = P.xDaUR(o.ti, o.urMax, o.p), kNom = 3600 * o.kw * o.shr / (CP * (27 - tb0));
    const r = { tb0, n: 0, ferma: 0, oltre: 0, oltreF: 0, oltre65: 0, scoperte: 0, acqua: 0, ur: [], tolta: 0, extra: [], lim: xLim };
    for (const i of o.indici) {
      const te = o.te[i], xe = o.xe[i]; if (!fin(te) || !fin(xe)) continue;
      const qs = o.persone * o.sens / 1000 + o.altri + o.h * (te - o.ti) + RHO_CP * V * (1 - o.recS) * (te - o.ti) / 1000;
      const tb = o.ventola === "fissa" ? Math.max(tb0, o.ti - 3600 * Math.max(0, qs) / (CP * kNom)) : tb0, tratta = o.xTratta !== null, x0 = tratta ? Math.min(xe, o.xTratta) : xe, m = tratta ? me : me * (1 - o.recL);
      const e = equilibrio({ gv: o.persone * o.vap / 1000, me: m, xe: x0, qs, ti: o.ti, tb, p: o.p }), u = Math.min(100, 100 * P.pwDaX(e.x, o.p) / ps);
      r.n++; r.ur.push(u); r.tolta += e.tolta; const spenta = !(qs > 0); if (spenta) r.ferma++;
      if (u > o.urMax + 1e-6) { r.oltre++; if (spenta) r.oltreF++; } if (u > 65) r.oltre65++;
      if (qs + e.tolta * R_VAP / 3600 > o.kw) r.scoperte++;
      const g = Math.max(0, o.persone * o.vap / 1000 + m * (x0 - xLim) - e.k * Math.max(0, xLim - e.xb)); r.extra.push(g); r.acqua += g;
    }
    return r;
  }
  const umidita = {
    n: 39, id: "umidita", titolo: "Umidità con tanta gente", clima: true,
    domanda: "Con un locale affollato, a quale umidità si assesta la stanza e per quante ore il VRF o lo split non basta ad asciugarla.",
    gruppi: [
      { titolo: "Locale", campi: [N("persone", "Persone", 60, 1, 5000, 0), N("sens", "Calore di ogni persona [W]", 70, 30, 300, 0), N("vap", "Vapore di ogni persona [g/h]", 75, 20, 600, 0, { aiuto: "Seduti circa 50–80, in movimento molto di più." }), N("altri", "Luci, macchine e sole, in media [kW]", 2, 0, 500, 1), N("disp", "Dispersioni [W per °C]", 250, 0, 50000, 0), N("ti", "T interna voluta [°C]", 26, 20, 30, 1), N("ur_max", "Umidità massima accettata [%]", 60, 40, 80, 0)] },
      { titolo: "Aria esterna", campi: [N("aria", "Aria esterna a persona [m³/h]", 30, 0, 150, 0), N("rec_s", "Recupero di calore [%]", 0, 0, 90, 0), N("rec_l", "Recupero di umidità [%]", 0, 0, 90, 0, { aiuto: "Solo con ruote o pacchi che scambiano anche vapore." }), N("x_tratta", "Aria asciugata a parte fino a [g/kg]", null, 4, 14, 1, { facoltativo: true, aiuto: "Vuoto = l'aria esterna entra senza essere asciugata." })] },
      { titolo: "Macchina", nota: "Il rapporto fra potenza sensibile e totale sta nella scheda dell'unità interna, a 27 °C e 47 % circa: il valore di partenza è un esempio.", campi: [N("kw", "Potenza totale in freddo [kW]", 16, 1, 2000, 1), N("shr", "Potenza sensibile / totale", 0.75, 0.66, 0.95, 2), S("ventola", "Ventilatore interno", [["segue", "rallenta con il carico: la batteria resta fredda"], ["fissa", "sempre uguale: a carico basso la batteria si scalda"]], "segue")] },
      { titolo: "Quando", campi: [N("da", "Dalle ore", 9, 0, 23, 0), N("a", "Alle ore", 19, 1, 24, 0), S("giorni", "Giorni", GIORNI, "tutti"), N("mese_da", "Dal mese", 5, 1, 12, 0), N("mese_a", "Al mese", 9, 1, 12, 0)] },
    ],
    calcola(v, x) {
      const { t, ur, p } = x.serie, xe = new Float64Array(t.length), ind = [], sì = (m) => (v.mese_da <= v.mese_a ? m >= v.mese_da && m <= v.mese_a : m >= v.mese_da || m <= v.mese_a);
      for (let i = 0; i < t.length; i++) { if (!sì(x.ore.mese[i]) || !acceso(x.ore.ora[i], v.da, v.a) || (v.giorni === "feriali" && x.ore.dow[i] > 4) || !fin(t[i]) || !(ur[i] >= 0)) continue; xe[i] = P.xDaUR(t[i], ur[i], p); ind.push(i); }
      if (!ind.length) return { errore: "Nessuna ora di uso: controlla orario, giorni e mesi." };
      const base = { te: t, xe, indici: ind, p, ti: v.ti, sens: v.sens, vap: v.vap, aria: v.aria, altri: v.altri, h: v.disp / 1000, recS: v.rec_s / 100, recL: v.rec_l / 100, xTratta: v.x_tratta === null ? null : v.x_tratta / 1000, shr: v.shr, kw: v.kw, ventola: v.ventola, urMax: v.ur_max };
      const quote = [0.25, 0.5, 0.75, 1, 1.25], prove = quote.map((q) => umiditaOre({ ...base, persone: v.persone * q })), r = prove[3], a = x.anni, media = somma(r.ur) / r.n, picco = B.quantile(r.extra, 0.99), ur99 = B.quantile(r.ur, 0.99), pc = 100 * r.oltre / r.n;
      const fasce = [40, 45, 50, 55, 60, 65, 70, 75, 80, 101], conta = fasce.map((b, j) => r.ur.filter((u) => u < b && (j === 0 || u >= fasce[j - 1])).length / a);
      const fissa = v.ventola === "segue" ? umiditaOre({ ...base, persone: v.persone, ventola: "fissa" }) : null, av = [];
      if (pc > 10) av.push({ testo: `L'umidità resta alta: servono un trattamento dell'aria esterna o un deumidificatore da circa ${fmt(picco, 1)} kg/h.`, grave: true });
      if (r.oltreF > 0) av.push({ testo: `In ${fmt(r.oltreF / a)} di queste ore fuori è fresco e la macchina è ferma: senza freddo da dare non asciuga.` });
      if (r.scoperte / r.n > 0.01) av.push({ testo: `Per ${fmt(r.scoperte / a)} ore l'anno la potenza non basta a tenere ${fmt(v.ti, 1)} °C: la stanza si scalda e i numeri sull'umidità sono solo indicativi.`, grave: true });
      if (fissa && fissa.oltre > 1.1 * r.oltre && fissa.oltre / a >= 5) av.push({ testo: `Se il ventilatore interno non rallenta con il carico, la batteria si scalda e le ore sopra il ${fmt(v.ur_max)} % diventano ${fmt(fissa.oltre / a)}: chiedi al costruttore come regola la temperatura del gas.`, grave: fissa.oltre / fissa.n > 0.1 });
      if (v.aria < 1) av.push({ testo: "Senza aria esterna il vapore delle persone esce solo dalla batteria: il ricambio va comunque garantito." });
      return {
        frase: pc < 1 ? `A ${x.comune}, con ${fmt(v.persone)} persone, la macchina tiene quasi sempre l'umidità sotto il ${fmt(v.ur_max)} %.` : `A ${x.comune}, con ${fmt(v.persone)} persone, l'umidità supera il ${fmt(v.ur_max)} % per ${fmt(r.oltre / a)} ore l'anno, il ${fmt(pc)} % di quelle di uso.`,
        cifre: [{ v: media, u: "%", et: "umidità media nelle ore di uso" }, { v: ur99, u: "%", et: "umidità superata solo nell'1 % delle ore" }, { v: r.oltre / a, u: "ore/anno", et: `sopra il ${fmt(v.ur_max)} %` }, { v: r.oltre65 / a, u: "ore/anno", et: "sopra il 65 %" }, { v: picco, dec: 1, u: "kg/h", et: "di acqua da togliere in più", nota: `per tenere il ${fmt(v.ur_max)} % nel 99 % delle ore` }, { v: r.tb0, dec: 1, u: "°C", et: "superficie della batteria, dalla targa" }],
        avvisi: av,
        grafici: [{ titolo: "Umidità nella stanza", tipo: "barre", x: fasce.map((b, j) => (j === 0 ? "<40" : b > 100 ? ">80" : `${fasce[j - 1]}–${b}`)), serie: [{ nome: "ore di uso", y: conta }], assex: "umidità relativa [%]", assey: "ore/anno" }],
        tabelle: [{ titolo: "E con più o meno persone?", testa: ["Persone", "Umidità media [%]", `Ore/anno sopra il ${fmt(v.ur_max)} %`, "Quota delle ore [%]", "Acqua da togliere in più [kg/h]", "Acqua tolta dalla macchina [litri/anno]"], dec: [0, 0, 0, 0, 1, 0], righe: prove.map((z, j) => [v.persone * quote[j], somma(z.ur) / z.n, z.oltre / a, 100 * z.oltre / z.n, B.quantile(z.extra, 0.99), z.tolta / a]), nota: "L'aria esterna cresce con le persone. Con pochissime persone la macchina lavora meno, quindi asciuga anche meno." }],
      };
    },
    metodo: ["Bilancio del vapore, ogni ora: vapore delle persone + aria esterna · (x fuori − x dentro) = acqua condensata sulla batteria. L'incognita è l'umidità della stanza.",
      "La macchina insegue la temperatura: dà solo il freddo sensibile che serve. Nel farlo condensa in proporzione alla differenza fra l'umidità della stanza e quella dell'aria satura alla temperatura della batteria.",
      "La temperatura della batteria si ricava dal rapporto sensibile/totale di targa, a 27 °C con 19 °C di bulbo umido. Per questo il rapporto vero cambia con l'umidità della stanza: più è umida, più la macchina asciuga.",
      "Con il ventilatore sempre uguale la batteria si scalda quando il carico cala, e può smettere di condensare."],
    limiti: ["Ogni ora è trattata come una situazione stabile, senza memoria della precedente.", "Il sole è un valore medio: non segue l'ora né l'orientamento.", "Le spinte a ventilatore minimo o il modo «deumidifica» non sono simulati."],
    fonti: [["Equazioni dell'aria umida: ASHRAE Handbook Fundamentals 2017, cap. 1", null], ["Bilancio di energia e di massa", null]],
  };

  // ------------------------------------------------------------------ 40. ripartizione
  // arrotonda a dec decimali con i resti maggiori: la somma è sempre il totale arrotondato
  function resti(valori, totale, dec) {
    const k = 10 ** dec, s = somma(valori), T_ = Math.round(totale * k); if (!(s > 0)) return valori.map(() => 0);
    const e = valori.map((x) => x / s * T_), g = e.map((x) => Math.floor(x + 1e-9)); let m = T_ - somma(g);
    e.map((x, i) => [x - g[i], i]).sort((a, b) => b[0] - a[0] || a[1] - b[1]).forEach(([, i]) => { if (m > 0) { g[i]++; m--; } });
    return g.map((x) => x / k);
  }
  // righe = [{ nome, mq, kw, ore, apertura % | null }]; fisso 0–1; base "mq"|"kw"|"uguali". Righe con lo stesso nome = una utenza
  function ripartisci(righe, fisso, base) {
    const u = new Map(); righe.forEach((r, i) => { const n = String(r.nome || "").trim() || `Utenza ${i + 1}`, x = u.get(n) || { nome: n, mq: 0, kw: 0, uso: 0 }; x.mq += r.mq || 0; x.kw += r.kw; x.uso += r.kw * r.ore * (r.apertura === null ? 1 : r.apertura / 100); u.set(n, x); });
    const l = [...u.values()], f = l.map((x) => (base === "mq" ? x.mq : base === "kw" ? x.kw : 1)), F_ = somma(f), U = somma(l.map((x) => x.uso));
    return l.map((x, i) => { const qf = F_ > 0 ? f[i] / F_ : null, qu = U > 0 ? x.uso / U : null; return { ...x, qf, qu, quota: (fisso > 0 ? fisso * (qf ?? NaN) : 0) + (fisso < 1 ? (1 - fisso) * (qu ?? NaN) : 0) }; });
  }
  const riparti = {
    n: 40, id: "riparti", titolo: "Dividere i consumi fra più utenze", clima: false,
    domanda: "Un solo VRF e più negozi, uffici o enti: quanti kWh toccano a ciascuno, con una regola scritta e una somma che torna sempre.",
    gruppi: [
      { titolo: "Consumo da dividere", campi: [N("kwh", "Elettricità del periodo [kWh]", 12000, 1, 1e8, 0, { aiuto: "Dal contatore dell'unità esterna, non da quello di tutto l'edificio." }), N("prezzo", "Prezzo dell'elettricità [€/kWh]", null, 0.01, 2, 4, { facoltativo: true, aiuto: "Facoltativo: senza prezzo si vedono solo i kWh." })] },
      { titolo: "Parte fissa", nota: "Attesa, resistenze e perdite ci sono anche per chi non accende. Il modo più solido per stimarla è leggere la potenza a impianto fermo.", campi: [S("come", "Come la stimi", [["quota", "una quota del totale"], ["fermo", "dalla potenza a impianto fermo"]], "quota"), N("fissa", "Parte fissa [%]", 15, 0, 100, 0, { se: (v) => v.come === "quota" }), N("watt", "Potenza a impianto fermo [W]", 150, 0, 100000, 0, { se: (v) => v.come === "fermo" }), N("ore_p", "Ore del periodo", 8760, 1, 8784, 0, { se: (v) => v.come === "fermo" }), S("base", "Si divide in base a", [["mq", "superficie"], ["kw", "potenza delle unità interne"], ["uguali", "parti uguali"]], "mq")] },
      { titolo: "Utenze", nota: "Una riga per ogni gruppo di unità interne. Righe con lo stesso nome si sommano: scrivi la superficie una volta sola. Le righe restano nel tuo browser e non entrano nel collegamento da condividere.",
        campi: [R("utenze", "Utenze", [{ k: "nome", et: "Nome", tipo: "testo" }, { k: "mq", et: "Superficie [m²]", tipo: "num", min: 0, max: 1e6, dec: 1 }, { k: "kw", et: "Unità interne [kW]", tipo: "num", min: 0, max: 5000, dec: 1 }, { k: "ore", et: "Ore accese", tipo: "num", min: 0, max: 8784, dec: 0 }, { k: "apertura", et: "Apertura media valvola [%]", tipo: "num", min: 0, max: 100, dec: 0, facoltativo: true }],
          [["Negozio A", 120, 14, 2400, null], ["Negozio B", 80, 9, 1800, null], ["Ufficio C", 60, 7.1, 1100, null]], { max: 60, personale: true })] },
    ],
    calcola(v) {
      if (!v.utenze.length) return { errore: "Scrivi almeno una utenza." };
      const fisso = v.come === "fermo" ? v.watt / 1000 * v.ore_p / v.kwh : v.fissa / 100;
      if (fisso > 1) return { errore: `A impianto fermo se ne andrebbero ${fmt(v.watt / 1000 * v.ore_p)} kWh, più del consumo totale: controlla potenza, ore e kWh.` };
      const u = ripartisci(v.utenze, fisso, v.base);
      if (fisso > 0 && u[0].qf === null) return { errore: v.base === "mq" ? "Mancano le superfici: servono per dividere la parte fissa." : "Mancano le potenze delle unità interne: servono per dividere la parte fissa." };
      if (fisso < 1 && u[0].qu === null) return { errore: "Nessuna utenza ha ore e potenza: la parte a consumo non si può dividere." };
      const q = u.map((x) => x.quota), kwh = resti(q, v.kwh, 0), eu = v.prezzo === null ? null : resti(q, v.kwh * v.prezzo, 2), cento = resti(q, 100, 1), miste = v.utenze.some((r) => r.apertura === null) && v.utenze.some((r) => r.apertura !== null);
      const g = kwh.indexOf(Math.max(...kwh)), estremi = u.map((x) => [x.qf, x.qu].filter((y) => y !== null)), scarto = Math.max(...estremi.map((e) => Math.max(...e) - Math.min(...e)));
      const av = [{ testo: "È una ripartizione con una regola concordata, non una misura: non vale come contabilizzazione né per fatturare energia. Falla approvare prima da tutti." }];
      if (miste) av.push({ testo: "Solo alcune righe hanno l'apertura della valvola: le altre contano come sempre aperte e pagano di più. Scrivila per tutte o per nessuna.", grave: true });
      else if (v.utenze.every((r) => r.apertura === null)) av.push({ testo: "Senza l'apertura delle valvole un'unità accesa a carico basso conta come una a pieno carico. Il centralizzatore spesso la registra." });
      if (fisso < 1 && v.base === "mq" && v.utenze.some((r) => r.kw * r.ore === 0)) av.push({ testo: "Chi non ha acceso paga solo la parte fissa." });
      const tab = { titolo: "Ripartizione", testa: ["Utenza", "Quota [%]", "Totale [kWh]", "di cui parte fissa [kWh]", "di cui a consumo [kWh]", ...(eu ? ["Importo [€]"] : [])], dec: [null, 1, 0, 1, 1, 2],
        righe: [...u.map((x, i) => { const pf = fisso * (x.qf ?? 0) * v.kwh; return [x.nome, cento[i], kwh[i], pf, x.quota * v.kwh - pf, ...(eu ? [eu[i]] : [])]; }), ["Somma", +somma(cento).toFixed(1), somma(kwh), fisso * v.kwh, (1 - fisso) * v.kwh, ...(eu ? [+somma(eu).toFixed(2)] : [])]], nota: "I totali sono arrotondati in modo che la somma torni esatta; le due parti sono mostrate prima dell'arrotondamento." };
      return {
        frase: `${u[g].nome} ha la quota più alta: ${fmt(kwh[g])} kWh su ${fmt(somma(kwh))}, il ${fmt(cento[g], 1)} %.`,
        cifre: [{ v: somma(kwh), u: "kWh", et: "ripartiti, uguali al totale letto" }, { v: fisso * v.kwh, u: "kWh", et: "parte fissa", nota: `${fmt(100 * fisso, 1)} % del totale` }, { v: (1 - fisso) * v.kwh, u: "kWh", et: "parte a consumo" }, ...(eu ? [{ v: somma(eu), dec: 2, u: "€", et: "importo diviso" }] : []), { v: 100 * scarto, u: "punti %", et: "differenza massima fra le due regole", nota: "solo fissa o solo a consumo" }],
        avvisi: av,
        grafici: [{ titolo: "A chi vanno i kWh", tipo: "barre", x: u.map((x) => x.nome), serie: [{ nome: "parte fissa", y: u.map((x) => fisso * (x.qf ?? 0) * v.kwh), colore: 2 }, { nome: "a consumo", y: u.map((x) => (1 - fisso) * (x.qu ?? 0) * v.kwh), colore: 1 }], assey: "kWh" }],
        tabelle: [tab, { titolo: "Quanto pesa la regola scelta", testa: ["Utenza", "Tutto come la parte fissa [kWh]", "Regola scelta [kWh]", "Tutto a consumo [kWh]"], dec: [null, 0, 0, 0], righe: u.map((x, i) => [x.nome, x.qf === null ? null : x.qf * v.kwh, kwh[i], x.qu === null ? null : x.qu * v.kwh]) }],
      };
    },
    metodo: ["Quota di una utenza = parte fissa · (sua base / somma delle basi) + parte a consumo · (kW · ore · apertura / somma di tutti).",
      "I kWh e gli euro si arrotondano per difetto; le unità che mancano vanno a chi ha il resto più grande. Così la somma è sempre il totale di partenza."],
    limiti: ["La potenza di targa delle unità interne non è quella resa in ogni momento.", "Caldo e freddo sono trattati insieme: se vuoi distinguerli ripeti il calcolo per stagione.", "Una misura vera richiede contatori dedicati."],
    fonti: [["Ripartizione proporzionale con il metodo dei resti maggiori", null]],
  };

  // ------------------------------------------------------------------ 41. calore reso dal contatore elettrico
  // resa a te da uno o due punti: la quota di Carnot passa in linea retta dal primo al secondo punto e poi resta costante
  function resaCaldo(cop, t2, cop2) {
    const a = caldo(cop); if (!fin(cop2)) return (te, ti) => a.cop(te, ti);
    const b = caldo(cop2, t2), r = b.eta / a.eta; return (te, ti) => Math.max(1, a.cop(te, ti) * (1 + (r - 1) * Math.max(0, Math.min(1, (7 - te) / (7 - t2)))));
  }
  // u relativa del calore: resa (errore comune a tutti i mesi), contatore e attesa; e, att [kWh]
  const erroreCalore = (e, att, uCop, uE, uAtt) => { const n = e - att; return n > 0 ? Math.sqrt(uCop ** 2 + (uE * e / n) ** 2 + (uAtt * att / n) ** 2) : 0; };
  // resa media di un mese: peso = richiesta dell'ora. q, resa(i) → Σq / Σ(q/resa)
  function resaPesata(q, mese, resa) { const n = new Array(12).fill(0), d = new Array(12).fill(0); for (let i = 0; i < q.length; i++) if (q[i] > 0) { const k = mese[i] - 1; n[k] += q[i]; d[k] += q[i] / resa(i); } return n.map((x, k) => (d[k] > 0 ? x / d[k] : null)); }
  const GMESE = [31, 28.25, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
  const calore = {
    n: 41, id: "calore", titolo: "Calore reso dal solo contatore elettrico", clima: true,
    domanda: "Hai solo i kWh elettrici del VRF o dello split: quanto caldo e quanto freddo ha dato, e con quale incertezza.",
    gruppi: [
      { titolo: "Letture del contatore", nota: "Serve il contatore della macchina, non quello di tutto l'edificio. Nei mesi misti dividi i kWh in due righe, se puoi.", campi: [R("letture", "Consumi per mese", [{ k: "mese", et: "Mese", tipo: "scelta", voci: MESI.map((m, i) => [String(i + 1), m]) }, { k: "uso", et: "Uso", tipo: "scelta", voci: [["caldo", "caldo"], ["freddo", "freddo"]] }, { k: "kwh", et: "Elettricità [kWh]", tipo: "num", min: 0, max: 1e7, dec: 0 }],
        [["1", "caldo", 1900], ["2", "caldo", 1500], ["3", "caldo", 900], ["6", "freddo", 700], ["7", "freddo", 1100], ["8", "freddo", 1000], ["11", "caldo", 950], ["12", "caldo", 1700]], { max: 24 }), N("attesa", "Assorbimento da ferma [W]", 80, 0, 50000, 0, { aiuto: "Leggilo di notte, a impianto spento." })] },
      { titolo: "Macchina", campi: [N("cop", "COP di targa a 7/20", 4, 1.5, 7, 2), N("t2", "Secondo punto: T esterna [°C]", -7, -25, 3, 1), N("cop2", "Secondo punto: COP", null, 1, 6, 2, { facoltativo: true }), N("eer", "EER di targa a 35/27", 3.6, 1.5, 7, 2), N("k", "Correzione di impianto", 0.9, 0.5, 1.3, 2, { aiuto: "Tubi, carico parziale, età. 1 = come da scheda. Il valore di partenza è un'ipotesi." }), N("scop", "SCOP di catalogo per confronto", null, 1.5, 7, 2, { facoltativo: true })] },
      { titolo: "Uso dell'edificio", campi: [N("ti_c", "T interna d'inverno [°C]", 20, 15, 25, 1), N("ti_f", "T interna d'estate [°C]", 26, 20, 30, 1), N("zero_c", "Sopra questa T non serve caldo [°C]", 16, 5, 22, 1), N("zero_f", "Sotto questa T non serve freddo [°C]", 22, 12, 30, 1), N("da", "Acceso dalle ore", 7, 0, 23, 0), N("a", "Alle ore", 20, 1, 24, 0), S("giorni", "Giorni", GIORNI, "tutti")] },
      { titolo: "Incertezza", campi: [N("e_cop", "Sulla resa della macchina [± %]", 20, 1, 60, 0), N("e_cont", "Sul contatore [± %]", 2, 0, 20, 1), N("e_att", "Sull'assorbimento da ferma [± %]", 50, 0, 100, 0)] },
    ],
    calcola(v, x) {
      if (!v.letture.length || !v.letture.some((r) => r.kwh > 0)) return { errore: "Scrivi almeno un mese con i suoi kWh." };
      const { t, ur, p } = x.serie, o = { oraDa: v.da, oraA: v.a, giorni: v.giorni, picco: 1 }, qc = B.carico(t, x.ore, { ...o, tProgetto: v.zero_c - 20, tZero: v.zero_c }), qf = B.carico(t, x.ore, { ...o, tProgetto: v.zero_f + 12, tZero: v.zero_f });
      const rc = resaCaldo(v.cop, v.t2, v.cop2 === null ? NaN : v.cop2), mf = freddo(v.eer), brinata = (te, u) => { const c = rc(te, v.ti_c); return c * (1 - B.brina(te, u, { p }).perdita * (1 - 1 / c)); };
      const tm = new Array(12).fill(0), nm = new Array(12).fill(0); for (let i = 0; i < t.length; i++) if (fin(t[i])) { tm[x.ore.mese[i] - 1] += t[i]; nm[x.ore.mese[i] - 1]++; }
      const resa = { caldo: resaPesata(qc, x.ore.mese, (i) => brinata(t[i], ur[i])), freddo: resaPesata(qf, x.ore.mese, (i) => mf.eer(t[i], v.ti_f)) }, strani = [], vuoti = [], U = [v.e_cop / 100, v.e_cont / 100, v.e_att / 100];
      const E = (m, u) => somma(v.letture.filter((r) => Number(r.mese) === m && r.uso === u).map((r) => r.kwh)), righe = [], tot = { caldo: { e: 0, a: 0, q: 0 }, freddo: { e: 0, a: 0, q: 0 } };
      for (let m = 1; m <= 12; m++) for (const u of ["caldo", "freddo"]) {
        const e = E(m, u); if (!(e > 0)) continue;
        const tutto = E(m, "caldo") + E(m, "freddo"), att = Math.min(e, v.attesa / 1000 * 24 * GMESE[m - 1] * e / tutto); if (att >= e) vuoti.push(MESI[m - 1]);
        let r = resa[u][m - 1]; if (r === null) { strani.push(`${u} a ${MESI[m - 1]}`); const te = nm[m - 1] ? tm[m - 1] / nm[m - 1] : u === "caldo" ? 7 : 30; r = u === "caldo" ? rc(te, v.ti_c) : mf.eer(te, v.ti_f); }
        r *= v.k; const q = (e - att) * r, s = erroreCalore(e, att, ...U); tot[u].e += e; tot[u].a += att; tot[u].q += q; righe.push({ m, u, e, att, r, q, s });
      }
      const banda = (z) => erroreCalore(z.e, z.a, ...U), c = tot.caldo, f = tot.freddo, uc = banda(c), uf = banda(f), parti = [];
      if (c.q + f.q <= 0) return { errore: "L'assorbimento da ferma supera i consumi letti: controlla i watt." };
      if (c.q > 0) parti.push(`${fmt(c.q)} kWh di caldo (fra ${fmt(c.q * (1 - uc))} e ${fmt(c.q * (1 + uc))})`); if (f.q > 0) parti.push(`${fmt(f.q)} kWh di freddo (fra ${fmt(f.q * (1 - uf))} e ${fmt(f.q * (1 + uf))})`);
      const av = [{ testo: "È una stima, non una misura: non è certificata, non vale per fatturare calore e non risulta accettata come prova per gli incentivi. Per quelli serve un contatore di energia termica." }];
      if (strani.length) av.push({ testo: `Con le temperature di ${x.comune} non risulta bisogno di ${strani.join(", ")}: la resa di quei mesi usa la temperatura media. Controlla mese, uso e soglie.` });
      if (vuoti.length) av.push({ testo: `A ${vuoti.join(", ")} i kWh letti non superano l'assorbimento da ferma: nessun calore reso.` });
      if (c.q > 0 && v.scop !== null) { const d = 100 * (c.e * v.scop / c.q - 1); av.push({ testo: `Moltiplicando i kWh per lo SCOP di catalogo avresti ${fmt(c.e * v.scop)} kWh di caldo, il ${fmt(Math.abs(d))} % in ${d >= 0 ? "più" : "meno"}.`, grave: Math.abs(d) > 100 * uc }); }
      return {
        frase: `Il contatore dice circa ${parti.join(" e ")}.`,
        cifre: [...(c.q > 0 ? [{ v: c.q, u: "kWh", et: "caldo reso", nota: `± ${fmt(100 * uc)} %` }, { v: c.q / c.e, dec: 2, et: "resa media in caldo", nota: "compreso il consumo da ferma" }] : []), ...(f.q > 0 ? [{ v: f.q, u: "kWh", et: "freddo reso", nota: `± ${fmt(100 * uf)} %` }, { v: f.q / f.e, dec: 2, et: "resa media in freddo", nota: "compreso il consumo da ferma" }] : []), { v: c.a + f.a, u: "kWh", et: "consumati da ferma nei mesi letti" }],
        avvisi: av,
        grafici: [{ titolo: "Energia resa, mese per mese", tipo: "barre", x: righe.map((r) => `${MESI[r.m - 1]}${righe.some((z) => z !== r && z.m === r.m) ? ` ${r.u}` : ""}`), serie: [{ nome: "minimo", y: righe.map((r) => r.q * (1 - r.s)), colore: 6 }, { nome: "stima", y: righe.map((r) => r.q), colore: 1 }, { nome: "massimo", y: righe.map((r) => r.q * (1 + r.s)), colore: 3 }], assey: "kWh/mese" }],
        tabelle: [{ titolo: "Mese per mese", testa: ["Mese", "Uso", "Letti [kWh]", "Da ferma [kWh]", "Resa", "Resi [kWh]", "Minimo [kWh]", "Massimo [kWh]"], dec: [null, null, 0, 0, 2, 0, 0, 0], righe: righe.map((r) => [MESI[r.m - 1], r.u, r.e, r.att, r.r, r.q, r.q * (1 - r.s), r.q * (1 + r.s)]), nota: "L'errore sulla resa è lo stesso in tutti i mesi: sommando i mesi non si riduce." }],
      };
    },
    metodo: ["Energia resa = (kWh letti − consumo da ferma) · resa media del mese · correzione di impianto.",
      "La resa media del mese pesa ogni ora di accensione con il bisogno di caldo o di freddo di quell'ora. A ogni ora la resa segue il ciclo di Carnot, tarato sulla targa: il gas condensa 22 °C sopra l'aria della stanza in caldo ed evapora 17 °C sotto in freddo. In caldo si toglie la brina.",
      "Con un secondo punto di catalogo la quota di Carnot passa in linea retta da un punto all'altro.",
      "Incertezza: radice della somma dei quadrati di resa, contatore e consumo da ferma."],
    limiti: ["Il clima è quello della serie scelta: se le letture sono di un anno preciso, scegli quell'anno.", "La correzione di impianto e il ± 20 % sono ipotesi di EuGEnio.", "Una macchina che perde gas rende meno e consuma di più: questo calcolo non se ne accorge e darebbe più calore del vero."],
    fonti: [["Ciclo di Carnot e propagazione degli errori", null]],
  };

  // ------------------------------------------------------------------ 42. tre casi particolari
  // scambio attraverso una porta aperta, aria ferma: W a dT [K]; n porte uguali
  const portaW = (larg, alt, dT, tm = 24, n = 1) => n * 1.2 * 1006 * 0.6 * larg / 3 * alt ** 1.5 * Math.sqrt(9.81 * Math.max(0, dT) / (tm + 273.15)) * dT;
  function saltoPorta(o) {   // dT che porta o.watt con la via migliore fra porta aperta e ventilatore
    const nat = o.aperta ? (o.watt / portaW(o.larg, o.alt, 1, o.tm, o.n)) ** (2 / 3) : Infinity, ven = o.vent > 0 ? o.watt / (RHO_CP * o.vent) : Infinity; return { nat, ven, dT: Math.min(nat, ven) };
  }
  // caldo e freddo insieme [kW], te °C: elettricità separata e con scambio interno
  function insieme(o) {
    const cop = caldo(o.cop).cop(o.te, 20), eer = freddo(o.eer).eer(o.te, 26), dentro = caldo(o.cop).eta * B.carnotCaldo(26 - SALTO_FREDDO, 20 + SALTO_CALDO);
    const qh = Math.min(o.caldo, o.freddo / (1 - 1 / dentro)), fr = qh * (1 - 1 / dentro), sep = o.caldo / cop + o.freddo / eer, rec = qh / dentro + (o.caldo - qh) / cop + (o.freddo - fr) / eer;
    return { cop, eer, dentro, qh, fr, sep, rec };
  }
  const miscelaAria = (v, modo) => { const V = v.pers * v.aria, q = V / v.v_unita, e = modo === "inverno" ? [v.te_c, v.ur_c, v.ti_c, v.uri_c] : [v.te_f, v.ur_f, v.ti_f, v.uri_f], p = 101325, xe = P.xDaUR(e[0], e[1], p), xi = P.xDaUR(e[2], e[3], p), te = e[0] + v.rec / 100 * (e[2] - e[0]), x1 = Math.min(xe, P.xSat(te, p));
    return { V, q, te, tm: e[2] + q * (te - e[2]), xm: xi + q * (x1 - xi), kw: modo === "inverno" ? RHO_CP * V * (e[2] - te) / 1000 : 1.2 / 3600 * V * (P.entalpia(te, x1) - P.entalpia(e[2], xi)) }; };
  // split accanto alla caldaia. o = { t, ur, p, mese, kwh (calore dell'edificio, per anno), anni, zero, quota 0–1, kw, cop, ti, rend, pEl, pGas [€/kWh di combustibile], soglia [°C] | null }
  // il calore annuo si distribuisce sulle ore in proporzione a (zero − Te); sotto la soglia, e oltre la potenza dello split, scalda la caldaia
  function splitCaldaia(o) {
    const n = o.t.length, m = caldo(o.cop), PASSO = 0.5, fasce = new Map(), prezzi = fin(o.pEl) && fin(o.pGas), pareggio = prezzi ? o.pEl * o.rend / o.pGas : null; let forma = 0;
    for (let i = 0; i < n; i++) if (o.t[i] < o.zero) forma += o.zero - o.t[i];
    if (!(forma > 0)) return null;
    for (let i = 0; i < n; i++) {
      const te = o.t[i]; if (!(te < o.zero)) continue;
      const q = o.kwh * o.anni * (o.zero - te) / forma * o.quota, c = m.cop(te, o.ti), b = B.brina(te, o.ur ? o.ur[i] : NaN, { p: o.p }).perdita * (1 - 1 / c), d = Math.min(q, potenzaA("caldo", [[7, o.kw]], te) * (1 - b));
      const k = Math.floor(te / PASSO), f = fasce.get(k) || { te: k * PASSO, ore: 0, q: 0, d: 0, e: 0 }; f.ore++; f.q += q; f.d += d; f.e += d / (c * (1 - b)); fasce.set(k, f);
    }
    const l = [...fasce.values()].sort((a, b) => b.te - a.te); let ottima = null;
    if (prezzi) { let g = 0, max = 0; ottima = Infinity; for (const f of l) { g += f.d * o.pGas / o.rend - f.e * o.pEl; if (g > max) { max = g; ottima = f.te; } } if (ottima === l[l.length - 1].te) ottima = -Infinity; }
    const soglia = fin(o.soglia) ? o.soglia : ottima === null ? -Infinity : ottima, z = { ore: 0, d: 0, e: 0, sotto: 0, manca: 0 };
    for (const f of l) if (f.te >= soglia - 1e-9) { z.ore += f.ore; z.d += f.d; z.e += f.e; z.manca += f.q - f.d; } else z.sotto += f.ore;
    const a = o.anni, d = z.d / a, e = z.e / a, comb = o.kwh / o.rend, resto = (o.kwh - d) / o.rend;
    return { pareggio, ottima, soglia, fasce: l, calore: d, elettrica: e, ore: z.ore / a, sotto: z.sotto / a, manca: z.manca / a, cop: e > 0 ? d / e : null, caldaia: o.kwh - d, combustibilePrima: comb, combustibile: resto, risparmio: prezzi ? (comb - resto) * o.pGas - e * o.pEl : null };
  }
  const ARIA = (v) => v.caso === "aria", PORTA = (v) => v.caso === "porta", INSIEME = (v) => v.caso === "insieme", CALDAIA = (v) => v.caso === "caldaia";
  const casi = {
    n: 42, id: "casi", titolo: "Aria esterna, più stanze, split e caldaia", clima: (v) => v.caso === "caldaia",
    domanda: "Quattro dubbi frequenti: aria di rinnovo dentro l'unità interna, uno split solo per più stanze, caldo e freddo nello stesso momento, split al posto dei radiatori in parte della casa.",
    gruppi: [
      { titolo: "Che cosa vuoi controllare", campi: [S("caso", "Caso", [["aria", "aria esterna nell'unità interna"], ["porta", "uno split per più stanze"], ["insieme", "caldo e freddo insieme"], ["caldaia", "split al posto dei radiatori in parte della casa"]], "aria")] },
      { titolo: "Locale e unità interna", se: ARIA, campi: [N("vol", "Volume del locale [m³]", 180, 5, 100000, 0), N("pers", "Persone", 12, 1, 5000, 0), N("aria", "Aria esterna a persona [m³/h]", 36, 1, 200, 0), N("v_unita", "Portata dell'unità interna [m³/h]", 1100, 50, 200000, 0), N("kw_f", "Potenza dell'unità in freddo [kW]", 7.1, 0.5, 1000, 1), N("kw_c", "Potenza dell'unità in caldo [kW]", 8, 0.5, 1000, 1), N("rec", "Recuperatore di calore [%]", 0, 0, 95, 0)] },
      { titolo: "Temperature e umidità", se: ARIA, campi: [N("te_c", "Inverno, fuori [°C]", -5, -25, 15, 1), N("ur_c", "Inverno, umidità fuori [%]", 85, 10, 100, 0), N("ti_c", "Inverno, dentro [°C]", 20, 15, 25, 1), N("uri_c", "Inverno, umidità dentro [%]", 40, 10, 80, 0), N("te_f", "Estate, fuori [°C]", 35, 25, 48, 1), N("ur_f", "Estate, umidità fuori [%]", 45, 10, 100, 0), N("ti_f", "Estate, dentro [°C]", 26, 20, 30, 1), N("uri_f", "Estate, umidità dentro [%]", 50, 20, 80, 0)] },
      { titolo: "Limiti del manuale", se: ARIA, nota: "Il campo di temperatura in aspirazione e la quota di aria esterna ammessa stanno nel manuale dell'unità interna. Il 20 % è un'ipotesi di EuGEnio.", campi: [N("q_max", "Aria esterna al massimo [% della portata]", 20, 1, 100, 0), N("t_min", "Aspirazione minima in caldo [°C]", null, 0, 25, 1, { facoltativo: true }), N("t_max", "Aspirazione massima in freddo [°C]", null, 20, 45, 1, { facoltativo: true })] },
      { titolo: "Stanza senza split", se: PORTA, campi: [N("watt", "Potenza che serve alla stanza [W]", 600, 20, 20000, 0), N("t_split", "T dove c'è lo split [°C]", 24, 15, 30, 1), S("stagione", "Stagione", [["estate", "estate, freddo"], ["inverno", "inverno, caldo"]], "estate"), N("dt_ok", "Differenza accettata [°C]", 2, 0.5, 8, 1)] },
      { titolo: "Passaggio dell'aria", se: PORTA, campi: [S("aperta", "Porta", [["si", "sempre aperta"], ["no", "chiusa"]], "si"), N("larg", "Larghezza [m]", 0.8, 0.3, 6, 2), N("alt", "Altezza [m]", 2.1, 0.5, 4, 2), N("vent", "Ventilatore di passaggio [m³/h]", 0, 0, 5000, 0, { aiuto: "0 = non c'è. L'aria deve poter tornare indietro." })] },
      { titolo: "Caldo e freddo nello stesso momento", se: INSIEME, campi: [N("q_c", "Caldo richiesto [kW]", 20, 0.1, 5000, 1), N("q_f", "Freddo richiesto [kW]", 12, 0.1, 5000, 1), N("ore", "Ore l'anno in cui succede", 1200, 1, 8760, 0), N("te", "T esterna media in quelle ore [°C]", 8, -15, 30, 1)] },
      { titolo: "Macchina", se: INSIEME, campi: [N("cop", "COP di targa a 7/20", 4, 1.5, 7, 2), N("eer", "EER di targa a 35/27", 3.6, 1.5, 7, 2), N("selettori", "Assorbimento in più dei selettori [W]", 60, 0, 10000, 0), N("prezzo", "Prezzo dell'elettricità [€/kWh]", null, 0.01, 2, 3, { facoltativo: true }), N("extra", "Spesa in più per il recupero [€]", null, 0, 1e7, 0, { facoltativo: true })] },
      { titolo: "Casa", se: CALDAIA, nota: "Solo riscaldamento: l'acqua calda resta alla caldaia e non va contata. Il calore annuo è quello dato alle stanze: consumo della caldaia per il suo rendimento.", campi: [N("casa", "Calore annuo per riscaldare [kWh]", 12000, 100, 1e7, 0), N("parte", "Parte della casa scaldata dagli split [%]", 50, 1, 100, 0), N("zero", "Sopra questa T non serve calore [°C]", 16, 5, 22, 1), N("ti", "T dell'aria nelle stanze [°C]", 20, 15, 25, 1)] },
      { titolo: "Split", se: CALDAIA, nota: "La targa è a 7 °C fuori e 20 °C nella stanza: qui non c'è acqua da scaldare.", campi: [N("s_kw", "Potenza in caldo di targa, somma degli split [kW]", 5, 0.5, 2000, 1), N("s_cop", "COP di targa a 7/20 degli split", 4, 1.5, 7, 2), N("soglia", "Torna alla caldaia sotto [°C]", null, -25, 20, 1, { facoltativo: true, aiuto: "Vuoto = con i prezzi la calcola EuGEnio; senza prezzi gli split restano accesi." })] },
      { titolo: "Caldaia e prezzi", se: CALDAIA, campi: [N("rend", "Rendimento della caldaia e dell'impianto [%]", 88, 40, 110, 0), N("pci", "Energia di un'unità di combustibile [kWh]", 9.525, 0.5, 20, 3, { aiuto: "Metano: 9,525 kWh per metro cubo standard, potere calorifico inferiore." }), N("p_gas", "Prezzo del combustibile [€ per unità]", null, 0.01, 20, 3, { facoltativo: true }), N("p_el", "Prezzo dell'energia elettrica [€/kWh]", null, 0.01, 2, 3, { facoltativo: true })] },
    ],
    calcola(v, x) {
      if (v.caso === "caldaia") {
        const { t, ur, p } = x.serie, pg = v.p_gas === null ? NaN : v.p_gas / v.pci, pe = v.p_el === null ? NaN : v.p_el, r = splitCaldaia({ t, ur, p, kwh: v.casa, anni: x.anni, zero: v.zero, quota: v.parte / 100, kw: v.s_kw, cop: v.s_cop, ti: v.ti, rend: v.rend / 100, pEl: pe, pGas: pg, soglia: v.soglia === null ? NaN : v.soglia });
        if (!r) return { errore: "In questo comune, con questi dati, non serve mai riscaldamento." };
        const prezzi = r.pareggio !== null, mai = r.ottima === Infinity, sempre = r.ottima === -Infinity, tx = (z) => (z === Infinity ? "mai conveniente" : z === -Infinity ? "nessuna" : `${fmt(z, 1)} °C`), av = [{ testo: "L'acqua calda è esclusa: resta alla caldaia, che quindi non si può togliere, con i suoi costi fissi." }], mm = v.parte / 100 * v.casa;
        if (!prezzi) av.push({ testo: "Scrivi i due prezzi per sapere sotto quale temperatura conviene tornare alla caldaia." });
        else if (mai) av.push({ testo: `Con questi prezzi serve un COP di almeno ${fmt(r.pareggio, 2)}: gli split non lo raggiungono in nessuna fascia di temperatura.`, grave: true });
        else if (v.soglia !== null && Math.abs(v.soglia - (sempre ? r.fasce[r.fasce.length - 1].te : r.ottima)) > 1) av.push({ testo: sempre ? "Con questi prezzi gli split convengono a ogni temperatura della serie: la soglia che hai scritto fa spendere di più." : `Con questi prezzi la soglia più conveniente è ${fmt(r.ottima, 1)} °C, non ${fmt(v.soglia, 1)}.` });
        if (r.manca > 0.02 * mm) av.push({ testo: `Nelle ore più fredde gli split non bastano per la loro parte di casa: ${fmt(r.manca)} kWh l'anno restano alla caldaia.`, grave: r.manca > 0.1 * mm });
        av.push({ testo: "Chiudi i radiatori nelle stanze servite dagli split, altrimenti la caldaia scalda lo stesso. Tieni gli split lontani dai radiatori accesi: leggono un'aria già calda." });
        const larghe = new Map(); for (const f of r.fasce) { const k = Math.floor(f.te / 3) * 3, g = larghe.get(k) || { ore: 0, d: 0, e: 0 }; g.ore += f.ore; g.d += f.d; g.e += f.e; larghe.set(k, g); }
        const L = [...larghe].sort((a, b) => a[0] - b[0]), cop = (g) => (g.e > 0 ? g.d / g.e : null);
        return {
          frase: r.calore > 0 ? `A ${x.comune} gli split danno ${fmt(r.calore)} kWh di calore l'anno, il ${fmt(100 * r.calore / v.casa)} % del totale, con ${fmt(r.elettrica)} kWh elettrici${prezzi && !mai && v.soglia === null ? (sempre ? ": convengono a ogni temperatura" : `: sotto ${fmt(r.ottima, 1)} °C conviene tornare alla caldaia`) : ""}.` : prezzi && v.soglia === null ? "Con questi prezzi gli split costano sempre più della caldaia: conviene lasciarli spenti." : "Con questa soglia gli split non si accendono mai.",
          cifre: [{ v: r.calore, u: "kWh/anno", et: "di calore dagli split" }, { v: r.elettrica, u: "kWh/anno", et: "di elettricità", nota: r.cop === null ? "split spenti" : `COP medio ${fmt(r.cop, 2)}, brina compresa` }, { v: r.caldaia, u: "kWh/anno", et: "di calore ancora dalla caldaia", nota: "senza acqua calda" }, { v: (r.combustibilePrima - r.combustibile) / v.pci, u: "unità/anno", et: "di combustibile in meno", nota: "metri cubi, se è metano" }, ...(prezzi ? [{ v: r.pareggio, dec: 2, et: "COP di pareggio" }, { v: r.risparmio, u: "€/anno", et: r.risparmio < 0 ? "risparmio: negativo, spendi di più" : "di risparmio sulle bollette" }] : [])],
          avvisi: av,
          grafici: [{ titolo: "Resa degli split e pareggio con la caldaia", tipo: "linee", x: L.map(([k]) => k + 1.5), serie: [{ nome: "COP degli split", y: L.map(([, g]) => cop(g) ?? NaN).map((y) => (fin(y) ? y : null)) }, ...(prezzi ? [{ nome: "COP di pareggio", y: L.map(() => r.pareggio), tratto: "6 4" }] : [])], assex: "temperatura esterna [°C]", assey: "COP" }],
          tabelle: [{ titolo: "Per temperatura esterna", testa: ["T esterna [°C]", "Ore/anno", "Calore possibile dagli split [kWh/anno]", "COP con la brina", ...(prezzi ? ["Costa meno"] : [])], dec: [null, 0, 0, 2], righe: L.map(([k, g]) => [`da ${fmt(k)} a ${fmt(k + 3)}`, g.ore / x.anni, g.d / x.anni, cop(g), ...(prezzi ? [cop(g) >= r.pareggio ? "split" : "caldaia"] : [])]), nota: `Soglia usata: ${tx(r.soglia)}. Ore di freddo sotto la soglia: ${fmt(r.sotto)} l'anno.` }],
        };
      }
      if (v.caso === "porta") {
        const r = saltoPorta({ watt: v.watt, larg: v.larg, alt: v.alt, tm: v.t_split, n: 1, aperta: v.aperta === "si", vent: v.vent }), est = v.stagione === "estate", s = est ? 1 : -1;
        if (!fin(r.dT)) return { errore: "Con la porta chiusa e senza ventilatore lo split non arriva nell'altra stanza." };
        const serve = v.watt / (RHO_CP * v.dt_ok), ok = r.dT <= v.dt_ok, xs = [0.5, 1, 1.5, 2, 2.5, 3, 4, 5, 6], nat = xs.map((d) => (v.aperta === "si" ? portaW(v.larg, v.alt, d, v.t_split) : 0)), fuori = r.dT > 12;
        return {
          frase: fuori ? `L'aria non basta: per portare ${fmt(v.watt)} W servirebbero ${fmt(r.dT)} °C di differenza. Serve una seconda unità.` : `La stanza senza split resta circa ${fmt(r.dT, 1)} °C più ${est ? "calda" : "fredda"}: ${fmt(v.t_split + s * r.dT, 1)} °C contro ${fmt(v.t_split, 1)}.`,
          cifre: [{ v: r.dT, dec: 1, u: "°C", et: "differenza fra le due stanze" }, { v: v.aperta === "si" ? portaW(v.larg, v.alt, v.dt_ok, v.t_split) : 0, u: "W", et: `passano dalla porta con ${fmt(v.dt_ok, 1)} °C di differenza` }, { v: serve, u: "m³/h", et: "ventilatore che serve", nota: `per restare entro ${fmt(v.dt_ok, 1)} °C` }],
          avvisi: [ok ? { testo: "La differenza è accettabile, ma ci vogliono ore per arrivarci e il rumore e la corrente d'aria restano dove c'è lo split." } : { testo: "La differenza supera quella accettata: meglio una seconda unità interna o un ventilatore di passaggio della portata indicata.", grave: true }, ...(est ? [{ testo: "Di giorno, con il sole sulla finestra, la potenza richiesta può raddoppiare: prova anche quel valore." }] : [])],
          grafici: [{ titolo: "Quanta potenza passa", tipo: "linee", x: xs, serie: [{ nome: "porta", y: nat }, ...(v.vent > 0 ? [{ nome: "ventilatore", y: xs.map((d) => RHO_CP * v.vent * d), tratto: "6 4" }] : []), { nome: "richiesta", y: xs.map(() => v.watt), tratto: "2 4" }], assex: "differenza fra le stanze [°C]", assey: "W" }],
          tabelle: [{ titolo: "Potenza che passa", testa: ["Differenza [°C]", "Dalla porta [W]", "Con il ventilatore [W]"], dec: [1, 0, 0], righe: xs.map((d, i) => [d, nat[i], RHO_CP * v.vent * d]) }],
        };
      }
      if (v.caso === "insieme") {
        const r = insieme({ caldo: v.q_c, freddo: v.q_f, te: v.te, cop: v.cop, eer: v.eer }), ris = (r.sep - r.rec) * v.ore - v.selettori / 1000 * v.ore, perc = 100 * ris / (r.sep * v.ore), eu = v.prezzo === null ? null : ris * v.prezzo, rientro = eu !== null && v.extra !== null ? (v.extra === 0 && eu > 0 ? 0 : eu > 0 ? v.extra / eu : Infinity) : null;
        return {
          frase: ris > 0 ? `Spostare il calore da una stanza all'altra fa risparmiare circa ${fmt(ris)} kWh elettrici l'anno, il ${fmt(perc)} % in quelle ore.` : "In queste condizioni il recupero non fa risparmiare: i selettori consumano più di quanto si recupera, o la resa interna non è migliore.",
          cifre: [{ v: ris, u: "kWh/anno", et: "elettricità risparmiata" }, { v: r.qh * v.ore, u: "kWh/anno", et: "di caldo dato con il calore tolto altrove" }, { v: (v.q_c + v.q_f) / r.rec, dec: 1, et: "resa complessiva con il recupero", nota: `separati ${fmt((v.q_c + v.q_f) / r.sep, 1)}` }, ...(eu === null ? [] : [{ v: eu, u: "€/anno", et: "risparmio" }]), ...(rientro === null ? [] : [{ v: rientro, dec: 1, u: "anni", et: "per rientrare della spesa in più" }])],
          avvisi: [{ testo: "Conta quante ore l'anno caldo e freddo servono davvero insieme: locali tecnici, esposizioni opposte, acqua calda. Senza quelle ore un impianto a recupero non si ripaga." }, ...(v.te > 20 ? [{ testo: "Con questa temperatura esterna di solito il caldo serve solo per l'acqua calda: a temperature più alte la resa è minore di quella calcolata." }] : [])],
          tabelle: [{ titolo: "Nelle ore in cui servono insieme", testa: ["Voce", "Separati", "Con recupero"], dec: [null, 2, 2], righe: [["Potenza elettrica [kW]", r.sep, r.rec + v.selettori / 1000], ["Caldo dato dallo scambio con l'esterno [kW]", v.q_c, v.q_c - r.qh], ["Freddo scaricato fuori [kW]", v.q_f, v.q_f - r.fr], ["Resa in caldo", r.cop, r.dentro]] }],
        };
      }
      const i = miscelaAria(v, "inverno"), e = miscelaAria(v, "estate"), q = 100 * i.q, ric = v.v_unita / v.vol;
      if (i.q > 1) return { errore: `Servono ${fmt(i.V)} m³/h di aria esterna ma l'unità ne muove ${fmt(v.v_unita)}: l'aria di rinnovo va portata a parte.` };
      const mi = v.t_min !== null && i.tm < v.t_min, me = v.t_max !== null && e.tm > v.t_max, no = q > v.q_max || mi || me, av = [];
      if (q > v.q_max) av.push({ testo: `L'aria esterna è il ${fmt(q)} % della portata, oltre il ${fmt(v.q_max)} % ammesso: portala con un impianto a parte, meglio se con il recuperatore.`, grave: true });
      if (mi) av.push({ testo: `D'inverno la miscela arriva a ${fmt(i.tm, 1)} °C, sotto il minimo del manuale.`, grave: true }); if (me) av.push({ testo: `D'estate la miscela arriva a ${fmt(e.tm, 1)} °C, sopra il massimo del manuale.`, grave: true });
      if (v.t_min === null || v.t_max === null) av.push({ testo: "Cerca nel manuale le temperature ammesse in aspirazione: sono il limite vero." });
      if (ric > 10) av.push({ testo: `L'unità muove ${fmt(ric, 1)} volumi l'ora: oltre 10 è facile sentire corrente d'aria.` }); else if (ric < 4) av.push({ testo: `L'unità muove solo ${fmt(ric, 1)} volumi l'ora: l'aria può distribuirsi male.` });
      av.push({ testo: "Quando l'unità si ferma o rallenta cambia anche l'aria esterna che entra: il rinnovo deve restare garantito." });
      return {
        frase: `L'aria esterna è il ${fmt(q)} % di quella mossa dall'unità: ${no ? "troppa, meglio portarla a parte" : "si può fare, se il manuale lo ammette"}. D'inverno occupa ${fmt(i.kw, 1)} kW su ${fmt(v.kw_c, 1)}, d'estate ${fmt(e.kw, 1)} su ${fmt(v.kw_f, 1)}.`,
        cifre: [{ v: i.V, u: "m³/h", et: "aria esterna che serve" }, { v: q, u: "%", et: "della portata dell'unità" }, { v: i.tm, dec: 1, u: "°C", et: "miscela d'inverno" }, { v: e.tm, dec: 1, u: "°C", et: "miscela d'estate" }, { v: ric, dec: 1, u: "volumi/h", et: "mossi dall'unità", nota: `aria nuova ${fmt(i.V / v.vol, 1)}` }],
        avvisi: av,
        tabelle: [{ titolo: "Inverno ed estate", testa: ["Voce", "Inverno", "Estate"], dec: [null, 1, 1], righe: [["Aria esterna dopo il recuperatore [°C]", i.te, e.te], ["Miscela in aspirazione [°C]", i.tm, e.tm], ["Umidità della miscela [g/kg]", 1000 * i.xm, 1000 * e.xm], ["Potenza presa dall'aria esterna [kW]", i.kw, e.kw], ["Quota della potenza dell'unità [%]", 100 * i.kw / v.kw_c, 100 * e.kw / v.kw_f], ["Potenza che resta per il locale [kW]", v.kw_c - i.kw, v.kw_f - e.kw]], nota: "D'estate la potenza è totale: sensibile più umidità." },
          { titolo: "Aria esterna che puoi mandare nell'unità", testa: ["Limite", "Portata [m³/h]", "Persone servite"], dec: [null, 0, 0], righe: [[`${fmt(v.q_max)} % della portata`, v.v_unita * v.q_max / 100, Math.floor(v.v_unita * v.q_max / 100 / v.aria + 1e-9)]] }],
      };
    },
    metodo: ["Aria esterna: miscela = T dentro + quota · (T fuori − T dentro), dopo il recuperatore. Potenza d'inverno = 0,34 · portata · differenza di temperatura; d'estate 0,33 · portata · differenza di entalpia, in W.",
      "I volumi l'ora mossi dall'unità sono la sua portata diviso il volume: l'aria esterna che passa dall'unità è già compresa.",
      "Porta aperta, aria ferma: portata = 0,6 · larghezza / 3 · altezza^1,5 · √(g · ΔT / T). La potenza cresce con ΔT^1,5. Se c'è anche un ventilatore conta la via migliore delle due, senza sommarle.",
      "Caldo e freddo insieme: la parte in equilibrio lavora fra il gas a 9 °C nelle stanze da raffrescare e a 42 °C in quelle da scaldare; il resto scambia con l'aria esterna come prima.",
      "Split al posto dei radiatori: il calore annuo si distribuisce sulle ore in proporzione al freddo; gli split ne danno la quota indicata, fin dove arriva la loro potenza. Il COP segue il ciclo di Carnot tarato a 7/20, con il gas che condensa 22 °C sopra l'aria della stanza, meno la brina.",
      "COP di pareggio = prezzo elettrico · rendimento della caldaia / prezzo di un kWh di combustibile. La soglia è la temperatura, a passi di mezzo grado, che dà la spesa annua più bassa."],
    limiti: ["La formula della porta vale con aria ferma e temperature uniformi: è un ordine di grandezza.", "L'aria della stanza dove c'è lo split non è uguale a quella letta dalla macchina.", "Il recupero è calcolato per ore tutte uguali; quelle vere vanno ricavate dai profili dei locali.", "Split e caldaia: carico legato solo alla temperatura esterna, senza sole né orari; non conta gli accendi e spegni, l'estate e le quote fisse delle bollette."],
    fonti: [["Equazioni dell'aria umida: ASHRAE Handbook Fundamentals 2017, cap. 1", null], ["Moto naturale attraverso un'apertura (equazione di Bernoulli) e ciclo di Carnot", null]],
  };

  const API = { strumenti: [potenza, macchine, umidita, riparti, calore, casi], caldo, freddo, potenzaA, splitCaldaia, lunghezzaEq, tubiPrudente, potenzaVera, controllaPunti, piuMacchine, superficie, equilibrio, umiditaOre, resti, ripartisci, resaCaldo, resaPesata, erroreCalore, portaW, saltoPorta, insieme, miscelaAria };
  (radice.EUGENIO_PDC_STRUMENTI = radice.EUGENIO_PDC_STRUMENTI || []).push(...API.strumenti);
  if (typeof module !== "undefined" && module.exports) module.exports = API;
})(typeof self !== "undefined" ? self : globalThis);
