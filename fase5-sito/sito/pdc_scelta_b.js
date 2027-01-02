"use strict";
// Pompe di calore › Scelta e taglia, calcoli 7–11 (regole in formule_pdc/CONTRATTO.md; formule in formule_pdc/scelta_b.md).
(function (radice) {
  const nodo = typeof require === "function" && typeof document === "undefined";
  const B = nodo ? require("./pdc_base.js") : radice.EUGENIO_PDC_BASE, { N, S, C, R, F, fmt } = nodo ? require("./pdc_pagina.js") : radice.EUGENIO_PDC_PAGINA;
  const MESI = ["gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"], GIORNI = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
  const INIZIO = GIORNI.map((_, i) => GIORNI.slice(0, i).reduce((a, b) => a + b, 0)), fin = Number.isFinite, EPS = 1e-9, PCI_GAS = 9.525;
  const somma = (v) => Array.from(v).reduce((a, b) => a + b, 0), zeri = () => new Array(12).fill(0);
  const dentro = (h, da, a) => (da === a ? false : da < a ? h >= da && h < a : h >= da || h < a);       // orario anche a cavallo della mezzanotte
  const slot = (mmgg, h) => { const m = Math.floor(mmgg / 100), g = mmgg % 100; return (INIZIO[m - 1] + Math.min(g, GIORNI[m - 1]) - 1) * 24 + h; };
  const ore1 = (h) => (h === Infinity ? "non ci arriva" : h < 1.5 ? `${fmt(h * 60)} minuti` : `${fmt(h, 1)} ore`);
  const SCALDA = (o = {}) => [N("picco", "Calore con il freddo di progetto [kW]", o.picco || 7, 0.5, 5000, 1), N("t_progetto", "T esterna di progetto [°C]", -5, -30, 10, 1), N("t_zero", "Sopra questa T non serve calore [°C]", 16, 5, 25, 1)];
  const CAMPO_MESI = (k = "mesi") => S(k, "Riscaldamento acceso", [["ott-apr", "da ottobre ad aprile"], ["nov-mar", "da novembre a marzo"], ["tutto", "tutto l'anno"]], "ott-apr");
  const PDC = (o = {}) => [N("kw", "Potenza di targa a 7/35 [kW]", o.kw || 8, 0.5, 5000, 1), N("cop", "COP di targa a 7/35", 4.3, 1.5, 8, 2), N("mandata", "Acqua con il freddo di progetto [°C]", 45, 25, 75, 0)];
  const erroreT = (v) => (v.t_zero <= v.t_progetto + 2 ? "La temperatura senza riscaldamento deve superare di almeno 2 °C quella di progetto." : null);
  const simula = (serie, ore, v, kw = v.kw) => { const q = B.carico(serie.t, ore, { picco: v.picco, tProgetto: v.t_progetto, tZero: v.t_zero, mesi: B.STAGIONI[v.mesi] });
    return { q, ...B.simulaPdc({ t: serie.t, ur: serie.ur, p: serie.p, q, kw, cop: v.cop, acqua: (te) => B.curvaAcqua(te, { mandata: v.mandata, tProgetto: v.t_progetto }) }) }; };

  // ================================================================== 7. contatore
  // limitatore fino a 30 kW: disponibile = impegnata + 10 %; livelli fra cui scegliere (fonte ARERA nelle fonti del calcolo)
  const disponibile = (kw) => (kw <= 30 ? 1.1 * kw : kw);
  const LIVELLI = [...Array.from({ length: 12 }, (_, i) => (i + 1) / 2), 7, 8, 9, 10, 15, 20, 25, 30];
  const potenzaDaChiedere = (kw) => LIVELLI.find((x) => 1.1 * x >= kw - EPS) || Math.max(31, Math.ceil(kw - EPS));
  // o = { altri: [1 o 4 vettori kW per ora, NaN = manca], rinvio, kwRinvio, pel, res [kW per ora], resa, cap [kW termici], copPieno, mese, soglia }
  // senza gestore: picchi e ore oltre; con il gestore: prima si fermano gli apparecchi rinviabili, poi la resistenza, poi la pompa; il calore mancato si
  // recupera appena c'è spazio sul contatore e nella macchina
  function picchi(o) {
    const m = o.altri.length, n = o.pel.length, prima = zeri(), dopo = zeri(); let oreOltre = 0, orePrima = 0, max = 0, iMax = 0, D = 0, Dmax = 0, A = 0, Amax = 0, oreTaglio = 0, orePompa = 0, resto = 0, oreCalore = 0;
    for (let i = 0; i < n; i++) for (let k = 0; k < m; k++) {
      const a = o.altri[k][i]; if (!(a >= 0)) continue;
      const r = o.rinvio[i], senza = a + r, tot = senza + o.pel[i] + o.res[i], j = o.mese[i] - 1, w = 1 / m;
      if (senza > prima[j]) prima[j] = senza; if (tot > dopo[j]) dopo[j] = tot; if (tot > max) { max = tot; iMax = i; }
      if (senza > o.soglia + EPS) orePrima += w;
      let su = tot - o.soglia;
      if (su > EPS) {
        oreOltre += w; oreTaglio += w; const x = Math.min(su, r); A += x * w; su -= x; const y = Math.min(su, o.res[i]); D += y * w; su -= y;
        const z = Math.min(su, o.pel[i]); if (z > EPS || y > EPS) orePompa += w; if (z > 0) D += z * o.resa[i] / o.pel[i] * w; su -= z; if (su > EPS) resto += w;
      } else if (D > 0 || A > 0) {
        let libero = -su; const cop = o.copPieno[i];
        if (D > 0 && cop > 0) { const x = Math.min(D / w, Math.max(0, o.cap[i] - o.resa[i]), libero * cop); D = Math.max(0, D - x * w); libero -= x / cop; }
        if (A > 0) A = Math.max(0, A - Math.min(A / w, libero, Math.max(0, o.kwRinvio - r)) * w);
      }
      if (D > 1e-6) oreCalore += w; if (D > Dmax) Dmax = D; if (A > Amax) Amax = A;
    }
    return { prima, dopo, max, iMax, orePrima, oreOltre, gestore: { ore: oreTaglio, orePompa, caloreMax: Dmax, rinvioMax: Amax, oreCalore, oreNonBasta: resto } };
  }
  // curva dell'utente (EUGENIO_CURVE.leggi) → 1 o 4 vettori di 8.760 kW; l'ora doppia di ottobre, che nel file è sommata, torna media
  function curvaKw(d) {
    const v = (d.quarti || [d.ore]).map((q) => Array.from(q, (x) => (x === null || !fin(x) || x < 0 ? NaN : x * (d.quarti ? 4 : 1))));
    if (d.anno) { const u = new Date(Date.UTC(d.anno, 9, 31)), i = slot(1000 + 31 - u.getUTCDay(), 2); for (const q of v) if (q[i] > 1.5 * Math.max(q[i - 1] || 0, q[i + 1] || 0)) q[i] /= 2; }
    return v;
  }
  async function leggiCurva(file) {
    const L = radice.EUGENIO_CURVE; if (!L) throw new Error("la lettura delle curve non è disponibile in questa pagina");
    const zip = /\.(xlsx|ods)$/i.test(file.name || ""); if (zip && !radice.fflate && !radice.EUGENIO_XLSX) throw new Error("qui si leggono solo file .csv e .txt: salva il foglio come CSV");
    const d = await L.leggi(file, { fflate: zip && !radice.fflate ? await radice.EUGENIO_XLSX.fflate() : radice.fflate });
    return { anno: d.anno, ore: d.ore, quarti: d.quarti, mancanti: d.mancanti, kwh: d.kwh, avvisi: d.avvisi, esito: `${fmt(d.kwh)} kWh nel ${d.anno}, ${d.quarti ? "ogni quarto d'ora" : "ogni ora"}${d.mancanti ? `, mancano ${fmt(d.mancanti)} ore` : ""}` };
  }
  function carichiCasa(serie, ore, v, curva) {
    const n = serie.t.length, s = simula(serie, ore, v), pieno = B.simulaPdc({ t: serie.t, ur: serie.ur, p: serie.p, q: new Float64Array(n).fill(1e7), kw: v.kw, cop: v.cop, acqua: (te) => B.curvaAcqua(te, { mandata: v.mandata, tProgetto: v.t_progetto }) });
    const pel = new Float64Array(n), res = new Float64Array(n), fissi = new Float64Array(n), rinvio = new Float64Array(n), copPieno = new Float64Array(n), lim = v.assorb_max > 0 ? v.assorb_max : Infinity;
    for (let i = 0; i < n; i++) {
      if (s.q[i] > 0) { pel[i] = Math.min(lim, s.el[i] + v.aux / 1000); res[i] = Math.min(v.resistenza, s.int[i]); }
      if (pieno.el[i] > 0) copPieno[i] = pieno.resa[i] / pieno.el[i];
      for (const a of v.apparecchi) if (dentro(ore.ora[i], a.da, a.a)) { if (a.rinvia === "si") rinvio[i] += a.kw; else fissi[i] += a.kw; }
    }
    const altri = (curva || [null]).map((c) => Float64Array.from({ length: n }, (_, i) => { const h = ore.ora[i]; return fissi[i] + (c ? c[slot(ore.mmgg[i], h)] : h >= 18 && h < 23 ? v.sera : h >= 7 && h < 18 ? v.giorno : v.notte); }));
    return { ...s, altri, pel, res, rinvio, cap: pieno.resa, copPieno, mese: ore.mese, soglia: fin(v.disponibile) ? v.disponibile : disponibile(v.impegnata), kwRinvio: somma(v.apparecchi.filter((a) => a.rinvia === "si").map((a) => a.kw)) };
  }
  // costo fisso annuo: spesa / durata + costi fissi + quota della potenza; null se l'utente non ha scritto niente
  const costoFisso = (r, quota) => (r.spesa === null && r.fissi === null ? null : (r.spesa || 0) / (r.anni || 15) + (r.fissi || 0) + (quota || 0) * (r.kw || 0));

  const contatore = {
    n: 7, id: "contatore", titolo: "Basta il contatore?", clima: true,
    domanda: "Di quanti kW sale il prelievo con la pompa di calore, l'induzione e l'auto elettrica, e se la potenza impegnata basta ancora.",
    gruppi: [
      { titolo: "Contatore", campi: [N("impegnata", "Potenza impegnata [kW]", 4.5, 0.5, 10000, 1, { aiuto: "È scritta in bolletta." }), N("disponibile", "Potenza disponibile [kW]", null, 0.5, 11000, 1, { facoltativo: true, aiuto: "Vuoto: impegnata più il 10 % fino a 30 kW, uguale all'impegnata oltre." })] },
      { titolo: "Calore e pompa di calore", campi: [...SCALDA(), CAMPO_MESI(), ...PDC(), N("aux", "Circolatori e comandi [W]", 80, 0, 100000, 0), N("resistenza", "Resistenza di integrazione [kW]", 2, 0, 2000, 1), N("assorb_max", "Assorbimento massimo della macchina [kW]", null, 0.2, 2000, 1, { facoltativo: true, aiuto: "Dalla scheda tecnica. Serve per il caso peggiore." })] },
      { titolo: "Consumi che ci sono già", nota: "Con la curva di carico del tuo contatore il conto usa i consumi veri. Se non l'hai, scrivi tre potenze medie.",
        campi: [F("curva", "Curva di carico (facoltativa)", leggiCurva, { accetta: ".csv,.txt,.xlsx,.ods" }), N("notte", "Altri consumi di notte, 23–7 [kW]", 0.2, 0, 10000, 2, { se: (v) => !v.curva }), N("giorno", "Di giorno, 7–18 [kW]", 0.4, 0, 10000, 2, { se: (v) => !v.curva }), N("sera", "Di sera, 18–23 [kW]", 0.9, 0, 10000, 2, { se: (v) => !v.curva })] },
      { titolo: "Apparecchi nuovi", nota: "Scrivi solo gli apparecchi che non sono già nei consumi sopra. «Può aspettare»: un gestore dei carichi può fermarlo per qualche ora.",
        campi: [R("apparecchi", "Apparecchi a orario", [{ k: "nome", et: "Apparecchio", tipo: "testo" }, { k: "kw", et: "kW", min: 0, max: 5000, dec: 1 }, { k: "da", et: "Dalle ore", min: 0, max: 24 }, { k: "a", et: "Alle ore", min: 0, max: 24 }, { k: "rinvia", et: "Può aspettare", tipo: "scelta", voci: [["no", "no"], ["si", "sì"]] }],
          [["Piano a induzione", 2, 19, 20, "no"], ["Ricarica dell'auto", 2.3, 22, 6, "si"]], { max: 12 })] },
      { titolo: "Se la pompa si ferma", campi: [N("tau", "Costante di tempo della casa [ore]", 40, 5, 400, 0, { aiuto: "Ore in cui una casa spenta perde circa due terzi della differenza con l'esterno. Case leggere 20–30, pesanti e isolate 80 e più." })] },
      { titolo: "Costi fissi (facoltativi)", nota: "Conta solo quello che scrivi. L'energia consumata non è compresa.",
        campi: [N("costo_kw", "Costo di ogni kW impegnato [€/anno]", null, 0, 1000, 2, { facoltativo: true }), R("sistemi", "Sistemi da confrontare", [{ k: "nome", et: "Sistema", tipo: "testo" }, { k: "kw", et: "kW impegnati", min: 0, max: 10000, dec: 1, facoltativo: true }, { k: "spesa", et: "Spesa iniziale [€]", min: 0, max: 1e8, facoltativo: true }, { k: "fissi", et: "Costi fissi [€/anno]", min: 0, max: 1e7, facoltativo: true }, { k: "anni", et: "Durata [anni]", min: 1, max: 50, facoltativo: true }],
          [["Caldaia nuova", 3, null, null, 15], ["Pompa di calore senza gas", 6, null, null, 15], ["Pompa di calore e caldaia", 4.5, null, null, 15]], { max: 8 })] },
    ],
    calcola(v, x) {
      const e = erroreT(v); if (e) return { errore: e };
      if (v.disponibile !== null && v.disponibile < v.impegnata) return { errore: "La potenza disponibile non può essere più bassa di quella impegnata." };
      const curva = v.curva ? curvaKw(v.curva) : null, a = x.anni, c = carichiCasa(x.serie, x.ore, v, curva), r = picchi(c), diversa = x.serieReale !== x.serie;
      const cp = diversa ? carichiCasa(x.serieReale, x.oreReali, v, curva) : c, rp = diversa ? picchi(cp) : r, orep = diversa ? x.oreReali : x.ore, max = Math.max(r.max, rp.max), prima = Math.max(...r.prima, ...rp.prima);
      if (!(max > 0)) return { errore: "Nessun consumo da sommare: controlla la curva di carico o scrivi le potenze." };
      const soglia = c.soglia, basta = max <= soglia + EPS, nuova = potenzaDaChiedere(max), H = v.picco / (20 - v.t_progetto), gradi = Math.min(20 - v.t_progetto, Math.max(r.gestore.caloreMax, rp.gestore.caloreMax) / (v.tau * H)), g = r.gestore;
      const twp = v.mandata, cop = B.pompa({ cop: v.cop, ts: 7, tw: 35 }).cop(v.t_progetto, twp), elp = v.assorb_max > 0 ? v.assorb_max : Math.min(v.picco, v.kw * B.potenzaRel(v.t_progetto, twp)) / cop + v.aux / 1000;
      const altriMax = curva ? curva.reduce((m, q) => q.reduce((z, y) => (y > z ? y : z), m), 0) : Math.max(v.notte, v.giorno, v.sera), app = somma(v.apparecchi.map((y) => y.kw)), tutto = altriMax + app + elp + v.resistenza;
      // giorno del picco, ora per ora
      let da = rp.iMax; while (da > 0 && orep.mmgg[da - 1] === orep.mmgg[rp.iMax]) da--; let z = rp.iMax; while (z + 1 < orep.mmgg.length && orep.mmgg[z + 1] === orep.mmgg[rp.iMax]) z++;
      const idx = Array.from({ length: z - da + 1 }, (_, i) => da + i), media = (i) => somma(cp.altri.map((q) => q[i])) / cp.altri.length;
      const ordine = [8, 9, 10, 11, 0, 1, 2, 3, 4, 5, 6, 7], mp = (q, k) => Math.max(r[q][k], rp[q][k]), conti = v.sistemi.map((s) => [s, costoFisso(s, v.costo_kw)]).filter((y) => y[1] !== null), passo = curva && curva.length === 4 ? "quarti d'ora" : "ore";
      const okGestore = g.oreNonBasta < EPS && rp.gestore.oreNonBasta < EPS && gradi <= 1;
      return {
        frase: basta ? `Il contatore basta: il picco passa da ${fmt(prima, 1)} a ${fmt(max, 1)} kW, sotto i ${fmt(soglia, 1)} kW disponibili.` : `Il contatore non basta: il picco passa da ${fmt(prima, 1)} a ${fmt(max, 1)} kW e ne hai ${fmt(soglia, 1)}. ${fin(v.disponibile) ? "Servono" : "Chiedi"} almeno ${fmt(nuova, nuova % 1 ? 1 : 0)} kW impegnati${okGestore ? ", oppure usa un gestore dei carichi" : ""}.`,
        cifre: [{ v: max, dec: 1, u: "kW", et: "picco con i nuovi apparecchi", nota: `prima ${fmt(prima, 1)} kW` }, { v: r.oreOltre / a, u: "ore/anno", et: "oltre la potenza disponibile" }, { v: nuova, dec: 1, u: "kW", et: "potenza impegnata che basta" },
          { v: g.orePompa / a, u: "ore/anno", et: "con la pompa rallentata dal gestore" }, { v: gradi, dec: 1, u: "°C", et: "persi in casa, nel caso peggiore" }, { v: tutto, dec: 1, u: "kW", et: "se tutto lavora insieme al massimo" }],
        avvisi: [...(prima > soglia + EPS ? [{ testo: `Il limite è già superato senza la pompa di calore (${fmt(prima, 1)} kW): controlla la potenza impegnata scritta sopra.`, grave: true }] : []), ...(!basta && !okGestore ? [{ testo: g.oreNonBasta > 0 || rp.gestore.oreNonBasta > 0 ? "Anche fermando la pompa e gli apparecchi che possono aspettare si supera il limite: serve più potenza." : `Con il gestore dei carichi la casa può perdere più di 1 °C (${fmt(gradi, 1)} °C): meglio più potenza.`, grave: true }] : []),
          ...(basta && tutto > soglia ? [{ testo: `Le medie orarie stanno sotto il limite, ma se tutto lavora insieme al massimo servono ${fmt(tutto, 1)} kW: un gestore dei carichi evita gli scatti.` }] : []),
          ...(c.integrazione > somma(c.res) + 1 ? [{ testo: "In alcune ore pompa e resistenza insieme non danno tutto il calore richiesto: il picco vero può essere più alto con una macchina o una resistenza più grande.", grave: true }] : []),
          { testo: "Gli spunti di avvio e i picchi di pochi minuti non si vedono in questo conto: chiedi al costruttore la corrente di avvio. Sopra 6 kW chiedi al distributore se serve il trifase." },
          ...(v.curva && v.curva.mancanti ? [{ testo: `Nella curva mancano ${fmt(v.curva.mancanti)} ore: non sono contate.` }] : []), ...(v.curva ? [{ testo: "I consumi del file si ripetono uguali ogni anno della serie meteo, alla stessa data e ora. Se nel file c'è già una pompa di calore, qui viene contata due volte." }] : [])],
        grafici: [{ titolo: "Picco di ogni mese", tipo: "barre", x: ordine.map((k) => MESI[k]), serie: [{ nome: "senza pompa di calore", y: ordine.map((k) => mp("prima", k)), colore: 2 }, { nome: "con la pompa di calore", y: ordine.map((k) => mp("dopo", k)), colore: 1 }], assey: "kW", nota: `Potenza disponibile: ${fmt(soglia, 1)} kW.` },
          { titolo: `Giorno del picco: ${fmt(orep.mmgg[rp.iMax] % 100)} ${MESI[Math.floor(orep.mmgg[rp.iMax] / 100) - 1]}`, tipo: "linee", x: idx.map((i) => orep.ora[i]), serie: [{ nome: "altri usi", y: idx.map((i) => media(i) + cp.rinvio[i]), colore: 2 }, { nome: "totale", y: idx.map((i) => media(i) + cp.rinvio[i] + cp.pel[i] + cp.res[i]), colore: 1 }, { nome: "potenza disponibile", y: idx.map(() => soglia), colore: 6, tratto: "6 4" }], assex: "ora", assey: "kW", decx: 0 }],
        tabelle: [{ titolo: "Da che cosa è fatto il caso peggiore", testa: ["Voce", "kW"], dec: [null, 2], righe: [["Altri consumi, valore più alto", altriMax], ...v.apparecchi.map((y) => [y.nome || "Apparecchio", y.kw]), ["Pompa di calore con il freddo di progetto", elp], ["Resistenza di integrazione", v.resistenza], ["Totale", tutto]] },
          { titolo: "Quanto spesso si supera il limite", testa: ["Potenza impegnata [kW]", "Disponibile [kW]", "Ore oltre all'anno"], dec: [1, 1, 0], nota: `Contate per ${passo}.`, righe: [...new Set([v.impegnata, ...LIVELLI.filter((y) => y > v.impegnata).slice(0, 4), nuova])].sort((p, q) => p - q).map((y) => { const d = y === v.impegnata ? soglia : disponibile(y); return [y, d, y === v.impegnata ? r.oreOltre / a : picchi({ ...c, soglia: d }).oreOltre / a]; }) },
          ...(conti.length ? [{ titolo: "Costi fissi all'anno", testa: ["Sistema", "Spesa divisa per gli anni [€]", "Costi fissi [€]", "Quota del contatore [€]", "Totale [€/anno]"], dec: [null, 0, 0, 0, 0], nota: "Senza l'energia consumata e senza interessi.", righe: conti.map(([s, t]) => [s.nome || "Sistema", (s.spesa || 0) / (s.anni || 15), s.fissi || 0, (v.costo_kw || 0) * (s.kw || 0), t]) }] : [])],
      };
    },
    metodo: ["Per ogni ora: potenza elettrica = calore dato / COP + circolatori + resistenza + altri consumi + apparecchi accesi a quell'ora. Con la curva a quarti d'ora il conto si fa su ogni quarto. Il riscaldamento conta solo nei mesi scelti.",
      "Il COP segue il ciclo di Carnot tarato sul dato di targa, con la brina calcolata dall'umidità. La resistenza lavora solo quando la pompa non basta.",
      "Gestore dei carichi: quando si supera il limite si fermano prima gli apparecchi che possono aspettare, poi la resistenza, poi la pompa. Il calore mancato si recupera appena c'è potenza libera. Gradi persi = calore mancato / (costante di tempo · dispersione per grado), mai più della differenza fra casa e freddo di progetto: è una stima prudente."],
    limiti: ["Le temperature sono orarie: avvii, sbrinamenti e cotture di pochi minuti restano nascosti.", "L'acqua calda fatta dalla pompa va aggiunta fra gli apparecchi, con i kW elettrici e l'orario."],
    fonti: [["ARERA, potenza del contatore: livelli di potenza e margine del 10 %", "https://www.arera.it/consumatori/potenza-del-contatore"], ["ARERA, servizio elettrico: potenza disponibile fino a 30 kW", "https://www.arera.it/single-digital-gateway-elettricita"]],
  };

  // ================================================================== 8. solare termico
  // sole dalla sola temperatura: H = kRs · √(Tmax − Tmin) · Ra (Hargreaves, FAO 56); diffusa Hd/H = 1 − 1,13 · KT; ore con Collares-Pereira e Liu-Jordan
  const RAD = Math.PI / 180;
  function geometria(lat, incl, doy) {                  // superficie verso sud; 24 ore solari, centro dell'ora
    const f = lat * RAD, b = incl * RAD, d = 0.409 * Math.sin(2 * Math.PI * doy / 365 - 1.39), dr = 1 + 0.033 * Math.cos(2 * Math.PI * doy / 365), ws = Math.acos(Math.max(-1, Math.min(1, -Math.tan(f) * Math.tan(d))));
    const ra = 24 * 60 / Math.PI * 0.082 * dr * (ws * Math.sin(f) * Math.sin(d) + Math.cos(f) * Math.cos(d) * Math.sin(ws)) / 3.6, den = Math.sin(ws) - ws * Math.cos(ws), a1 = 0.409 + 0.5016 * Math.sin(ws - 60 * RAD), b1 = 0.6609 - 0.4767 * Math.sin(ws - 60 * RAD);
    const rt = new Float64Array(24), rd = new Float64Array(24), rb = new Float64Array(24); let s = 0, sd = 0;
    for (let h = 0; h < 24; h++) { const w = (h + 0.5 - 12) * 15 * RAD; if (Math.abs(w) >= ws) continue; const c = Math.cos(w);
      rd[h] = Math.PI / 24 * (c - Math.cos(ws)) / den; rt[h] = rd[h] * (a1 + b1 * c); s += rt[h]; sd += rd[h];
      rb[h] = Math.max(0, Math.sin(d) * Math.sin(f - b) + Math.cos(d) * Math.cos(f - b) * c) / Math.max(0.05, Math.sin(d) * Math.sin(f) + Math.cos(d) * Math.cos(f) * c); }
    for (let h = 0; h < 24; h++) { rt[h] /= s || 1; rd[h] /= sd || 1; }
    return { ra, rt, rd, rb, vista: (1 + Math.cos(b)) / 2, terra: 0.2 * (1 - Math.cos(b)) / 2 };
  }
  const soleGiorno = (ra, tmax, tmin, krs) => Math.min(0.75, Math.max(0.05, krs * Math.sqrt(Math.max(0, tmax - tmin)))) * ra;     // kWh/m² al giorno sull'orizzontale
  // un giorno: t = 24 temperature; col = { eta0, a1, a2, tm }; → kWh/m² di sole sul piano, calore del collettore, ore di marcia
  function collettore(g, H, t, col) {
    const hd = H * Math.max(0.1, 1 - 1.13 * H / g.ra); let piano = 0, calore = 0, ore = 0;
    for (let h = 0; h < 24; h++) { if (!(g.rt[h] > 0)) continue; const tot = H * g.rt[h], dif = Math.min(tot, hd * g.rd[h]), i = (tot - dif) * g.rb[h] + dif * g.vista + tot * g.terra, dt = Math.max(0, col.tm - t[h]), q = col.eta0 * i - (col.a1 * dt + col.a2 * dt * dt) / 1000;
      piano += i; if (q > 0) { calore += q; ore++; } }
    return { piano, calore, ore };
  }
  // giorno per giorno: il serbatoio passa il calore avanzato al giorno dopo. dom = [acqua calda, riscaldamento] kWh al giorno
  function bilancioSolare(prod, acs, risc, cap) {
    const n = prod.length, uA = new Float64Array(n), uR = new Float64Array(n); let s = 0, perso = 0;
    for (let i = 0; i < n; i++) { let d = s + prod[i]; uA[i] = Math.min(d, acs[i]); d -= uA[i]; uR[i] = Math.min(d, risc[i]); d -= uR[i]; s = Math.min(cap, d); perso += d - s; }
    return { uA, uR, perso, resta: s };
  }
  const solare = {
    n: 8, id: "solare", titolo: "Con il solare termico", clima: true,
    domanda: "Quanta elettricità risparmia un solare termico quando l'acqua calda la fa già la pompa di calore, e quanto renderebbe lo stesso tetto con il fotovoltaico.",
    gruppi: [
      { titolo: "Acqua calda e calore", campi: [N("litri", "Acqua calda al giorno [litri]", 200, 10, 100000, 0), N("t_acs", "T dell'acqua calda [°C]", 50, 35, 65, 0), N("t_rete", "T dell'acqua di rete [°C]", 14, 3, 25, 0), C("riscalda", "Il solare aiuta anche il riscaldamento", false)] },
      { titolo: "Riscaldamento", se: (v) => v.riscalda, campi: [...SCALDA(), CAMPO_MESI("stagione")] },
      { titolo: "Pompa di calore", campi: [N("cop", "COP di targa a 7/35", 4.3, 1.5, 8, 2), N("salto_acs", "Acqua della macchina sopra l'acqua calda [°C]", 5, 0, 15, 0), N("mandata", "Acqua del riscaldamento con il freddo di progetto [°C]", 40, 25, 75, 0, { se: (v) => v.riscalda })] },
      { titolo: "Solare termico", nota: "Il sole è stimato dalla differenza fra massima e minima di ogni giorno: è un ordine di grandezza. Se hai la producibilità di un programma o del costruttore, scrivila mese per mese.",
        campi: [N("area", "Superficie dei collettori [m²]", 4, 0.5, 5000, 1), N("accumulo", "Serbatoio solare [litri]", 300, 20, 500000, 0), N("t_max", "T massima del serbatoio [°C]", 75, 45, 95, 0), N("perdite", "Calore perso in tubi e serbatoio [%]", 20, 0, 70, 0), N("pompa_w", "Circolatore solare [W]", 40, 0, 20000, 0),
          S("modo", "Producibilità", [["stima", "stimata dal meteo del comune"], ["scritta", "scritta da me, mese per mese"]], "stima"),
          R("mesi", "Calore dato dai collettori [kWh per m²]", [{ k: "mese", et: "Mese", tipo: "testo" }, { k: "kwh", et: "kWh/m²", min: 0, max: 200 }], MESI.map((m, i) => [m, [15, 25, 40, 48, 58, 62, 70, 64, 50, 34, 18, 13][i]]), { max: 12, se: (v) => v.modo === "scritta", aiuto: "Dodici righe, da gennaio a dicembre, prima delle perdite di tubi e serbatoio. I valori di partenza sono un esempio." })] },
      { titolo: "Collettore e tetto", nota: "I tre coefficienti sono un esempio per un collettore piano: prendili dalla scheda del tuo. Il tetto è verso sud, senza ombre.",
        campi: [N("lat", "Latitudine [°]", 44.5, 35, 48, 1), N("incl", "Inclinazione [°]", 35, 0, 90, 0), S("zona_sole", "Posizione", [["interno", "nell'interno"], ["costa", "sulla costa"]], "interno"), N("eta0", "Rendimento ottico", 0.78, 0.3, 0.9, 2), N("a1", "Perdita a1 [W/(m²·K)]", 3.6, 0.2, 10, 2), N("a2", "Perdita a2 [W/(m²·K²)]", 0.014, 0, 0.1, 3), N("t_media", "T media nel collettore [°C]", 45, 20, 80, 0)] },
      { titolo: "Fotovoltaico sulla stessa superficie", campi: [N("fv_rend", "Rendimento dei moduli [%]", 21, 5, 30, 0), N("fv_resa", "Resa dell'impianto [%]", 80, 50, 95, 0), N("fv_uso", "Energia usata in casa [%]", 40, 0, 100, 0)] },
      { titolo: "Prezzi (facoltativi)", campi: [N("prezzo_el", "Elettricità [€/kWh]", null, 0, 5, 3, { facoltativo: true }), N("costo", "Costo dell'impianto solare [€]", null, 0, 1e8, 0, { facoltativo: true }), N("manut", "Manutenzione [€/anno]", null, 0, 1e7, 0, { facoltativo: true })] },
    ],
    calcola(v, x) {
      if (v.t_acs <= v.t_rete + 5) return { errore: "L'acqua calda deve essere almeno 5 °C più calda di quella di rete." };
      if (v.riscalda && erroreT(v)) return { errore: erroreT(v) };
      if (v.modo === "scritta" && v.mesi.length !== 12) return { errore: "Scrivi la producibilità di tutti i dodici mesi, da gennaio a dicembre." };
      const { t } = x.serie, n = t.length, a = x.anni, q = v.riscalda ? B.carico(t, x.ore, { picco: v.picco, tProgetto: v.t_progetto, tZero: v.t_zero, mesi: B.STAGIONI[v.stagione] }) : null, geo = new Map(), col = { eta0: v.eta0, a1: v.a1, a2: v.a2, tm: v.t_media }, krs = v.zona_sole === "costa" ? 0.19 : 0.16;
      const dAcs = B.CW * v.litri / 1000 * (v.t_acs - v.t_rete), G = { mese: [], prod: [], acs: [], risc: [], te: [], piano: [], ore: [] }, tg = new Float64Array(24);
      for (let i = 0; i < n;) {
        const g = x.ore.mmgg[i]; let j = i, mn = Infinity, mx = -Infinity, s = 0, c = 0, qg = 0; tg.fill(NaN);
        while (j < n && x.ore.mmgg[j] === g) { if (fin(t[j])) { mn = Math.min(mn, t[j]); mx = Math.max(mx, t[j]); s += t[j]; c++; tg[x.ore.ora[j]] = t[j]; } if (q) qg += q[j]; j++; }
        const len = j - i; i = j; if (c < 12) continue;
        const te = s / c, m = Math.floor(g / 100); for (let h = 0; h < 24; h++) if (!fin(tg[h])) tg[h] = te;
        if (!geo.has(g)) geo.set(g, geometria(v.lat, v.incl, INIZIO[m - 1] + g % 100)); const k = geo.get(g), r = collettore(k, soleGiorno(k.ra, mx, mn, krs), tg, col), scritto = v.modo === "scritta";
        G.mese.push(m - 1); G.te.push(te); G.acs.push(dAcs * Math.min(1, len / 23)); G.risc.push(qg); G.piano.push(r.piano); G.ore.push(r.ore);
        G.prod.push((scritto ? v.mesi[m - 1].kwh / GIORNI[m - 1] : r.calore) * v.area * (1 - v.perdite / 100));
      }
      const cap = B.CW * v.accumulo / 1000 * Math.max(0, v.t_max - v.t_rete), b = bilancioSolare(G.prod, G.acs, G.risc, cap), P = B.pompa({ cop: v.cop, ts: 7, tw: 35 }), M = { prod: zeri(), dom: zeri(), utile: zeri(), evitata: zeri(), senza: zeri(), piano: zeri() }; let circ = 0;
      for (let d = 0; d < G.mese.length; d++) {
        const k = G.mese[d], ca = P.cop(G.te[d], v.t_acs + v.salto_acs), cr = v.riscalda ? P.cop(G.te[d], B.curvaAcqua(G.te[d], { mandata: v.mandata, tProgetto: v.t_progetto })) : 1;
        M.prod[k] += G.prod[d] / a; M.dom[k] += (G.acs[d] + G.risc[d]) / a; M.utile[k] += (b.uA[d] + b.uR[d]) / a; M.evitata[k] += (b.uA[d] / ca + b.uR[d] / cr) / a; M.senza[k] += (G.acs[d] / ca + G.risc[d] / cr) / a; M.piano[k] += G.piano[d] / a; circ += G.ore[d] * v.pompa_w / 1000 / a;
      }
      const S_ = (k) => somma(M[k]), utile = S_("utile"), lorda = S_("evitata"), netta = lorda - circ, senza = S_("senza"), dom = S_("dom"), fv = S_("piano") * v.area * v.fv_rend / 100 * v.fv_resa / 100, fvUso = fv * v.fv_uso / 100, copPrima = dom / senza, copDopo = senza - netta > 1 ? dom / (senza - netta) : null;
      const euro = fin(v.prezzo_el) ? netta * v.prezzo_el - (v.manut || 0) : null, rientro = euro !== null && v.costo > 0 ? (euro > 0 ? v.costo / euro : Infinity) : null, ordine = MESI.map((_, k) => k);
      return {
        frase: netta > 0 ? `Il solare dà ${fmt(utile)} kWh di calore utile l'anno, ma con la pompa di calore fa risparmiare solo ${fmt(netta)} kWh di elettricità.` : "Il circolatore del solare consuma più elettricità di quanta ne fa risparmiare alla pompa di calore.",
        cifre: [{ v: 100 * utile / dom, u: "%", et: "del calore richiesto coperto dal sole" }, { v: netta, u: "kWh/anno", et: "di elettricità risparmiata", nota: `tolto il circolatore, ${fmt(circ)} kWh` }, { v: copDopo, dec: 2, et: "COP annuo con il solare", nota: `senza ${fmt(copPrima, 2)}` },
          { v: fvUso, u: "kWh/anno", et: "dal fotovoltaico e usati in casa", nota: `prodotti ${fmt(fv)} kWh sulla stessa superficie` }, ...(euro !== null ? [{ v: euro, u: "€/anno", et: "risparmio netto" }] : []), ...(rientro !== null ? [{ v: rientro, dec: 1, u: "anni", et: "per rientrare della spesa" }] : [])],
        avvisi: [{ testo: `Con una caldaia che rende il 90 % lo stesso sole farebbe risparmiare ${fmt(utile / 0.9)} kWh di gas (${fmt(utile / 0.9 / PCI_GAS)} Smc). Con la pompa di calore ogni kWh di sole vale ${fmt(utile > 0 ? lorda / utile : 0, 2)} kWh elettrici.` },
          ...(b.perso / a > 0.25 * S_("prod") ? [{ testo: `D'estate avanza calore: ${fmt(b.perso / a)} kWh l'anno restano inutilizzati. I collettori sono grandi per questo consumo.`, grave: true }] : []), ...(fvUso > netta && netta > 0 ? [{ testo: "Con questi dati la stessa superficie a fotovoltaico fa risparmiare più elettricità." }] : [])],
        grafici: [{ titolo: "Calore richiesto e calore dal sole", tipo: "barre", x: MESI, serie: [{ nome: "richiesto", y: M.dom, colore: 2 }, { nome: "dal sole, usato", y: M.utile, colore: 3 }], assey: "kWh/mese" }, { titolo: "Elettricità della pompa di calore", tipo: "barre", x: MESI, serie: [{ nome: "senza solare", y: M.senza, colore: 2 }, { nome: "con il solare", y: ordine.map((k) => Math.max(0, M.senza[k] - M.evitata[k])), colore: 1 }], assey: "kWh/mese" }],
        tabelle: [{ titolo: "Mese per mese", testa: ["Mese", "Sole sul tetto [kWh/m²]", "Calore dai collettori [kWh]", "Usato [kWh]", "Elettricità risparmiata [kWh]"], dec: [null, 0, 0, 0, 0], righe: [...ordine.map((k) => [MESI[k], M.piano[k], M.prod[k], M.utile[k], M.evitata[k]]), ["Anno", S_("piano"), S_("prod"), utile, lorda]], nota: "Calore dai collettori già al netto delle perdite. L'elettricità del circolatore non è tolta qui." }],
      };
    },
    metodo: ["Sole di ogni giorno sull'orizzontale = coefficiente · √(T massima − T minima) · sole fuori dall'atmosfera. Il coefficiente è 0,16 nell'interno e 0,19 sulla costa. Da qui la parte diffusa, le singole ore e il piano inclinato verso sud.",
      "Collettore, ora per ora: rendimento ottico · sole − a1 · ΔT − a2 · ΔT², con ΔT fra collettore e aria. Il serbatoio passa al giorno dopo il calore avanzato, finché non è pieno. Il riscaldamento, se lo aggiungi, conta solo nei mesi scelti.",
      "Elettricità risparmiata = calore usato / COP che la pompa avrebbe avuto quel giorno, meno il circolatore. D'estate, quando c'è più sole, il COP è alto: per questo il risparmio è piccolo."],
    limiti: ["Il sole stimato dalla temperatura può sbagliare molto nel singolo giorno e anche di qualche decimo sul totale, soprattutto con vento, nebbia o vicino al mare.", "La temperatura nel collettore è fissa: con il serbatoio già caldo la resa vera è più bassa.", "La brina della pompa di calore e le perdite del suo serbatoio non sono contate."],
    fonti: [["Formula di Hargreaves descritta nel quaderno FAO Irrigation and Drainage 56: pagina di NCAR", "https://www.ncl.ucar.edu/Document/Functions/Crop/radsol3_hargreaves_fao56.shtml"], ["J. A. Duffie, W. A. Beckman, Solar Engineering of Thermal Processes: ore del giorno e piano inclinato", null]],
  };

  // ================================================================== 9. teleriscaldamento a orari, biomassa
  // per ora: q richiesta, resa ed el della pompa [kW], rete attiva (0/1), quotaRete = parte che la rete può dare con la sua temperatura
  // pareggio = COP sotto cui la rete costa meno (null: la rete serve solo quando la pompa non basta; Infinity: sempre la rete prima)
  function dueFonti(o) {
    const s = { pdc: 0, el: 0, rete: 0, scoperto: 0, orePdc: 0, oreRete: 0, oreScoperte: 0, cambi: 0, mesi: { pdc: zeri(), rete: zeri(), scoperto: zeri() } }; let prima = null;
    for (let i = 0; i < o.q.length; i++) {
      const q = o.q[i]; if (!(q > 0)) continue;
      const cop = o.el[i] > 0 ? o.resa[i] / o.el[i] : 0, max = o.attiva[i] ? Math.min(o.kwRete, q * o.quotaRete[i]) : 0, primaRete = max > 0 && o.pareggio !== null && cop < o.pareggio;
      const rete = primaRete ? max : Math.min(max, Math.max(0, q - o.resa[i])), pdc = Math.min(o.resa[i], q - rete), manca = Math.max(0, q - rete - pdc), k = o.mese[i] - 1;
      s.pdc += pdc; s.rete += rete; s.scoperto += manca; if (cop > 0) s.el += pdc / cop; if (pdc > 0) s.orePdc++; if (rete > 1e-3 * q) s.oreRete++; if (manca > 1e-3 * q) s.oreScoperte++;
      s.mesi.pdc[k] += pdc; s.mesi.rete[k] += rete; s.mesi.scoperto[k] += manca; if (prima !== null && prima !== primaRete) s.cambi++; prima = primaRete;
    }
    return s;
  }
  const copPareggio = (prezzoEl, prezzoCalore, resa) => prezzoEl * resa / prezzoCalore;
  // temperatura esterna sotto cui il COP (senza brina) scende sotto il pareggio; −Infinity = mai, Infinity = sempre
  function tScambio(cop, pareggio, da = -25, a = 20) { if (cop(da) >= pareggio) return -Infinity; if (cop(a) < pareggio) return Infinity; let x = da, y = a; for (let i = 0; i < 40; i++) { const m = (x + y) / 2; if (cop(m) < pareggio) x = m; else y = m; } return (x + y) / 2; }
  // una carica di legna in un serbatoio: kg, pci [kWh/kg], resa 0–1, ore di fuoco, preso [kW] dalla casa, ti, tmax, limite [°C], litri
  function caricaLegna(o) {
    const E = o.kg * o.pci * o.resa, avanza = Math.max(0, E - o.preso * o.ore), litri = B.litriPer(avanza, o.tmax - o.ti), C = B.CW * o.litri / 1000, tFine = o.ti + avanza / C, sale = avanza / o.ore / C;
    const oreSopra = tFine <= o.limite ? 0 : (o.ti >= o.limite ? o.ore : o.ore - (o.limite - o.ti) / sale) + (o.preso > 0 ? (tFine - Math.max(o.limite, 0)) * C / o.preso : Infinity);
    return { E, avanza, litri, tFine, oreSopra, oreScarico: o.preso > 0 ? avanza / o.preso : Infinity };
  }
  const TELE = (v) => v.fonte === "tele", BIO = (v) => v.fonte === "bio";
  const seconda = {
    n: 9, id: "seconda", titolo: "Con teleriscaldamento o biomassa", clima: true,
    domanda: "Quando usare la pompa di calore e quando l'altra fonte, se il teleriscaldamento va a orari o la legna scalda lo stesso serbatoio.",
    gruppi: [
      { titolo: "Altra fonte", campi: [S("fonte", "Insieme alla pompa di calore c'è", [["tele", "teleriscaldamento a orari"], ["bio", "caldaia a legna sullo stesso serbatoio"]], "tele")] },
      { titolo: "Calore e pompa di calore", campi: [...SCALDA({ picco: 60 }), CAMPO_MESI(), ...PDC({ kw: 50 })] },
      { titolo: "Teleriscaldamento", se: TELE, campi: [R("orari", "Orari della rete", [{ k: "da", et: "Dalle ore", min: 0, max: 24 }, { k: "a", et: "Alle ore", min: 0, max: 24 }], [[5, 10], [16, 21]], { max: 6 }), N("kw_rete", "Potenza dello scambiatore [kW]", 60, 0.5, 50000, 1), N("t_scamb", "Acqua che esce dallo scambiatore [°C]", 65, 30, 95, 0), N("resa_scamb", "Resa dello scambiatore e dei tubi [%]", 97, 50, 100, 0)] },
      { titolo: "Prezzi (facoltativi)", se: TELE, nota: "Scrivi il prezzo completo di ogni kWh in più, senza le quote fisse. Senza prezzi la rete entra solo quando la pompa non basta.", campi: [N("prezzo_el", "Elettricità [€/kWh]", null, 0.001, 5, 3, { facoltativo: true }), N("prezzo_calore", "Calore della rete [€/kWh]", null, 0.001, 5, 3, { facoltativo: true })] },
      { titolo: "Legna", se: BIO, nota: "Potere calorifico e rendimento sono esempi: dipendono dall'umidità della legna e dalla caldaia.", campi: [N("kg", "Legna per carica [kg]", 60, 1, 5000, 0), N("pci", "Potere calorifico [kWh/kg]", 4, 2, 5.5, 1), N("resa_legna", "Rendimento della caldaia [%]", 85, 30, 98, 0), N("ore_fuoco", "Durata della carica [ore]", 5, 0.5, 48, 1), N("cariche", "Cariche all'anno", 100, 0, 3000, 0), N("prezzo_legna", "Prezzo della legna [€/kg]", null, 0, 5, 2, { facoltativo: true }), N("prezzo_el2", "Elettricità [€/kWh]", null, 0.001, 5, 3, { facoltativo: true })] },
      { titolo: "Serbatoio", se: BIO, campi: [N("litri", "Volume [litri]", 2000, 50, 500000, 0), N("t_ini", "T all'accensione [°C]", 40, 20, 80, 0), N("t_max", "T massima [°C]", 85, 50, 95, 0), N("t_limite", "T oltre cui la pompa va fermata [°C]", 55, 30, 90, 0, { aiuto: "Limite dell'acqua che torna alla macchina: prendilo dal manuale." }), N("preso", "Calore preso dalla casa durante il fuoco [kW]", 20, 0, 5000, 1)] },
    ],
    calcola(v, x) {
      const e = erroreT(v); if (e) return { errore: e };
      const a = x.anni, s = simula(x.serie, x.ore, v), n = s.q.length, P = B.pompa({ cop: v.cop, ts: 7, tw: 35 }), curva = (te) => B.curvaAcqua(te, { mandata: v.mandata, tProgetto: v.t_progetto });
      if (!(s.calore > 0)) return { errore: "In questo comune, con questi dati, non serve mai riscaldamento." };
      if (v.fonte === "bio") return legna(v, x, s);
      if (!v.orari.length) return { errore: "Scrivi almeno un orario di servizio della rete." };
      const attiva = new Uint8Array(n), quotaRete = new Float64Array(n); let oreRich = 0;
      for (let i = 0; i < n; i++) { if (!(s.q[i] > 0)) continue; oreRich++; attiva[i] = v.orari.some((r) => dentro(x.ore.ora[i], r.da, r.a)) ? 1 : 0; const w = curva(x.serie.t[i]); quotaRete[i] = v.t_scamb >= w ? 1 : Math.max(0, (v.t_scamb - 20) / (w - 20)); }
      const o = { q: s.q, resa: s.resa, el: s.el, attiva, quotaRete, kwRete: v.kw_rete, mese: x.ore.mese }, resa = v.resa_scamb / 100, prezzi = fin(v.prezzo_el) && fin(v.prezzo_calore), par = prezzi ? copPareggio(v.prezzo_el, v.prezzo_calore, resa) : null;
      const soloPdc = dueFonti({ ...o, kwRete: 0, pareggio: null }), aiuto = dueFonti({ ...o, pareggio: null }), soloRete = dueFonti({ ...o, resa: new Float64Array(n), el: new Float64Array(n), pareggio: null }), migliore = prezzi ? dueFonti({ ...o, pareggio: par }) : aiuto, copTe = (te) => P.cop(te, curva(te)), ts = prezzi ? tScambio(copTe, par) : null;
      const euro = (r) => (r.el * v.prezzo_el + r.rete / resa * v.prezzo_calore) / a, casi = [["Solo pompa di calore", soloPdc], ["Pompa, e rete solo se non basta", aiuto], ...(prezzi ? [["La fonte che costa meno, ora per ora", migliore]] : []), ["Solo rete, nei suoi orari", soloRete]];
      const livelli = [1.5, 2, 2.5, 3, 3.5, 4, 4.5].map((c) => { const r = dueFonti({ ...o, pareggio: c }), t = tScambio(copTe, c); return [fmt(c, 1), t === -Infinity ? "mai" : t === Infinity ? "sempre" : `sotto ${fmt(t, 1)} °C`, r.oreRete / a, r.rete / a]; }), ordine = [8, 9, 10, 11, 0, 1, 2, 3, 4], m = migliore;
      const quando = ts === Infinity ? "la rete costa meno a ogni temperatura, nei suoi orari" : ts === -Infinity ? "la pompa di calore costa sempre meno" : `la rete costa meno quando fuori ci sono meno di ${fmt(ts, 1)} °C`;
      return {
        frase: prezzi ? `Con questi prezzi ${quando}: il COP di pareggio è ${fmt(par, 2)}.` : `La rete serve per ${fmt(aiuto.oreRete / a)} ore l'anno, quando la pompa non basta. Scrivi i due prezzi per sapere quando costa meno.`,
        cifre: [...(prezzi ? [{ v: par, dec: 2, et: "COP di pareggio", nota: "sotto, costa meno la rete" }] : []), { v: m.orePdc / a, u: "ore/anno", et: "con la pompa di calore accesa" }, { v: m.oreRete / a, u: "ore/anno", et: "con la rete accesa" }, { v: m.oreScoperte / a, u: "ore/anno", et: "con calore insufficiente", nota: `mancano ${fmt(m.scoperto / a)} kWh` }, { v: m.el / a, u: "kWh/anno", et: "di elettricità" }, ...(prezzi ? [{ v: euro(aiuto) - euro(m), u: "€/anno", et: "di risparmio scegliendo ora per ora", nota: "rispetto alla rete usata solo se la pompa non basta" }] : [])],
        avvisi: [...(m.oreScoperte / a > 1 ? [{ testo: `In ${fmt(m.oreScoperte / a)} ore l'anno la pompa non basta e la rete è spenta o non ce la fa: serve una macchina più grande, un serbatoio o più ore di rete.`, grave: true }] : []), ...(v.t_scamb < v.mandata ? [{ testo: "L'acqua dello scambiatore è meno calda di quella che serve nel giorno più freddo: la rete dà solo una parte del calore.", grave: true }] : []),
          { testo: "Logica di comando: 1) la rete è in orario? 2) il COP di adesso è sotto il pareggio? Due sì: rete. Altrimenti pompa. Metti un margine di 1–2 °C fra l'andata e il ritorno, per non cambiare fonte di continuo." }, ...(prezzi && m.cambi / a > 1 ? [{ testo: `Seguendo il solo costo si cambia fonte ${fmt(m.cambi / a)} volte l'anno.` }] : [])],
        grafici: [{ titolo: "Calore per fonte", tipo: "barre", x: ordine.map((k) => MESI[k]), serie: [{ nome: "pompa di calore", y: ordine.map((k) => m.mesi.pdc[k] / a), colore: 2 }, { nome: "rete", y: ordine.map((k) => m.mesi.rete[k] / a), colore: 1 }, { nome: "manca", y: ordine.map((k) => m.mesi.scoperto[k] / a), colore: 6 }], assey: "kWh/mese" },
          (() => { const te = Array.from({ length: 31 }, (_, i) => i - 12); return { titolo: "COP e temperatura esterna", tipo: "linee", x: te, serie: [{ nome: "COP senza brina", y: te.map(copTe), colore: 2 }, ...(prezzi ? [{ nome: "pareggio", y: te.map(() => par), colore: 1, tratto: "6 4" }] : [])], assex: "temperatura esterna [°C]", assey: "COP", decx: 0 }; })()],
        tabelle: [{ titolo: "Confronto", testa: ["Modo", "Pompa [kWh]", "Rete [kWh]", "Manca [kWh]", "Elettricità [kWh]", ...(prezzi ? ["Costo [€/anno]"] : [])], dec: [null, 0, 0, 0, 0, 0], righe: casi.map(([k, r]) => [k, r.pdc / a, r.rete / a, r.scoperto / a, r.el / a, ...(prezzi ? [euro(r)] : [])]), nota: "Valori all'anno. Il costo di un modo che lascia calore mancante non è confrontabile con gli altri." },
          { titolo: "Quando conviene la rete, secondo il COP di pareggio", testa: ["COP di pareggio", "Conviene la rete", "Ore di rete all'anno", "Calore dalla rete [kWh]"], dec: [null, null, 0, 0], righe: livelli, nota: "COP di pareggio = prezzo dell'elettricità · resa dello scambiatore / prezzo del calore. La temperatura è senza brina; le ore comprendono quelle in cui la pompa non basta." }],
      };
    },
    metodo: ["Il calore da dare cresce in linea retta con il freddo, solo nei mesi scelti. COP di pareggio = prezzo dell'elettricità · resa dello scambiatore / prezzo del calore della rete. Sotto questo COP un kWh di calore costa meno dalla rete.",
      "Ogni ora: se la rete è in orario e il COP è sotto il pareggio, lavora prima la rete e la pompa aggiunge quello che manca. Altrimenti lavora la pompa e la rete, se è in orario, la aiuta.",
      "Legna: litri = (kg · potere calorifico · rendimento − calore preso dalla casa durante il fuoco) / (1,163 · salto di temperatura), con il risultato in m³. La pompa resta ferma finché il serbatoio supera il suo limite."],
    limiti: ["Il serbatoio è considerato tutto alla stessa temperatura e senza perdite: con l'acqua calda in alto e la sonda in basso la pompa può ripartire prima.", "Con la legna il calcolo riguarda solo l'energia. Scarico di sicurezza, valvola termica e vaso di espansione li sceglie il progettista.", "Orari e limiti del teleriscaldamento dipendono dal contratto e dalle regole locali."],
    fonti: [["Bilancio di energia e ciclo di Carnot tarato sul dato di targa", null]],
  };
  function legna(v, x, s) {
    if (v.t_max <= v.t_ini + 5) return { errore: "La temperatura massima del serbatoio deve superare di almeno 5 °C quella all'accensione." };
    if (v.t_limite <= v.t_ini) return { errore: "Il serbatoio parte già oltre il limite della pompa: abbassa la T all'accensione o alza il limite." };
    const a = x.anni, w = { kg: v.kg, pci: v.pci, resa: v.resa_legna / 100, ore: v.ore_fuoco, preso: v.preso, ti: v.t_ini, tmax: v.t_max, limite: v.t_limite, litri: v.litri }, r = caricaLegna(w), basta = v.litri >= r.litri - 0.5;
    const giorni = []; let g = -1; for (let i = 0; i < s.q.length; i++) { if (x.ore.mmgg[i] !== g) { g = x.ore.mmgg[i]; giorni.push(0); } giorni[giorni.length - 1] += s.q[i]; }
    const utili = giorni.filter((d) => d >= r.E).length / a, scop = s.scop, calore = Math.min(r.E * v.cariche, s.calore / a), el = calore / scop, euro = fin(v.prezzo_el2) ? el * v.prezzo_el2 - (v.prezzo_legna || 0) * v.kg * v.cariche : null, parita = fin(v.prezzo_el2) ? v.prezzo_el2 * v.pci * w.resa / scop : null;
    const h = Array.from({ length: 49 }, (_, i) => i / 2), C_ = B.CW * v.litri / 1000, T_ = (t) => (t <= v.ore_fuoco ? v.t_ini + r.avanza * t / v.ore_fuoco / C_ : Math.max(v.t_ini, r.tFine - v.preso * (t - v.ore_fuoco) / C_)), vol = [...new Set([500, 1000, 1500, 2000, 3000, 5000, v.litri])].sort((p, q) => p - q);
    return {
      frase: basta ? `Il serbatoio basta: una carica lo porta a ${fmt(r.tFine)} °C e la pompa di calore resta ferma per ${r.oreSopra === Infinity ? "tutto il tempo, perché la casa non prende calore" : `${fmt(r.oreSopra, 1)} ore`}.` : `Il serbatoio è piccolo: per assorbire una carica servono ${fmt(r.litri)} litri, non ${fmt(v.litri)}.`,
      cifre: [{ v: r.E, u: "kWh", et: "di calore da una carica" }, { v: r.litri, u: "litri", et: "di serbatoio necessari" }, { v: r.oreSopra, dec: 1, u: "ore", et: "di fermo della pompa per ogni carica" }, { v: el, u: "kWh/anno", et: "di elettricità risparmiata", nota: `COP stagionale ${fmt(scop, 2)}` }, { v: utili, u: "giorni/anno", et: "in cui la casa usa tutta una carica" }, ...(euro !== null ? [{ v: euro, u: "€/anno", et: fin(v.prezzo_legna) ? "risparmio, pagando la legna" : "risparmio con legna gratis" }] : [])],
      avvisi: [...(!basta ? [{ testo: "Con troppo poca acqua il serbatoio supera la temperatura massima: rischio di ebollizione. Carica meno legna o aumenta i litri, e fai verificare le protezioni al progettista.", grave: true }] : []), ...(v.cariche > utili ? [{ testo: `Le cariche sono più dei giorni in cui la casa le usa per intero (${fmt(utili)}): in parte il calore resta nel serbatoio o va perso.` }] : []), ...(v.preso > v.picco ? [{ testo: "Il calore preso durante il fuoco supera quello del giorno più freddo: controllalo.", grave: true }] : []),
        { testo: "Ferma la pompa con una sonda in basso nel serbatoio o sul ritorno, mai con la sola temperatura esterna: la legna non si spegne a comando." }, ...(parita !== null ? [{ testo: `La legna conviene se costa meno di ${fmt(parita, 2)} € al kg.` }] : [])],
      grafici: [{ titolo: "Temperatura del serbatoio dopo una carica", tipo: "linee", x: h, serie: [{ nome: "serbatoio", y: h.map(T_), colore: 1 }, { nome: "limite della pompa", y: h.map(() => v.t_limite), colore: 2, tratto: "6 4" }, { nome: "massimo", y: h.map(() => v.t_max), colore: 6, tratto: "2 4" }], assex: "ore dall'accensione", assey: "°C", zero: false }],
      tabelle: [{ titolo: "Se cambi il serbatoio", testa: ["Litri", "T raggiunta [°C]", "Fermo della pompa [ore]"], dec: [0, 0, 1], righe: vol.map((l) => { const q = caricaLegna({ ...w, litri: l }); return [l, q.tFine > v.t_max ? `oltre ${fmt(v.t_max)}` : q.tFine, q.oreSopra]; }) }],
    };
  }

  // ================================================================== 10. ripresa dopo un'assenza: aria e massa
  // c = { H [kW/K], ca, cm [kWh/K] di aria-arredi e di muri, g [kW/K] fra i due }; le dispersioni partono dall'aria. Passo implicito, sempre stabile.
  const PESO = { leggera: 40, media: 80, pesante: 130 }, C_ARIA = 10, G_MASSA = 10, RITARDO = { aria: 0.1, radiatori: 0.3, radiante: 3 };     // Wh/(m²·K), Wh/(m²·K), W/(m²·K), ore: ipotesi di EuGEnio
  const casa = (H, mq, peso) => ({ H, ca: mq * C_ARIA / 1000, cm: mq * PESO[peso] / 1000, g: mq * G_MASSA / 1000 });
  // s = { a, m }: un passo verso la temperatura voluta con potenza fra 0 e pmax [kW]; ritorna la potenza usata
  function passo(s, c, te, voluta, pmax, dt) {
    const m1 = (c.cm * s.m / dt + c.g * voluta) / (c.cm / dt + c.g), serve = c.ca * (voluta - s.a) / dt + c.H * (voluta - te) + c.g * (voluta - m1), p = Math.max(0, Math.min(pmax, serve));
    const k = c.g / (c.cm / dt + c.g), a = (c.ca * s.a / dt + p + c.H * te + k * c.cm * s.m / dt) / (c.ca / dt + c.H + c.g - c.g * k), m = (c.cm * s.m / dt + c.g * a) / (c.cm / dt + c.g);
    s.a = a; s.m = m; return p;
  }
  const passoH = (ore) => Math.max(0.05, ore / 2000), MAX_ORE = 240;
  const disponibileDopo = (o, t) => (o.ritardo > 0 ? o.p * (1 - Math.exp(-t / o.ritardo)) : o.p);
  // ore per riportare l'aria alla temperatura voluta da uno stato; o = { c, te, t, p, ritardo }
  function ripresa(o, s0, dt) {
    if (s0.a >= o.t - 0.02) return { ore: 0, m: s0.m }; if (!(o.p > o.c.H * (o.t - o.te) + EPS)) return { ore: Infinity, m: s0.m };
    const s = { ...s0 }; for (let h = dt; h <= MAX_ORE; h += dt) { passo(s, o.c, o.te, o.t, disponibileDopo(o, h), dt); if (s.a >= o.t - 0.02) return { ore: h, m: s.m }; }
    return { ore: Infinity, m: s.m };
  }
  // tenuto = parte del calore data prima della ripresa per non scendere sotto la minima [kWh]
  // assenza di L ore, macchina spenta o casa tenuta a minima; → T alla fine, ore di ripresa al rientro, anticipo per trovare caldo, calore con l'anticipo e tenendo sempre caldo
  function assenza(o, L, s0 = { a: o.t, m: o.t }) {
    const dt = passoH(L), n = Math.max(1, Math.round(L / dt)), d = L / n, s = { ...s0 }, a = [s.a], m = [s.m], dato = [0], min = fin(o.minima) ? Math.min(o.minima, o.t) : -Infinity;
    for (let i = 0; i < n; i++) { const p = passo(s, o.c, o.te, min === -Infinity ? -1e6 : min, min === -Infinity ? 0 : o.p, d); a.push(s.a); m.push(s.m); dato.push(dato[i] + p * d); }
    const fine = { a: a[n], m: m[n] }, r = ripresa(o, fine, Math.min(d, 0.1)); let x = 0, y = n;
    if (ripresa(o, { a: a[1], m: m[1] }, d).ore === Infinity) return { fine, ripresa: r, anticipo: Infinity, calore: null, sempre: o.c.H * (o.t - o.te) * L, a, m, d };
    while (y - x > 1) { const k = (x + y) >> 1; if (ripresa(o, { a: a[k], m: m[k] }, d).ore <= (n - k) * d + EPS) x = k; else y = k; }
    const q = { a: a[x], m: m[x] }; let disp = 0; for (let i = 1; i <= x; i++) disp += o.c.H * (a[i] - o.te) * d; for (let i = x, h = d; i < n; i++, h += d) { passo(q, o.c, o.te, o.t, disponibileDopo(o, h), d); disp += o.c.H * (q.a - o.te) * d; }
    return { fine, ripresa: r, anticipo: (n - x) * d, calore: Math.max(0, disp), tenuto: Math.min(dato[x], Math.max(0, disp)), arrivo: q, sempre: o.c.H * (o.t - o.te) * L, a, m, d };
  }
  // potenza per tornare caldi in un certo numero di ore
  function potenzaPer(o, s0, ore) { let x = 0, y = o.c.H * (o.t - o.te) + (o.c.ca + o.c.cm) * (o.t - s0.a + 1) / Math.max(ore, 0.05) * 20; for (let i = 0; i < 24; i++) { const p = (x + y) / 2; if (ripresa({ ...o, p }, s0, Math.min(0.05, ore / 20)).ore <= ore) y = p; else x = p; } return y; }
  const VOCI_PESO = [["leggera", "leggera: legno, cartongesso"], ["media", "media: laterizio"], ["pesante", "pesante: pietra, cemento, mattoni pieni"]];

  const ritorno = {
    n: 10, id: "ripresa", titolo: "Ripresa dopo un'assenza", clima: false,
    domanda: "Quanto scende la temperatura se spegni, quante ore servono per tornare al caldo e se spegnere conviene davvero.",
    gruppi: [
      { titolo: "Casa", campi: [N("picco", "Calore con il freddo di progetto [kW]", 7, 0.5, 5000, 1), N("t_progetto", "T esterna di progetto [°C]", -5, -30, 10, 1), N("t_esterna", "T esterna in un giorno medio [°C]", 5, -20, 15, 1), N("mq", "Superficie riscaldata [m²]", 120, 10, 100000, 0), S("peso", "Struttura", VOCI_PESO, "media"), N("t_casa", "T voluta in casa [°C]", 20, 15, 24, 1)] },
      { titolo: "Assenza", campi: [N("ore_via", "Ore senza riscaldamento", 10, 1, 720, 0), N("minima", "Non scendere sotto [°C]", null, 5, 20, 1, { facoltativo: true, aiuto: "Vuoto: tutto spento." })] },
      { titolo: "Pompa di calore", campi: [N("kw", "Potenza di targa a 7/35 [kW]", 12, 0.5, 5000, 1), N("cop", "COP di targa a 7/35", 4.3, 1.5, 8, 2), N("altra", "Altra potenza per la ripresa [kW]", 0, 0, 5000, 1), N("mandata", "Acqua nel funzionamento normale [°C]", 35, 25, 75, 0), N("mandata_rip", "Acqua durante la ripresa [°C]", 45, 25, 75, 0), S("terminali", "Terminali", [["aria", "ventilconvettori o split"], ["radiatori", "radiatori"], ["radiante", "pavimento radiante"]], "radiatori")] },
    ],
    calcola(v) {
      if (v.t_esterna >= v.t_casa - 2) return { errore: "La temperatura esterna media deve essere più bassa di quella voluta in casa." };
      if (v.t_esterna < v.t_progetto) return { errore: "Il giorno medio non può essere più freddo di quello di progetto." };
      if (v.minima !== null && v.minima >= v.t_casa) return { errore: "La temperatura minima deve essere più bassa di quella voluta." };
      const H = v.picco / (20 - v.t_progetto), c = casa(H, v.mq, v.peso), P = B.pompa({ cop: v.cop, ts: 7, tw: 35 }), caso = (te, L = v.ore_via) => { const o = { c, te, t: v.t_casa, p: v.kw * B.potenzaRel(te, v.mandata_rip) + v.altra, ritardo: RITARDO[v.terminali], minima: v.minima }; return { o, r: assenza(o, L) }; };
      const F_ = caso(v.t_progetto), M = caso(v.t_esterna), tau = (c.ca + c.cm) / H, copN = P.cop(v.t_esterna, v.mandata), copR = P.cop(v.t_esterna, v.mandata_rip), m = M.r, elS = m.sempre / copN, elO = m.calore === null ? null : m.tenuto / copN + (m.calore - m.tenuto) / copR, diff = elO === null ? null : elS - elO;
      const L = v.ore_via, rOk = [F_, M].map((k) => (k.r.ripresa.ore === Infinity ? 24 : k.r.ripresa.ore)), fine = L + Math.min(96, Math.max(4, 1.3 * Math.max(...rOk))), np = 160, passi = Array.from({ length: np + 1 }, (_, i) => fine * i / np);
      const traccia = ({ o }) => { const s = { a: o.t, m: o.t }, y = [s.a], d = fine / np / 8; let h = 0; for (let i = 0; i < np * 8; i++) { h += d; if (h <= L + EPS) passo(s, c, o.te, fin(o.minima) ? o.minima : -1e6, fin(o.minima) ? o.p : 0, d); else passo(s, c, o.te, o.t, disponibileDopo(o, h - L), d); if (i % 8 === 7) y.push(s.a); } return y; };
      const durate = [...new Set([8, 12, 24, 48, 96, 168, L])].sort((p, q) => p - q), R_ = m.ripresa.ore, anti = m.anticipo;
      return {
        frase: R_ === Infinity ? "Con questa potenza la casa non torna alla temperatura voluta nemmeno in un giorno medio: serve più potenza." : `In un giorno medio, dopo ${fmt(L)} ore la casa scende a ${fmt(m.fine.a, 1)} °C e per tornare al caldo servono ${ore1(R_)}; nel giorno più freddo ${ore1(F_.r.ripresa.ore)}.`,
        cifre: [{ v: m.fine.a, dec: 1, u: "°C", et: "in casa alla fine dell'assenza", nota: `nel giorno più freddo ${fmt(F_.r.fine.a, 1)} °C` }, { v: R_, dec: 1, u: "ore", et: "di ripresa in un giorno medio" }, { v: F_.r.ripresa.ore, dec: 1, u: "ore", et: "di ripresa nel giorno più freddo" }, { v: anti, dec: 1, u: "ore", et: "di anticipo per trovare caldo", nota: `nel giorno più freddo ${F_.r.anticipo === Infinity ? "non basta" : `${fmt(F_.r.anticipo, 1)} ore`}` }, { v: tau, u: "ore", et: "costante di tempo della casa" }, ...(diff !== null ? [{ v: diff, dec: 1, u: "kWh", et: diff >= 0 ? "elettrici risparmiati spegnendo" : "elettrici: spegnere consuma di più" }] : [])],
        avvisi: [...(F_.r.ripresa.ore === Infinity ? [{ testo: `Nel giorno più freddo la macchina dà ${fmt(F_.o.p, 1)} kW: appena quanto la casa disperde o meno. Quando fa molto freddo non spegnere.`, grave: true }] : []), ...(F_.r.fine.a < 7 ? [{ testo: "Nel giorno più freddo la casa scende sotto 7 °C: rischio di gelo nei tubi vicino alle pareti esterne. Tieni una temperatura minima.", grave: true }] : []),
          ...(diff !== null && diff < 0 ? [{ testo: "Per recuperare in fretta l'acqua è più calda e il COP scende: qui tenere la temperatura costa meno che spegnere." }] : []), ...(R_ > 0 && R_ !== Infinity && v.t_casa - m.ripresa.m > 1 ? [{ testo: `Quando l'aria è tornata calda, i muri sono ancora a ${fmt(m.ripresa.m, 1)} °C: la sensazione di freddo dura più a lungo.` }] : [])],
        grafici: [{ titolo: "Temperatura dell'aria in casa", tipo: "linee", x: passi, serie: [{ nome: `fuori ${fmt(v.t_esterna, 1)} °C`, y: traccia(M), colore: 1 }, { nome: `fuori ${fmt(v.t_progetto, 1)} °C`, y: traccia(F_), colore: 2 }], assex: "ore dallo spegnimento", assey: "°C", zero: false, nota: `La macchina riparte dopo ${fmt(L)} ore.` }],
        tabelle: [{ titolo: "Assenze più o meno lunghe", testa: ["Ore di assenza", "T in casa, giorno medio [°C]", "Ripresa [ore]", "T in casa, giorno più freddo [°C]", "Ripresa [ore]"], dec: [0, 1, 1, 1, 1], righe: durate.map((l) => { const p = l === L ? M.r : caso(v.t_esterna, l).r, q = l === L ? F_.r : caso(v.t_progetto, l).r; return [l, p.fine.a, p.ripresa.ore, q.fine.a, q.ripresa.ore]; }) },
          { titolo: "Potenza per una ripresa più veloce", testa: ["Ore di ripresa", "Giorno medio [kW]", "Giorno più freddo [kW]"], dec: [0, 1, 1], righe: [1, 2, 4, 8].map((h) => [h, potenzaPer(M.o, m.fine, h), potenzaPer(F_.o, F_.r.fine, h)]), nota: `Con ${fmt(v.mandata_rip)} °C di mandata la macchina dà ${fmt(M.o.p, 1)} kW nel giorno medio e ${fmt(F_.o.p, 1)} kW in quello più freddo. Anche i terminali devono reggere quella potenza.` }],
      };
    },
    metodo: ["La casa è fatta di due parti: aria con gli arredi, che si scalda in fretta, e muri, che si scaldano piano. Il calore esce in proporzione alla differenza con l'esterno; la macchina dà al massimo la sua potenza a quella temperatura.",
      `Ipotesi di EuGEnio: aria e arredi ${C_ARIA} Wh/K per m²; muri ${PESO.leggera}, ${PESO.media} o ${PESO.pesante} Wh/K per m²; scambio fra aria e muri ${G_MASSA} W/K per m². I terminali arrivano alla piena potenza con un ritardo di ${fmt(RITARDO.aria, 1)}, ${fmt(RITARDO.radiatori, 1)} o ${fmt(RITARDO.radiante)} ore.`,
      "Consumo: tenere caldo = calore disperso / COP normale. Spegnere = calore disperso con la casa più fredda / COP con l'acqua della ripresa; il calore che serve a non scendere sotto la temperatura minima è contato con il COP normale. L'anticipo è calcolato per arrivare alla temperatura voluta al rientro."],
    limiti: ["Temperatura esterna costante, senza sole né calore di persone ed elettrodomestici: nella realtà si scende un po' meno.", "Oltre 10 giorni di ripresa il risultato è «mai».", "È un ordine di grandezza: la prova vera è una notte spenta con un termometro in casa.", "La brina non è contata: nelle mattine umide la ripresa è più lenta."],
    fonti: [["Bilancio di energia di una casa con due capacità", null]],
  };

  // ================================================================== 11. casi particolari
  // radiante: q verso l'alto [W/m²], ro e ru resistenze sopra e sotto i tubi [m²K/W]
  function versoIlBasso(q, ro, ru, ti, ts) { const giu = Math.max(0, (ro * q + ti - ts) / ru), base = Math.max(0, (ti - ts) / (ro + ru)); return { giu, base, extra: Math.max(0, giu - base) }; }
  function sfioro(zone, gmin) {                         // portate in l/h
    const libere = zone.filter((z) => z.aperta !== "si").map((z) => z.lh).sort((a, b) => b - a), sempre = somma(zone.filter((z) => z.aperta === "si").map((z) => z.lh)); let n = 0, g = sempre; while (g < gmin - EPS && n < libere.length) g += libere[n++];
    return { sempre, tutte: sempre + somma(libere), serve: Math.max(0, gmin - sempre), zone: g < gmin - EPS ? Infinity : n };
  }
  // settimana tipo con g giorni d'uso di fila: calore disperso in una settimana, anticipo e T minima toccata. Due settimane per stabilizzare i muri.
  function settimana(o, giorni) {
    const uso = 24 * giorni, L = 168 - uso; if (!(L > 0)) return { calore: o.c.H * (o.t - o.te) * 168, anticipo: 0, minima: o.t };
    let s = { a: o.t, m: o.t }, r; for (let k = 0; k < 2; k++) { r = assenza(o, L, s); if (r.anticipo === Infinity) return { calore: null, anticipo: Infinity, minima: r.fine.a }; s = { ...r.arrivo }; for (let h = 0; h < uso; h += 0.25) passo(s, o.c, o.te, o.t, o.p, 0.25); }
    const k = Math.max(0, Math.round((L - r.anticipo) / r.d)); return { calore: r.calore + o.c.H * (o.t - o.te) * uso, anticipo: r.anticipo, minima: r.a[k] };
  }
  const E = (k) => (v) => v.caso === k;
  function calcolaSaltuario(v) {
    if (v.t_media >= v.t_uso - 2) return { errore: "La T esterna media deve essere più bassa di quella voluta in casa." }; if (v.t_media < v.t_progetto) return { errore: "La T media della stagione non può essere più bassa di quella di progetto." };
    if (v.t_vuota >= v.t_uso) return { errore: "La temperatura nei giorni vuoti deve essere più bassa di quella d'uso." }; if (!v.fonti_calore.length) return { errore: "Scrivi almeno una fonte di calore." };
    const H = v.picco / (20 - v.t_progetto), c = casa(H, v.mq, v.peso), o = (p, te, min) => ({ c, te, t: v.t_uso, p, ritardo: 0.3, minima: min }), sett = v.settimane, sempre = H * (v.t_uso - v.t_media) * 168 * sett;
    const righe = v.fonti_calore.map((f) => { const med = settimana(o(f.kw, v.t_media, v.t_vuota), v.giorni), fr = settimana(o(f.kw, v.t_progetto, v.t_vuota), v.giorni), cal = med.calore === null ? null : med.calore * sett, en = cal === null ? null : cal / f.resa, costo = en === null || (f.prezzo === null && f.manut === null && f.spesa === null) ? null : en * (f.prezzo || 0) + (f.manut || 0) + (f.spesa || 0) / (f.anni || 15); return { f, med, fr, cal, en, costo }; });
    const p = righe[0], temp = [...new Set([v.t_uso, 16, 12, v.t_vuota])].filter((t) => t <= v.t_uso && t >= v.t_vuota).sort((x, y) => y - x).map((t) => { const r = t === v.t_uso ? { calore: sempre / sett, anticipo: 0 } : settimana(o(p.f.kw, v.t_media, t), v.giorni); return [fmt(t, 0), r.calore === null ? null : r.calore * sett, r.calore === null ? null : r.calore * sett / p.f.resa, r.anticipo]; });
    const conPrezzo = righe.filter((r) => r.costo !== null && r.f.prezzo !== null), meno = conPrezzo.length > 1 ? conPrezzo.reduce((x, y) => (y.costo < x.costo ? y : x)) : null, risp = p.cal === null ? null : 100 * (1 - p.cal / sempre), nome = (f) => f.nome || "Fonte";
    return {
      frase: p.cal === null ? `«${nome(p.f)}» non riesce a riportare la casa a ${fmt(v.t_uso)} °C: serve più potenza.` : `Tenere la casa a ${fmt(v.t_vuota)} °C nei giorni vuoti riduce il calore del ${fmt(risp)} %, ma bisogna accendere ${ore1(p.med.anticipo)} prima dell'arrivo${meno ? `. La fonte che costa meno è «${nome(meno.f)}»` : ""}.`,
      cifre: [{ v: p.med.anticipo, dec: 1, u: "ore", et: "di anticipo in un periodo medio", nota: nome(p.f) }, { v: p.fr.anticipo, dec: 1, u: "ore", et: "di anticipo nei giorni più freddi" }, ...(p.cal !== null ? [{ v: p.cal, u: "kWh/anno", et: "di calore", nota: `sempre acceso ${fmt(sempre)} kWh` }, { v: p.en, u: "kWh/anno", et: "di energia comprata" }] : []), ...(meno ? [{ v: meno.costo, u: "€/anno", et: `con «${nome(meno.f)}»` }] : [])],
      avvisi: [...(righe.some((r) => r.fr.anticipo === Infinity) ? [{ testo: `Nei giorni più freddi non bastano: ${righe.filter((r) => r.fr.anticipo === Infinity).map((r) => `«${nome(r.f)}»`).join(", ")}.`, grave: true }] : []), { testo: "Una casa fredda e chiusa è umida: controlla muffa e condensa, e lascia un po' di ricambio d'aria." }, { testo: "Con un fotovoltaico conviene accendere nelle ore di sole prima dell'arrivo." }],
      grafici: [{ titolo: "Calore secondo la temperatura nei giorni vuoti", tipo: "barre", x: temp.map((t) => `${t[0]} °C`), serie: [{ nome: "calore", y: temp.map((t) => t[1]) }], assey: "kWh/anno" }],
      tabelle: [{ titolo: "Fonti a confronto", testa: ["Fonte", "Anticipo medio [ore]", "Anticipo con il freddo [ore]", "Energia [kWh/anno]", "Costo [€/anno]"], dec: [null, 1, 1, 0, 0], righe: righe.map((r) => [nome(r.f), r.med.anticipo, r.fr.anticipo, r.en, r.costo]), nota: "Costo = energia · prezzo + manutenzione + spesa divisa per gli anni, solo con i valori che hai scritto." }, { titolo: `Temperatura nei giorni vuoti, con «${nome(p.f)}»`, testa: ["T tenuta [°C]", "Calore [kWh/anno]", "Energia [kWh/anno]", "Anticipo [ore]"], dec: [null, 0, 0, 1], righe: temp }],
    };
  }
  function calcolaRadiante(v) {
    const r = versoIlBasso(v.q_su, v.r_sopra, v.r_sotto, v.t_stanza, v.t_sotto), agg = v.gia === "si" ? r.extra : r.giu, tot = v.q_su + r.giu, kw = (w) => w * v.mq_rad / 1000, mm = r.giu > 0 ? 1000 * v.lambda * v.r_sotto : 0, serie = [0.25, 0.5, 0.75, 1, 1.5, 2, 3, 4];
    if (v.t_stanza + v.r_sopra * v.q_su < v.t_sotto) return { errore: "Sotto il pavimento fa più caldo che nei tubi: il calore non scende. Controlla la temperatura sotto." };
    return {
      frase: `Il pavimento perde verso il basso ${fmt(r.giu, 1)} W/m², ma alla potenza della macchina devi aggiungere ${v.gia === "si" ? "solo " : ""}${fmt(agg, 1)} W/m², cioè ${fmt(kw(agg), 2)} kW.`,
      cifre: [{ v: r.giu, dec: 1, u: "W/m²", et: "verso il basso", nota: `${fmt(100 * r.giu / v.q_su)} % della resa verso l'alto` }, { v: r.base, dec: 1, u: "W/m²", et: "che il pavimento perderebbe anche senza tubi" }, { v: 1000 * kw(agg), u: "W", et: "da aggiungere al carico calcolato" }, { v: kw(agg) * v.ore_eq, u: "kWh/anno", et: "di calore in più" }, { v: 1000 * B.portata(kw(tot), v.salto), u: "l/h", et: "di acqua, per il calore totale" }, { v: mm, u: "mm", et: "di isolante in più per dimezzare la perdita" }],
      avvisi: [v.gia === "si" ? { testo: `Se aggiungi tutti i ${fmt(r.giu, 1)} W/m² conti due volte la perdita del pavimento, che è già nel carico della stanza.` } : { testo: "Hai scelto un carico senza la perdita del pavimento: si aggiunge tutta." }, ...(r.giu > 0.3 * v.q_su ? [{ testo: "Perdita alta: l'isolamento sotto i tubi è scarso per quello che c'è sotto.", grave: true }] : []), ...(v.q_su > 100 ? [{ testo: "Oltre circa 100 W/m² la superficie del pavimento diventa troppo calda nelle stanze abitate.", grave: true }] : [])],
      grafici: [{ titolo: "Perdita secondo l'isolamento sotto i tubi", tipo: "linee", x: serie, serie: [{ nome: "verso il basso", y: serie.map((x) => versoIlBasso(v.q_su, v.r_sopra, x, v.t_stanza, v.t_sotto).giu), colore: 1 }, { nome: "in più rispetto al pavimento senza tubi", y: serie.map((x) => versoIlBasso(v.q_su, v.r_sopra, x, v.t_stanza, v.t_sotto).extra), colore: 2 }], assex: "resistenza sotto i tubi [m²K/W]", assey: "W/m²" }],
      tabelle: [{ titolo: "Potenza sulla superficie", testa: ["Voce", "W/m²", "kW"], dec: [null, 1, 2], righe: [["Verso l'alto", v.q_su, kw(v.q_su)], ["Verso il basso", r.giu, kw(r.giu)], ["Totale all'acqua", tot, kw(tot)], ["Da aggiungere al carico calcolato", agg, kw(agg)]] }],
    };
  }
  function calcolaSfioro(v) {
    if (!v.zone.length) return { errore: "Scrivi almeno una zona." };
    const g = v.portata_min * 60, r = sfioro(v.zone, g), kw = (q) => B.pompaKW(q / 1000, v.prevalenza, v.resa_pompa / 100), e = kw(r.serve) * v.ore_sfioro, ok = r.serve < 0.5, nz = v.zone.filter((z) => z.aperta !== "si").sort((a, b) => b.lh - a.lh); let acc = r.sempre;
    return {
      frase: ok ? `Le zone sempre aperte danno ${fmt(r.sempre)} l/h: bastano per la portata minima e la valvola di sfioro non serve.` : r.zone === Infinity ? `Anche con tutte le zone aperte passano ${fmt(r.tutte)} l/h, meno dei ${fmt(g)} l/h richiesti: serve un separatore o un serbatoio.` : `Con tutte le altre zone chiuse la valvola di sfioro deve far passare ${fmt(r.serve)} l/h, oppure vanno lasciate sempre aperte altre ${fmt(r.zone)} zone.`,
      cifre: [{ v: g, u: "l/h", et: "portata minima della macchina" }, { v: r.sempre, u: "l/h", et: "nelle zone sempre aperte" }, { v: r.serve, u: "l/h", et: "da far passare nello sfioro" }, { v: r.zone === Infinity ? "non bastano" : r.zone, et: "zone in più da lasciare aperte", nota: "partendo dalle più grandi" }, { v: e, u: "kWh/anno", et: "di pompa per l'acqua sfiorata" }],
      avvisi: [...(r.tutte < g ? [{ testo: "La rete non porta la portata minima nemmeno tutta aperta: lo sfioro non risolve.", grave: true }] : []), ...(ok ? [] : [{ testo: "Metti lo sfioro nel punto più lontano dalla macchina: più acqua nel giro, meno accensioni. Vicino alla macchina l'acqua torna subito indietro e la pompa si ferma dopo pochi minuti." }, { testo: "In alternativa bastano uno o due terminali senza valvola, per esempio gli scaldasalviette." }])],
      tabelle: [{ titolo: "Aprendo una zona alla volta", testa: ["Zone aperte", "Portata nelle zone [l/h]", "Nello sfioro [l/h]"], dec: [null, 0, 0], righe: [["solo quelle sempre aperte", r.sempre, r.serve], ...nz.map((z) => { acc += z.lh; return [`+ ${z.nome || "zona"}`, acc, Math.max(0, g - acc)]; })] }],
    };
  }
  function calcolaMare(v) {
    const no = v.soglia_no, att = v.soglia_att; if (no !== null && att !== null && att < no) return { errore: "La distanza con protezione deve essere più grande di quella in cui la macchina è esclusa." };
    const fascia = no === null && att === null ? null : no !== null && v.distanza < no ? "no" : att !== null && v.distanza < att ? "prot" : "ok", esposta = v.esposizione !== "riparata", trattata = v.batteria !== "standard";
    const righe = [["Distanza dal mare", `${fmt(v.distanza)} m`], ["Distanza minima del costruttore", no === null ? "da chiedere" : `${fmt(no)} m`], ["Protezione richiesta fino a", att === null ? "da chiedere" : `${fmt(att)} m`], ["Posizione", esposta ? "esposta: cerca un lato riparato dal vento di mare" : "riparata dal vento di mare"], ["Batteria", trattata ? "trattata: chiedi prova e garanzia scritte" : "senza trattamento"], ["Lavaggi con acqua dolce", `${fmt(v.lavaggi)} all'anno`]];
    return {
      frase: fascia === null ? "Senza le distanze del costruttore non si può dire se la macchina va bene: chiedile e scrivile qui." : fascia === "no" ? `A ${fmt(v.distanza)} m dal mare il costruttore esclude questa macchina: cambia posizione o modello.` : fascia === "prot" ? (trattata ? `A ${fmt(v.distanza)} m dal mare serve una batteria protetta, e quella scelta lo è.` : `A ${fmt(v.distanza)} m dal mare serve una batteria protetta: quella scelta non basta.`) : att === null ? `A ${fmt(v.distanza)} m dal mare la macchina è ammessa, ma manca la distanza entro cui serve la protezione: chiedila al costruttore.` : `A ${fmt(v.distanza)} m dal mare il costruttore non chiede protezioni${no === null ? "; fatti confermare anche la distanza minima" : ""}.`,
      cifre: [{ v: v.distanza, u: "m", et: "dal mare" }, ...(no !== null ? [{ v: v.distanza - no, u: "m", et: "di margine sulla distanza minima" }] : []), ...(att !== null ? [{ v: v.distanza - att, u: "m", et: "di margine sulla fascia con protezione" }] : []), { v: v.lavaggi, u: "all'anno", et: "lavaggi con acqua dolce" }],
      avvisi: [...(fascia === "no" || (fascia === "prot" && !trattata) ? [{ testo: "La corrosione della batteria può non essere coperta dalla garanzia.", grave: true }] : []), ...(esposta && v.soglia_att !== null && fascia === "ok" && v.distanza < 2 * att ? [{ testo: "Sei poco oltre la fascia e la posizione prende il vento di mare: la protezione è prudente." }] : []), { testo: "Da scrivere nell'ordine: trattamento della batteria, viti e mobile resistenti al sale, garanzia valida a questa distanza, lavaggi compresi nella manutenzione." }],
      tabelle: [{ titolo: "Promemoria per l'ordine", testa: ["Voce", "Valore"], righe }],
    };
  }
  const casi = {
    n: 11, id: "casi", titolo: "Casi particolari", clima: false,
    domanda: "Casa usata di rado, perdite del pavimento radiante verso il basso, valvola di sfioro, macchina vicino al mare: scegli il tuo caso.",
    gruppi: [
      { titolo: "Caso", campi: [S("caso", "Che cosa vuoi verificare", [["saltuario", "casa o ufficio usati di rado"], ["radiante", "perdite del radiante verso il basso"], ["sfioro", "valvola di sfioro con le zone chiuse"], ["mare", "macchina vicino al mare"]], "saltuario")] },
      { titolo: "Casa", se: E("saltuario"), campi: [N("picco", "Calore con il freddo di progetto [kW]", 15, 0.5, 5000, 1), N("t_progetto", "T esterna di progetto [°C]", -5, -30, 10, 1), N("t_media", "T esterna media della stagione [°C]", 6, -15, 15, 1), N("settimane", "Settimane di riscaldamento", 26, 1, 52, 0), N("mq", "Superficie riscaldata [m²]", 250, 10, 100000, 0), S("peso", "Struttura", VOCI_PESO, "media")] },
      { titolo: "Uso", se: E("saltuario"), campi: [N("giorni", "Giorni d'uso alla settimana, di fila", 2, 1, 7, 0), N("t_uso", "T quando la usi [°C]", 20, 15, 24, 1), N("t_vuota", "T nei giorni vuoti [°C]", 8, 5, 20, 1)] },
      { titolo: "Fonti di calore", se: E("saltuario"), nota: "Resa: il COP stagionale per una pompa di calore, il rendimento per una caldaia, 1 per le stufe elettriche. Prezzi, spesa e manutenzione sono facoltativi. Potenze e rese sono esempi.",
        campi: [R("fonti_calore", "Fonti da confrontare", [{ k: "nome", et: "Fonte", tipo: "testo" }, { k: "kw", et: "kW", min: 0.5, max: 10000, dec: 1 }, { k: "resa", et: "Resa", min: 0.3, max: 8, dec: 2 }, { k: "prezzo", et: "Energia [€/kWh]", min: 0, max: 5, dec: 3, facoltativo: true }, { k: "spesa", et: "Spesa [€]", min: 0, max: 1e8, facoltativo: true }, { k: "manut", et: "Manutenzione [€/anno]", min: 0, max: 1e7, facoltativo: true }, { k: "anni", et: "Durata [anni]", min: 1, max: 50, facoltativo: true }],
          [["Pompa di calore", 20, 3, null, null, null, 15], ["Caldaia", 30, 0.9, null, null, null, 15], ["Stufe elettriche", 20, 1, null, null, null, 15]], { max: 8 })] },
      { titolo: "Pavimento radiante", se: E("radiante"), campi: [N("mq_rad", "Superficie del pavimento [m²]", 250, 1, 100000, 0), N("q_su", "Calore verso l'alto [W/m²]", 50, 5, 150, 0), N("r_sopra", "Resistenza sopra i tubi [m²K/W]", 0.15, 0.05, 1, 2, { aiuto: "Massetto, rivestimento e aria della stanza. Un parquet la alza." }), N("r_sotto", "Resistenza sotto i tubi [m²K/W]", 2, 0.1, 15, 2, { aiuto: "Isolante, solaio e aria sotto: spessore in metri diviso conducibilità, strato per strato." }), N("t_stanza", "T della stanza [°C]", 20, 15, 26, 1), N("t_sotto", "T sotto il pavimento [°C]", -5, -30, 26, 1, { aiuto: "Esterno per un portico; cantina, terreno o altro alloggio negli altri casi." }), S("gia", "Il carico calcolato della stanza", [["si", "comprende già la perdita del pavimento"], ["no", "non la comprende"]], "si"), N("salto", "Salto dell'acqua [°C]", 5, 2, 15, 1), N("ore_eq", "Ore equivalenti a piena potenza", 1500, 0, 8760, 0), N("lambda", "Conducibilità dell'isolante [W/(m·K)]", 0.035, 0.015, 0.1, 3)] },
      { titolo: "Zone e portata minima", se: E("sfioro"), nota: "La portata minima è nel manuale della macchina: 20 l/min è solo un esempio.", campi: [N("portata_min", "Portata minima [l/min]", 20, 1, 10000, 0), R("zone", "Zone dell'impianto", [{ k: "nome", et: "Zona", tipo: "testo" }, { k: "lh", et: "Portata [l/h]", min: 0, max: 500000 }, { k: "aperta", et: "Sempre aperta", tipo: "scelta", voci: [["no", "no"], ["si", "sì"]] }], [["Soggiorno", 500, "no"], ["Camere", 450, "no"], ["Studio", 250, "no"], ["Bagno", 150, "si"]], { max: 30 }), N("prevalenza", "Prevalenza della pompa [m]", 5, 0.5, 60, 1), N("resa_pompa", "Rendimento della pompa [%]", 40, 5, 90, 0), N("ore_sfioro", "Ore all'anno con le zone chiuse", 1000, 0, 8760, 0)] },
      { titolo: "Aria di mare", se: E("mare"), nota: "Le distanze cambiano da un costruttore all'altro: prendile dal manuale di installazione.", campi: [N("distanza", "Distanza dal mare [m]", 300, 0, 100000, 0), N("soglia_no", "Macchina esclusa sotto [m]", null, 0, 50000, 0, { facoltativo: true }), N("soglia_att", "Protezione richiesta sotto [m]", null, 0, 50000, 0, { facoltativo: true }), S("esposizione", "Posizione", [["esposta", "prende il vento di mare"], ["riparata", "dietro un muro o un edificio"]], "esposta"), S("batteria", "Batteria esterna", [["standard", "senza trattamento"], ["trattata", "con trattamento contro la corrosione"]], "standard"), N("lavaggi", "Lavaggi all'anno", 2, 0, 52, 0)] },
    ],
    calcola: (v) => ({ saltuario: calcolaSaltuario, radiante: calcolaRadiante, sfioro: calcolaSfioro, mare: calcolaMare })[v.caso](v),
    metodo: ["Uso saltuario: una settimana tipo con temperatura esterna costante. Nei giorni vuoti la casa si raffredda fino alla temperatura tenuta; l'accensione parte in anticipo quanto basta per trovare caldo all'arrivo. Casa con aria e muri separati, come nel calcolo della ripresa.",
      "Radiante: verso il basso = (resistenza sopra · calore verso l'alto + T stanza − T sotto) / resistenza sotto. Il pavimento senza tubi perderebbe (T stanza − T sotto) / (resistenza sopra + sotto). Se il carico della stanza comprende già questa parte, si aggiunge solo la differenza.",
      "Sfioro = portata minima − portata delle zone sempre aperte. Energia della pompa = m³/h · metri / (367 · rendimento) · ore.", "Aria di mare: confronto fra la distanza e i limiti scritti nel manuale della macchina."],
    limiti: ["Radiante: conto in condizioni costanti. Il calore verso l'alto deve essere quello che serve alla stanza senza la perdita del pavimento.", "Sfioro: la portata vera di ogni zona cambia quando le altre si chiudono; una pompa a giri variabili la riduce.", "Uso saltuario: senza sole né calore interno, e con la stessa resa a ogni temperatura."],
    fonti: [["Bilancio di energia e di massa", null]],
  };

  const API = { strumenti: [contatore, solare, seconda, ritorno, casi], disponibile, potenzaDaChiedere, picchi, curvaKw, carichiCasa, costoFisso, slot, geometria, soleGiorno, collettore, bilancioSolare, dueFonti, copPareggio, tScambio, caricaLegna, casa, passo, ripresa, assenza, potenzaPer, versoIlBasso, sfioro, settimana };
  (radice.EUGENIO_PDC_STRUMENTI = radice.EUGENIO_PDC_STRUMENTI || []).push(...API.strumenti);
  if (typeof module !== "undefined" && module.exports) module.exports = API;
})(typeof self !== "undefined" ? self : globalThis);
