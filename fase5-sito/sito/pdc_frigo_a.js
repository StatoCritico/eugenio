"use strict";
// Pompe di calore › Gruppi frigo, calcoli 18–23 (regole in formule_pdc/CONTRATTO.md; formule in formule_pdc/frigo_a.md).
// Motore comune: resa del gruppo frigo ora per ora = ciclo di Carnot tarato sulla targa × fattore di carico parziale.
(function (radice) {
  const nodo = typeof require === "function" && typeof document === "undefined";
  const B = nodo ? require("./pdc_base.js") : radice.EUGENIO_PDC_BASE, { N, S, R, fmt } = nodo ? require("./pdc_pagina.js") : radice.EUGENIO_PDC_PAGINA;
  const P = nodo ? require("./psicro.js") : radice.EUGENIO_PSICRO;
  const MESI = ["gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"], fin = Number.isFinite;
  const GIORNI = [["tutti", "Tutti i giorni"], ["feriali", "Da lunedì a venerdì"]], FONTE = [["aria", "Aria"], ["torre", "Acqua di torre"]];
  const TIPI = [["inverter", "Continua (inverter, vite)"], ["gradini", "A gradini"]];
  const TARGA = { aria: 35, torre: 30, tw: 7 }, TCO_MIN = 25, CAP_TS = 0.01, CAP_TW = 0.03;
  const somma = (v) => v.reduce((a, b) => a + b, 0), lim = (x, a, b) => Math.max(a, Math.min(b, x));

  // ================================================================== motore
  // m = { kw, eer, fonte: "aria"|"torre", tipo: "inverter"|"gradini", min (0–1: minimo o primo gradino), cd, guad (resa in più al minimo), tcoMin, punti: [{ f, ts, eer }] }
  // targa: aria a 35 °C o acqua al condensatore a 30 °C, acqua fredda a 7 °C. → { eer(ts, tw), cap(ts, tw) [kW], f(phi) }
  function macchina(m) {
    const ts0 = TARGA[m.fonte] || 35, fonte = m.fonte === "torre" ? "acqua" : "aria", b = fonte === "acqua" ? B.SALTI.condAcqua : B.SALTI.condAria;
    const k = B.frigo({ eer: m.eer, tw: TARGA.tw, ts: ts0, fonte }), tsMin = (fin(m.tcoMin) ? m.tcoMin : TCO_MIN) - b, cd = fin(m.cd) ? m.cd : 0.15, guad = m.guad || 0, min = lim(fin(m.min) ? m.min : 0.25, 0.01, 1);
    const eer = (ts, tw = TARGA.tw) => k.eer(Math.max(ts, tsMin), tw);
    const cap = (ts, tw = TARGA.tw) => m.kw * lim(1 - CAP_TS * (ts - ts0) + CAP_TW * (tw - TARGA.tw), 0.5, 1.3);
    // punti di catalogo: resa letta / resa di Carnot nelle stesse condizioni, interpolata sul carico (1 a pieno carico se manca)
    let punti = (m.punti || []).map((q) => ({ f: q.f, r: q.eer / eer(q.ts) })).sort((x, y) => x.f - y.f);
    if (punti.length && punti[punti.length - 1].f < 0.99) punti.push({ f: 1, r: 1 });
    const curva = (f) => { if (f <= punti[0].f) return punti[0].r; for (let i = 1; i < punti.length; i++) if (f <= punti[i].f) return punti[i - 1].r + (punti[i].r - punti[i - 1].r) * (f - punti[i - 1].f) / Math.max(1e-9, punti[i].f - punti[i - 1].f); return punti[punti.length - 1].r; };
    function f(phi) {
      const x = lim(phi, 0, 1); if (x <= 0) return 1; let c;
      if (m.tipo === "gradini") c = gradini(x, Math.max(1, Math.round(1 / min)), cd);
      else c = B.caricoParziale(x, { phiMin: min, cd, guadagno: punti.length ? 0 : guad });
      return punti.length ? c * curva(x) : c;
    }
    return { eer, cap, f, eta: k.eta, punti };
  }
  // n gradini uguali: quelli pieni lavorano sempre, uno solo accende e spegne e perde cd·(1 − quota di marcia)
  function gradini(phi, n, cd) {
    const g = lim(phi, 0, 1) * n, pieni = Math.floor(g + 1e-9), q = Math.max(0, g - pieni); if (g <= 0 || q < 1e-9) return 1;
    return g / (pieni + q / (1 - cd * (1 - q)));
  }
  const tbuSerie = new WeakMap();
  // temperatura di smaltimento per ora: aria esterna, oppure acqua di torre = bulbo umido + avvicinamento
  function sorgente(serie, fonte, avv, q) {
    if (fonte !== "torre") return serie.t;
    const n = serie.t.length; let c = tbuSerie.get(serie.t); if (!c) { c = new Float32Array(n).fill(NaN); tbuSerie.set(serie.t, c); }
    const o = new Float32Array(n); for (let i = 0; i < n; i++) { if (q && !(q[i] > 0)) continue; if (!fin(c[i])) c[i] = B.bulboUmido(serie.t[i], fin(serie.ur[i]) ? serie.ur[i] : 50, serie.p); o[i] = c[i] + avv; } return o;
  }
  // o = { q [kW per ora], ts, mac, tw, aux [kW con macchina accesa], mese } → totali della serie
  function simula(o) {
    const n = o.q.length, mesiQ = new Array(12).fill(0), mesiE = new Array(12).fill(0), classi = Array.from({ length: 10 }, () => ({ ore: 0, q: 0, e: 0 })), min = o.min || 0;
    let freddo = 0, kwh = 0, aux = 0, ore = 0, scoperto = 0, oreSc = 0, oreMin = 0;
    for (let i = 0; i < n; i++) {
      const q = o.q[i], ts = o.ts[i]; if (!(q > 0) || !fin(ts)) continue;
      const cap = o.mac.cap(ts, o.tw), d = Math.min(q, cap), phi = d / cap, e = d / (o.mac.eer(ts, o.tw) * o.mac.f(phi)), k = o.mese[i] - 1, c = classi[Math.min(9, Math.floor(phi * 10))];
      freddo += d; kwh += e; aux += o.aux || 0; ore++; mesiQ[k] += d; mesiE[k] += e + (o.aux || 0); c.ore++; c.q += d; c.e += e; if (phi < min) oreMin++; if (q > cap * 1.0001) { oreSc++; scoperto += q - cap; }
    }
    return { freddo, kwh, aux, ore, scoperto, oreSc, oreMin, mesiQ, mesiE, classi };
  }

  // ------------------------------------------------------------------ campi ripetuti
  const campiCarico = (o = {}) => ({ titolo: "Carico di freddo", nota: o.nota || "Il carico cresce in linea retta fra la temperatura senza raffrescamento e quella di progetto. La parte sempre presente (server, macchinari) vale giorno e notte.", campi: [
    N("picco", "Potenza di punta [kW]", o.picco || 400, 1, 50000, 0), N("t_progetto", "T esterna di punta [°C]", 34, 20, 45, 1), N("t_zero", "Sotto questa T non serve freddo [°C]", 18, 5, 30, 1), N("fisso", "Parte sempre presente [kW]", o.fisso || 0, 0, 50000, 0),
    N("ora_da", "Acceso dalle ore", 6, 0, 23, 0), N("ora_a", "Alle ore (24 = mezzanotte)", 22, 1, 24, 0), S("giorni", "Giorni", GIORNI, "tutti")] });
  const erroreCarico = (v) => (v.t_progetto < v.t_zero + 2 ? "La temperatura di punta deve superare di almeno 2 °C quella sotto cui non serve freddo." : v.fisso > v.picco ? "La parte sempre presente non può superare la potenza di punta." : null);
  const caricoDi = (v, t, ore) => B.carico(t, ore, { picco: v.picco, tProgetto: v.t_progetto, tZero: v.t_zero, base: v.fisso, oraDa: v.ora_da, oraA: v.ora_a, giorni: v.giorni });
  const PREZZO = N("prezzo", "Prezzo dell'elettricità [€/kWh]", null, 0.01, 2, 3, { facoltativo: true, aiuto: "Dalla tua bolletta. Vuoto = solo energia." });
  const AVV = (se) => N("avv", "Acqua di torre sopra il bulbo umido [K]", 4, 1, 15, 1, { se });
  const MET = {
    resa: "Resa a pieno carico: EER = η · Tev / (Tco − Tev), in kelvin. Tev sta 4 K sotto l'acqua fredda; Tco sta 12 K sopra l'aria, oppure 5 K sopra l'acqua di torre. η si ricava dalla targa (aria 35 °C o acqua 30 °C, acqua fredda 7 °C) e resta costante. La condensazione non scende sotto 25 °C.",
    parz: "Carico parziale: a gradini, un solo compressore accende e spegne e perde una quota della sua resa (campo «Perdita»); con regolazione continua la resa sale in linea retta dal pieno carico al minimo, poi sotto il minimo la macchina accende e spegne.",
    cap: "Potenza disponibile: −1 % per ogni grado in più di aria (o di acqua di torre), +3 % per ogni grado in più di acqua fredda. Sono ipotesi di EuGEnio: il costruttore dà i valori veri.",
  };
  const FISICA = [["Ciclo di Carnot e bilancio di energia", null], ["Equazioni dell'aria umida: ASHRAE Handbook Fundamentals 2017, cap. 1", null]];
  const avvisoSerie = (v, x) => { const c = B.quantile(x.serieReale.t, 0.996); return Math.abs(c - v.t_progetto) > 3 ? [{ testo: `A ${x.comune} l'aria supera ${fmt(c, 1)} °C per circa 35 ore l'anno; tu hai scritto ${fmt(v.t_progetto, 1)} °C come temperatura di punta: controlla che sia giusta.` }] : []; };

  // ================================================================== 18. consumo ora per ora
  const consumo = {
    n: 18, id: "consumo", titolo: "Consumo annuo ora per ora", clima: true,
    domanda: "Quanta elettricità consuma in un anno il gruppo frigo, e quanto cambia la risposta se usi la resa di targa, quella stagionale o il conto ora per ora.",
    gruppi: [
      campiCarico(),
      { titolo: "Gruppo frigo", campi: [N("kw", "Potenza di targa [kW]", 450, 1, 50000, 0), N("eer", "EER di targa", 3.1, 1.2, 9, 2, { aiuto: "Con aria a 35 °C o acqua a 30 °C, acqua fredda a 7 °C." }), N("seer", "Resa stagionale di catalogo (SEER)", 4.5, 1.5, 14, 2, { facoltativo: true }), S("fonte", "Smaltisce il calore in", FONTE, "aria"), AVV((v) => v.fonte === "torre"),
        N("tw", "Acqua fredda prodotta [°C]", 7, 3, 20, 1), N("aux", "Pompe e altri ausiliari non compresi nell'EER [kW]", 8, 0, 2000, 1, { aiuto: "Assorbiti quando il gruppo lavora. Con la torre aggiungi i suoi ventilatori e le sue pompe." })] },
      { titolo: "Carico parziale", campi: [S("tipo", "Come si regola", TIPI, "gradini"), N("minimo", "Minimo o primo gradino [% della potenza]", 25, 5, 100, 0), N("perdita", "Perdita per accendi e spegni [%]", 15, 0, 40, 0), N("guadagno", "Resa in più al minimo [%]", 15, 0, 60, 0, { se: (v) => v.tipo === "inverter" && !v.punti.length, aiuto: "Ipotesi: gli scambiatori sono più grandi del necessario a carico ridotto." }),
        R("punti", "Punti a carico ridotto della scheda tecnica (facoltativi)", [{ k: "f", et: "Carico [%]", tipo: "num", min: 5, max: 100, dec: 0 }, { k: "ts", et: "T aria o acqua al condensatore [°C]", tipo: "num", min: 5, max: 45, dec: 1 }, { k: "eer", et: "EER", tipo: "num", min: 1, max: 20, dec: 2 }], [], { max: 6, aiuto: "Se li hai, sostituiscono l'ipotesi sulla resa a carico ridotto." })] },
      { titolo: "Costo", campi: [PREZZO] },
    ],
    calcola(v, x) {
      const er = erroreCarico(v); if (er) return { errore: er };
      const mac = macchina({ kw: v.kw, eer: v.eer, fonte: v.fonte, tipo: v.tipo, min: v.minimo / 100, cd: v.perdita / 100, guad: v.guadagno / 100, punti: v.punti.map((q) => ({ f: q.f / 100, ts: q.ts, eer: q.eer })) });
      const q = caricoDi(v, x.serie.t, x.ore), r = simula({ q, ts: sorgente(x.serie, v.fonte, v.avv, q), mac, tw: v.tw, aux: v.aux, mese: x.ore.mese, min: v.minimo / 100 }), a = x.anni;
      if (!(r.freddo > 0)) return { errore: "In questo comune, con questi dati, non serve mai freddo." };
      const Q = r.freddo / a, E = r.kwh / a, A = r.aux / a, targa = Q / v.eer, seer = fin(v.seer) ? Q / v.seer : null, media = Q / E, righe = [["Resa stagionale di catalogo", v.seer, seer], ["Calcolo ora per ora", media, E], [media >= v.eer ? "Resa di targa, prudente" : "Resa di targa", v.eer, targa]].filter((y) => y[2] !== null);
      const strani = mac.punti.filter((y) => y.r < 0.4 || y.r > 1.8), sotto = media < v.eer * 0.98, vicino = v.fonte === "aria" && media > v.eer * 1.1, estremi = righe.map((y) => y[2]);
      return {
        frase: `A ${x.comune} il gruppo produce ${fmt(Q / 1000)} MWh di freddo l'anno e consuma circa ${fmt((E + A) / 1000, 1)} MWh elettrici, ausiliari compresi: resa media della macchina ${fmt(media, 2)}, di tutta la centrale ${fmt(Q / (E + A), 2)}.`,
        cifre: [{ v: (E + A) / 1000, dec: 1, u: "MWh/anno", et: "elettricità con gli ausiliari", nota: fin(v.prezzo) ? `circa ${fmt((E + A) * v.prezzo)} € l'anno` : "" }, { v: media, dec: 2, et: "EER medio della macchina", nota: `targa ${fmt(v.eer, 2)}` }, { v: Q / (E + A), dec: 2, et: "EER medio della centrale", nota: "pompe e ausiliari compresi" },
          { v: r.ore / a, u: "ore/anno", et: "di funzionamento" }, { v: r.oreMin / a, u: "ore/anno", et: "sotto il minimo", nota: "la macchina accende e spegne" }, { v: r.oreSc / a, dec: 0, u: "ore/anno", et: "con potenza insufficiente" }],
        avvisi: [...(r.oreSc / a > 20 ? [{ testo: `Per ${fmt(r.oreSc / a)} ore l'anno il gruppo non copre il carico: mancano ${fmt(r.scoperto / a)} kWh di freddo.`, grave: true }] : []), ...(strani.length ? [{ testo: "Un punto della scheda tecnica è molto lontano dalla resa attesa: controlla temperatura, carico e che l'EER comprenda le stesse voci.", grave: true }] : []),
          ...(vicino ? [{ testo: `Le tre letture vanno da ${fmt(Math.min(...estremi) / 1000)} a ${fmt(Math.max(...estremi) / 1000)} MWh l'anno. Batterie sporche, aria calda riaspirata e avviamenti frequenti avvicinano la resa vera a quella di targa: per un bilancio prudente usa quella.` }] : []),
          ...(sotto ? [{ testo: `Qui la macchina rende meno della targa (${fmt(media, 2)} contro ${fmt(v.eer, 2)}), per il caldo, l'acqua più fredda o gli accendi e spegni: la lettura prudente è il conto ora per ora, non la targa.` }] : []),
          ...(!v.punti.length ? [{ testo: "Senza i punti a carico ridotto della scheda tecnica la resa a carico parziale è un'ipotesi: chiedili al costruttore." }] : []), ...avvisoSerie(v, x)],
        grafici: [{ titolo: "Elettricità mese per mese, ausiliari compresi", tipo: "barre", x: MESI, serie: [{ nome: "elettricità", y: r.mesiE.map((y) => y / a / 1000), colore: 2 }], assey: "MWh/mese" },
          { titolo: "Quante ore a ogni carico", tipo: "barre", x: r.classi.map((_, i) => `${i * 10}–${i * 10 + 10}`), serie: [{ nome: "ore all'anno", y: r.classi.map((y) => y.ore / a) }], assex: "carico [% della potenza disponibile]", assey: "ore/anno" }],
        tabelle: [{ titolo: "Tre letture della resa (sola macchina, senza ausiliari)", testa: ["Come si calcola", "Resa", "MWh elettrici l'anno", ...(fin(v.prezzo) ? ["€ l'anno"] : []), "Differenza dal conto orario [%]"], dec: [null, 2, 1, ...(fin(v.prezzo) ? [0] : []), 0], righe: righe.map((y) => [y[0], y[1], y[2] / 1000, ...(fin(v.prezzo) ? [y[2] * v.prezzo] : []), 100 * (y[2] / E - 1)]) },
          { titolo: "Resa per carico", testa: ["Carico [%]", "Ore l'anno", "Freddo [MWh]", "EER medio"], dec: [null, 0, 1, 2], righe: r.classi.map((y, i) => [`${i * 10}–${i * 10 + 10}`, y.ore / a, y.q / a / 1000, y.e > 0 ? y.q / y.e : null]) }],
      };
    },
    metodo: ["Per ogni ora si calcolano il carico, la potenza che la macchina può dare e la sua resa; poi si sommano i kWh. La resa media è freddo totale diviso elettricità totale, mai la media delle rese orarie.", MET.resa, MET.parz, MET.cap, "Con i punti della scheda tecnica: ogni EER letto è diviso per quello calcolato alla stessa temperatura; il rapporto è interpolato sul carico."],
    limiti: ["Il calcolo orario descrive una macchina pulita e ben regolata. La resa stagionale di catalogo vale per un clima e un profilo di carico convenzionali, non per i tuoi.", "Con un solo punto di targa la resa a carico ridotto non si può ricavare: è un'ipotesi dichiarata."],
    fonti: FISICA,
  };

  // ================================================================== 19. acqua refrigerata più alta
  // Batteria fredda a portata d'aria costante: lo stato d'uscita sta fra ingresso e superficie satura a ts (fattore di bypass bf);
  // la superficie sta K·Q sopra l'acqua in ingresso con la valvola tutta aperta. o = { t1, x1, t2, x2, wIn, wOut, m [kg/s], p }
  function tarata(o) {
    const s = P.adpRetta(o.t1, o.x1, o.t2, o.x2, o.p); if (!s) return null;
    const Q = o.m * (P.entalpia(o.t1, o.x1) - P.entalpia(o.t2, o.x2)), bf = (o.t2 - s.t) / (o.t1 - s.t);
    if (!(Q > 0) || !(s.t > o.wIn) || !(bf > 0 && bf < 1)) return null;
    return { ts: s.t, bf, Q, K: (s.t - o.wIn) / Q, Kw: (o.wOut - o.wIn) / 2 / Q, m: o.m, p: o.p };   // Kw: parte dovuta all'acqua che si scalda
  }
  // aria t, x → acqua più calda che basta [°C], potenza [kW], se serve togliere umidità; null se non serve raffreddare
  function acquaMassima(c, t, x, tMax, xMax) {
    const umido = x > xMax, caldo = t > tMax; if (!umido && !caldo) return null;
    let ts = Infinity; if (umido) ts = P.tRugiada(Math.max(2e-4, (xMax - c.bf * x) / (1 - c.bf)), c.p); if (caldo) ts = Math.min(ts, (tMax - c.bf * t) / (1 - c.bf));
    const xs = P.xSat(ts, c.p), to = Math.min(t, ts + c.bf * (t - ts)), xo = x > xs ? xs + c.bf * (x - xs) : x, Q = Math.max(0, c.m * (P.entalpia(t, x) - P.entalpia(to, xo)));
    return { tw: ts - c.K * Q, Q, ts, to, xo, umido };
  }
  // quota della portata d'acqua nominale che serve con acqua a tw (1 = valvola tutta aperta); lato acqua a resistenza costante
  const quotaAcqua = (c, r, tw) => { const d = (r.ts - tw) / r.Q - (c.K - c.Kw); return d > 0 ? lim(c.Kw / d, 0.1, 1) : 1; };
  const regolaAria = (te) => (te <= 25 ? 10 : te >= 30 ? 7 : 10 - 3 * (te - 25) / 5);
  const acqua = {
    n: 19, id: "acqua", titolo: "Acqua refrigerata più alta", clima: true,
    domanda: "Di quanti gradi puoi alzare l'acqua refrigerata senza perdere la deumidificazione, e quanta elettricità risparmi in un anno.",
    gruppi: [
      { titolo: "Aria da trattare", campi: [N("portata", "Portata d'aria [m³/h]", 20000, 100, 1000000, 0), N("esterna", "Aria esterna [%]", 100, 5, 100, 0), N("ta", "T ambiente d'estate [°C]", 25, 18, 32, 1), N("ura", "Umidità massima in ambiente [%]", 55, 30, 75, 0), N("vapore", "Vapore prodotto in ambiente [kg/h]", 15, 0, 5000, 1, { aiuto: "Circa 0,05–0,1 kg/h per persona seduta." }), N("t_max", "T massima dell'aria dopo la batteria [°C]", 16, 10, 24, 1, { aiuto: "Quella che basta per togliere il calore dai locali." }), N("ora_da", "Acceso dalle ore", 0, 0, 23, 0), N("ora_a", "Alle ore (24 = mezzanotte)", 24, 1, 24, 0), S("giorni", "Giorni", GIORNI, "tutti")] },
      { titolo: "Batteria fredda, dati di progetto", nota: "Servono per capire quanto è grande la batteria: prendili dalla sua scheda.", campi: [N("b_t1", "Aria in ingresso [°C]", 33, 20, 45, 1), N("b_ur1", "Umidità in ingresso [%]", 50, 15, 90, 0), N("b_t2", "Aria in uscita [°C]", 13, 7, 22, 1), N("b_ur2", "Umidità in uscita [%]", 95, 60, 99, 0), N("b_w1", "Acqua in ingresso [°C]", 7, 3, 14, 1), N("b_w2", "Acqua in uscita [°C]", 12, 5, 22, 1)] },
      { titolo: "Gruppo frigo e pompe", campi: [N("eer", "EER di targa", 3.1, 1.2, 9, 2), S("fonte", "Smaltisce il calore in", FONTE, "aria"), AVV((v) => v.fonte === "torre"), N("tw0", "Acqua fredda oggi [°C]", 7, 4, 14, 1), N("tw_max", "Acqua più calda ammessa [°C]", 13, 6, 18, 1, { aiuto: "Dal limite del gruppo frigo e degli altri terminali sullo stesso circuito." }), N("altro", "Altro freddo sullo stesso circuito [kW]", 0, 0, 20000, 0), N("pompa", "Pompe del circuito freddo [kW]", 5, 0, 2000, 1), S("pompe", "Portata delle pompe", [["variabile", "Variabile (valvole a due vie)"], ["fissa", "Fissa"]], "variabile"), PREZZO] },
    ],
    calcola(v, x) {
      const { t, ur, p } = x.serie, n = t.length, a = x.anni, x1 = P.xDaUR(v.b_t1, v.b_ur1, p), x2 = P.xDaUR(v.b_t2, v.b_ur2, p), xa = P.xDaUR(v.ta, v.ura, p);
      if (v.b_t2 >= v.b_t1 - 1 || v.b_w2 <= v.b_w1 || v.b_w2 >= v.b_t1 || v.b_w1 >= v.b_t2) return { errore: "Controlla i dati della batteria: l'aria deve raffreddarsi, l'acqua scaldarsi e restare più fredda dell'aria." };
      if (v.tw_max <= v.tw0) return { errore: "L'acqua più calda ammessa deve superare quella di oggi." };
      if (!(x1 > x2)) return { errore: "Con questi dati la batteria non toglie umidità: abbassa la temperatura di uscita o alza l'umidità in ingresso." };
      const m = v.portata / 3600 / P.volume(v.b_t2, x2, p), xMax = xa - v.vapore / 3600 / m, c = tarata({ t1: v.b_t1, x1, t2: v.b_t2, x2, wIn: v.b_w1, wOut: v.b_w2, m, p });
      if (!c) return { errore: "I dati della batteria non tornano fra loro: con quell'acqua l'aria non può uscire così. Controlla temperatura e umidità in uscita." };
      if (!(xMax > 0.003)) return { errore: "Troppo vapore per questa portata d'aria: aumenta la portata o accetta un'umidità ambiente più alta." };
      const k = macchina({ kw: 1, eer: v.eer, fonte: v.fonte }), qe = v.esterna / 100, fissi = [1, 2, 3, 4, 5].map((d) => v.tw0 + d).filter((w) => w <= v.tw_max + 1e-9);
      const strat = [{ nome: `Oggi, fissa a ${fmt(v.tw0, 1)} °C` }, ...fissi.map((w) => ({ nome: `Fissa a ${fmt(w, 1)} °C`, w })), { nome: "Secondo la T esterna", regola: true }, { nome: "Ora per ora", orario: true }].map((y) => ({ ...y, kwh: 0, pompa: 0, no: 0 }));
      const cl = [0, 4, 6, 8, 10, 12, 14, 16, 18, 40].map((g) => g / 1000), perX = cl.slice(1).map(() => []), perT = [18, 20, 22, 24, 26, 28, 30, 32, 34].map(() => []), ts = sorgente(x.serie, v.fonte, v.avv); let ore = 0, oreU = 0, freddo = 0, serve = 0, gradi = 0;
      for (let i = 0; i < n; i++) {
        const h = x.ore.ora[i]; if (v.giorni === "feriali" && x.ore.dow[i] > 4) continue; if (v.ora_da < v.ora_a ? h < v.ora_da || h >= v.ora_a : v.ora_da > v.ora_a && h < v.ora_da && h >= v.ora_a) continue;
        if (!fin(t[i]) || !(ur[i] >= 0)) continue; const xe = P.xDaUR(t[i], ur[i], p), r = acquaMassima(c, qe * t[i] + (1 - qe) * v.ta, qe * xe + (1 - qe) * xa, v.t_max, xMax); if (!r || !(r.Q > 0)) continue;
        const q = r.Q + v.altro, cima = lim(r.tw, v.tw0, v.tw_max), pompa = (w) => v.pompa * (v.pompe === "fissa" ? 1 : Math.max(0.2, quotaAcqua(c, r, w) ** 2));
        // vicino al limite l'acqua da far girare cresce molto: si sceglie il punto con meno elettricità fra oggi e il limite
        let twh = v.tw0, wMin = Infinity; for (let j = 0; j <= 8; j++) { const w = v.tw0 + (cima - v.tw0) * j / 8, e = q / k.eer(ts[i], w) + pompa(w); if (e < wMin) { wMin = e; twh = w; } if (cima <= v.tw0) break; }
        ore++; freddo += q; gradi += (twh - v.tw0); if (r.umido) oreU++; if (r.tw < v.tw0 + 0.5) serve++;
        const ix = Math.max(0, cl.findIndex((g) => xe < g) - 1); perX[ix].push(r.tw); perT[lim(Math.floor((t[i] - 17) / 2), 0, 8)].push(r.tw);
        for (const y of strat) { const w = y.orario ? twh : y.regola ? lim(regolaAria(t[i]), v.tw0, v.tw_max) : y.w || v.tw0; y.kwh += q / k.eer(ts[i], w); y.pompa += pompa(w); if (w > Math.max(r.tw, v.tw0) + 0.05) y.no++; }
      }
      if (!ore) return { errore: "In questo comune, con questi dati, la batteria fredda non lavora mai." };
      const tot = (y) => (y.kwh + y.pompa) / a, o0 = strat[0], oo = strat[strat.length - 1], rr = strat[strat.length - 2], R0 = tot(o0), ris = R0 - tot(oo), eur = fin(v.prezzo), q5 = (z, d) => (z.length ? lim(B.quantile(z, d), -5, 30) : null);
      const sicuri = strat.slice(1, -2).filter((y) => y.no / ore <= 0.02), best = sicuri.length ? sicuri.reduce((b, y) => (tot(y) < tot(b) ? y : b)) : null, insuff = [...perX.flat()].filter((w) => w < v.tw0 - 0.5).length, regx = perX.map((z, i) => [i ? `${fmt(cl[i] * 1000)}–${fmt(cl[i + 1] * 1000)}` : `sotto ${fmt(cl[1] * 1000)}`, z]).filter((y) => y[1].length / a >= 1), regt = perT.map((z, i) => [i ? (i === 8 ? "oltre 33" : `${17 + 2 * i}–${19 + 2 * i}`) : "sotto 19", z]).filter((y) => y[1].length / a >= 1);
      regx[regx.length - 1][0] = regx[regx.length - 1][0].replace("18–40", "oltre 18");
      return {
        frase: ris > 0.5 ? `A ${x.comune} l'acqua può stare in media ${fmt(gradi / ore, 1)} °C più calda di oggi e il risparmio arriva a ${fmt(ris / 1000, 1)} MWh elettrici l'anno (${fmt(100 * ris / R0)} %), pompe comprese. ${best && tot(best) >= R0 ? "Un valore fisso più alto invece non conviene: l'acqua in più da pompare costa più di quanto risparmia il gruppo." : best ? `Anche con un valore fisso di ${fmt(best.w, 1)} °C si deumidifica abbastanza per almeno il 98 % delle ore e si risparmiano ${fmt((R0 - tot(best)) / 1000, 1)} MWh.` : "Un valore fisso più alto non basta a deumidificare: serve una regolazione che segua l'umidità dell'aria."}` : `A ${x.comune}, con questa batteria, alzare l'acqua non fa risparmiare: per deumidificare serve quasi sempre l'acqua di oggi.`,
        cifre: [{ v: ris / 1000, dec: 1, u: "MWh/anno", et: "risparmio massimo, pompe comprese", nota: eur ? `circa ${fmt(ris * v.prezzo)} € l'anno` : "" }, { v: 100 * ris / R0, dec: 0, u: "%", et: "dell'elettricità di oggi" }, { v: gradi / ore, dec: 1, u: "°C", et: "aumento medio dell'acqua" }, { v: ore / a, u: "ore/anno", et: "di batteria fredda", nota: `${fmt(oreU / a)} per togliere umidità` }, { v: serve / a, u: "ore/anno", et: `in cui serve davvero l'acqua a ${fmt(v.tw0, 1)} °C` }, { v: xMax * 1000, dec: 1, u: "g/kg", et: "umidità massima dell'aria immessa" }],
        avvisi: [...(insuff / ore > 0.01 ? [{ testo: `Per ${fmt(insuff / a)} ore l'anno non basta nemmeno l'acqua di oggi: in quelle ore l'umidità in ambiente supera il limite scritto.`, grave: true }] : []), ...(rr.no / ore > 0.02 ? [{ testo: `Regolare l'acqua solo sulla temperatura esterna non va bene qui: per ${fmt(rr.no / a)} ore l'anno non deumidifica abbastanza. Con aria fresca e umida serve ancora acqua fredda.`, grave: true }] : []), ...(v.altro > 0 ? [{ testo: "Gli altri terminali sullo stesso circuito non sono controllati uno per uno: verifica che bastino con l'acqua più calda." }] : []), { testo: "La sonda di regolazione giusta è l'umidità assoluta (o la rugiada) dell'aria esterna o di ripresa, non la sola temperatura." }],
        grafici: [{ titolo: "Acqua più calda che basta, secondo l'umidità dell'aria esterna", tipo: "linee", x: regx.map((y) => y[0]), zero: false, serie: [{ nome: "basta nel 95 % delle ore", y: regx.map((y) => Math.min(v.tw_max, q5(y[1], 0.05))), colore: 2 }, { nome: "a metà delle ore", y: regx.map((y) => Math.min(v.tw_max, q5(y[1], 0.5))), colore: 5, tratto: "6 4" }, { nome: "oggi", y: regx.map(() => v.tw0), colore: 6, tratto: "2 3" }], assex: "umidità dell'aria esterna [g/kg]", assey: "acqua [°C]", decy: 1 }],
        tabelle: [{ titolo: "Modi di regolare l'acqua", testa: ["Regolazione", "Gruppo frigo [MWh/anno]", "Pompe [MWh/anno]", "Risparmio [MWh/anno]", ...(eur ? ["Risparmio [€/anno]"] : []), "Ore l'anno insufficienti"], dec: [null, 1, 1, 1, ...(eur ? [0] : []), 0], righe: strat.map((y) => [y.nome, y.kwh / a / 1000, y.pompa / a / 1000, (R0 - tot(y)) / 1000, ...(eur ? [(R0 - tot(y)) * v.prezzo] : []), y.no / a]), nota: "Secondo la T esterna: 10 °C fino a 25 °C, poi in discesa fino a 7 °C oltre 30 °C. Ora per ora: la temperatura con meno elettricità fra quelle che deumidificano abbastanza. Ore insufficienti: quelle in cui l'aria resta troppo umida o calda, in più rispetto a oggi." },
          { titolo: "Secondo l'umidità dell'aria esterna", testa: ["Umidità [g/kg]", "Ore l'anno", "Acqua che basta nel 95 % delle ore [°C]", "Acqua che basta a metà delle ore [°C]"], dec: [null, 0, 1, 1], righe: regx.map((y) => [y[0], y[1].length / a, q5(y[1], 0.05), q5(y[1], 0.5)]), nota: `Valori teorici della batteria; nel conto l'acqua resta fra ${fmt(v.tw0, 1)} e ${fmt(v.tw_max, 1)} °C.` },
          { titolo: "Secondo la temperatura esterna", testa: ["T esterna [°C]", "Ore l'anno", "Acqua che basta nel 95 % delle ore [°C]", "Acqua che basta a metà delle ore [°C]"], dec: [null, 0, 1, 1], righe: regt.map((y) => [y[0], y[1].length / a, q5(y[1], 0.05), q5(y[1], 0.5)]) }],
      };
    },
    metodo: ["Dai dati di progetto si ricavano il fattore di bypass della batteria (quanta aria passa senza toccare la superficie) e la differenza fra superficie e acqua per ogni kW.",
      "Per ogni ora si cerca la superficie più calda che porta l'aria sotto l'umidità e la temperatura volute. Umidità massima dell'aria immessa = umidità ambiente − vapore interno / portata d'aria. L'acqua può stare sotto la superficie di K · potenza, con la valvola tutta aperta.", MET.resa,
      "Il risparmio confronta la stessa potenza fredda con due temperature dell'acqua. Con pompe a portata variabile l'acqua più calda chiede più portata: la potenza delle pompe segue il quadrato della portata, mai sotto il 20 %. «Ora per ora» sceglie, fra l'acqua di oggi e il limite, la temperatura con meno elettricità in tutto."],
    limiti: ["Il gruppo frigo è considerato a pieno carico: il carico parziale pesa quasi allo stesso modo sulle due temperature.", "La portata d'aria è costante. Con batteria sporca o poca acqua il margine vero è più piccolo.", "Ogni grado in più vale circa il 3–5 % di elettricità del gruppo: rese molto più alte dipendono da altre cause, non dalla sola acqua."],
    fonti: [["Bilancio di energia e di massa, ciclo di Carnot", null], ["Equazioni dell'aria umida: ASHRAE Handbook Fundamentals 2017, cap. 1", null]],
  };

  // ================================================================== 20. sequenza e riserva
  // macchine = [{ nome, mac (da macchina()), aux, fonte }]; ts = { aria, torre }. Consumo della combinazione (bit accesi) per un carico q:
  // pari carico, oppure tutte piene tranne una che modula. → { w [kW], modo: 0 pari, j + 1 = modula la macchina j } o null se non basta
  function combinazione(bit, q, caps, eers, M, soloPari) {
    let C = 0, aux = 0; for (let j = 0; j < M.length; j++) if (bit >> j & 1) { C += caps[j]; aux += M[j].aux; }
    if (!(C > 0) || q > C * 1.000001) return null;
    let w = aux, modo = 0; const phi = Math.min(1, q / C); for (let j = 0; j < M.length; j++) if (bit >> j & 1) w += phi * caps[j] / (eers[j] * M[j].mac.f(phi));
    if (!soloPari && bit & (bit - 1)) { let pieno = aux; for (let j = 0; j < M.length; j++) if (bit >> j & 1) pieno += caps[j] / eers[j];
      for (let j = 0; j < M.length; j++) if (bit >> j & 1) { const d = q - (C - caps[j]); if (!(d > 0)) continue; const f = d / caps[j], y = pieno - caps[j] / eers[j] + d / (eers[j] * M[j].mac.f(f)); if (y < w - 1e-9) { w = y; modo = j + 1; } } }
    return { w, modo };
  }
  const accese = (b) => { let c = 0; while (b) { c += b & 1; b >>= 1; } return c; };
  // per ora: q, ts aria e torre; passo di griglia 1 K × 1 % del massimo. isteresi = risparmio minimo per cambiare combinazione (0–1)
  function sequenza(M, q, tsA, tsT, tw, isteresi) {
    const n = q.length, nc = 1 << M.length, tutte = nc - 1, celle = new Map(), chiave = new Int32Array(n).fill(-1); let qm = 0; for (let i = 0; i < n; i++) if (q[i] > qm) qm = q[i];
    for (let i = 0; i < n; i++) { if (!(q[i] > 0) || !fin(tsA[i])) continue; const k = (Math.round(tsA[i]) + 60) * 201 + Math.min(200, Math.floor(q[i] / qm * 200)); chiave[i] = k; let c = celle.get(k); if (!c) celle.set(k, c = { n: 0, q: 0, a: 0, t: 0 }); c.n++; c.q += q[i]; c.a += tsA[i]; c.t += tsT ? tsT[i] : 0; }
    for (const c of celle.values()) {
      c.q /= c.n; c.a /= c.n; c.t /= c.n; const caps = M.map((y) => y.mac.cap(y.fonte === "torre" ? c.t : c.a, tw)), eers = M.map((y) => y.mac.eer(y.fonte === "torre" ? c.t : c.a, tw));
      c.caps = caps; c.w = new Float64Array(nc).fill(Infinity); c.modo = new Uint8Array(nc); c.best = -1; const Q = Math.min(c.q, somma(caps)); c.Q = Q;
      for (let b = 1; b < nc; b++) { const r = combinazione(b, Q, caps, eers, M); if (!r) continue; c.w[b] = r.w; c.modo[b] = r.modo; if (c.best < 0 || r.w < c.w[c.best] - 1e-9) c.best = b; }
      c.tutte = combinazione(tutte, Q, caps, eers, M, true).w; let b = 0, C = 0; for (let j = 0; j < M.length && C < Q - 1e-6 * Q; j++) { b |= 1 << j; C += caps[j]; } c.ordine = b; c.wOrd = combinazione(b, Q, caps, eers, M, true).w;
    }
    const es = () => ({ kwh: 0, avv: 0, ore: new Array(M.length).fill(0), prima: 0 }), E = { migliore: es(), ordine: es(), tutte: es() }, conta = Array.from({ length: 10 }, () => new Map()), classi = Array.from({ length: 10 }, () => ({ ore: 0, q: 0, e: 0 })); let freddo = 0;
    const segna = (e, b, w) => { e.kwh += w; e.avv += accese(b & ~e.prima); e.prima = b; for (let j = 0; j < M.length; j++) if (b >> j & 1) e.ore[j]++; };
    for (let i = 0; i < n; i++) {
      if (chiave[i] < 0) { E.migliore.prima = E.ordine.prima = E.tutte.prima = 0; continue; } const c = celle.get(chiave[i]), s = Math.min(q[i], c.Q * 1.01) / c.Q, ora = E.migliore.prima; freddo += c.Q * s;
      const b = ora && c.w[ora] <= c.w[c.best] * (1 + isteresi) ? ora : c.best, k = Math.min(9, Math.floor(q[i] / qm * 10)), id = b * 8 + c.modo[b]; segna(E.migliore, b, c.w[b] * s); segna(E.ordine, c.ordine, c.wOrd * s); segna(E.tutte, tutte, c.tutte * s); conta[k].set(id, (conta[k].get(id) || 0) + 1); classi[k].ore++; classi[k].q += c.Q * s; classi[k].e += c.w[b] * s;
    }
    return { ...E, freddo, qm, conta, classi };
  }
  // riserva: con la macchina j ferma (−1 = nessuna) → ore scoperte, kWh e kW mancanti, sul carico intero e sulla quota critica
  function riserva(M, q, tsA, tsT, tw, critico) {
    return [-1, ...M.keys()].map((j) => {
      const r = { j, ore: 0, kwh: 0, kw: 0, oreC: 0, kwC: 0, quando: -1 };
      for (let i = 0; i < q.length; i++) { if (!(q[i] > 0) || !fin(tsA[i])) continue; let C = 0; for (let k = 0; k < M.length; k++) if (k !== j) C += M[k].mac.cap(M[k].fonte === "torre" ? tsT[i] : tsA[i], tw); const d = q[i] - C, c = q[i] * critico - C; if (d > 1e-6 * q[i]) { r.ore++; r.kwh += d; if (d > r.kw) { r.kw = d; r.quando = i; } } if (c > 1e-6 * q[i]) { r.oreC++; r.kwC = Math.max(r.kwC, c); } }
      return r;
    });
  }
  const numeri = (b, n) => Array.from({ length: n }, (_, j) => j).filter((j) => b >> j & 1).map((j) => j + 1);
  const seq = {
    n: 20, id: "sequenza", titolo: "Quali macchine accendere, e la riserva", clima: true,
    domanda: "Con più gruppi frigo, quali conviene accendere a ogni carico contando anche pompe e ventilatori, e che cosa resta scoperto se uno si ferma.",
    gruppi: [
      campiCarico({ picco: 1200, fisso: 150 }),
      { titolo: "Macchine", campi: [R("macchine", "Gruppi frigo, nell'ordine in cui li accendi oggi", [{ k: "nome", et: "Nome", tipo: "testo" }, { k: "kw", et: "Potenza di targa [kW]", tipo: "num", min: 1, max: 50000, dec: 0 }, { k: "eer", et: "EER di targa", tipo: "num", min: 1.2, max: 9, dec: 2 }, { k: "tipo", et: "Regolazione", tipo: "scelta", voci: [["gradini", "A gradini"], ["inverter", "Continua"]] }, { k: "minimo", et: "Minimo o primo gradino [%]", tipo: "num", min: 5, max: 100, dec: 0 }, { k: "fonte", et: "Smaltisce in", tipo: "scelta", voci: [["aria", "Aria"], ["torre", "Torre"]] }, { k: "aux", et: "Pompe e ventilatori suoi [kW]", tipo: "num", min: 0, max: 1000, dec: 1 }],
        [["Gruppo A", 600, 2.9, "gradini", 25, "aria", 9], ["Gruppo B", 600, 2.9, "gradini", 25, "aria", 9], ["Gruppo C", 400, 3.3, "inverter", 20, "aria", 6]], { max: 6, aiuto: "Conta solo ciò che si accende insieme alla macchina e non è già nell'EER: pompa del primario, pompa e ventilatori di torre." })] },
      { titolo: "Ipotesi e riserva", campi: [N("tw", "Acqua fredda prodotta [°C]", 7, 3, 20, 1), N("avv", "Acqua di torre sopra il bulbo umido [K]", 4, 1, 15, 1, { se: (v) => v.macchine.some((m) => m.fonte === "torre") }), N("perdita", "Perdita per accendi e spegni [%]", 15, 0, 40, 0), N("guadagno", "Resa in più al minimo, macchine a regolazione continua [%]", 15, 0, 60, 0), N("isteresi", "Cambia macchine solo se risparmi almeno [%]", 3, 0, 30, 0), N("critico", "Carico da garantire sempre [% del totale]", 60, 0, 100, 0), PREZZO] },
    ],
    calcola(v, x) {
      const er = erroreCarico(v); if (er) return { errore: er }; if (!v.macchine.length) return { errore: "Aggiungi almeno una macchina." };
      const M = v.macchine.map((m, i) => ({ nome: m.nome || `Macchina ${i + 1}`, aux: m.aux, fonte: m.fonte, mac: macchina({ kw: m.kw, eer: m.eer, fonte: m.fonte, tipo: m.tipo, min: m.minimo / 100, cd: v.perdita / 100, guad: v.guadagno / 100 }) })), torre = M.some((m) => m.fonte === "torre"), a = x.anni;
      const q = caricoDi(v, x.serie.t, x.ore), r = sequenza(M, q, x.serie.t, torre ? sorgente(x.serie, "torre", v.avv, q) : null, v.tw, v.isteresi / 100); if (!(r.freddo > 0)) return { errore: "In questo comune, con questi dati, non serve mai freddo." };
      const sR = x.serieReale, qR = sR === x.serie ? q : caricoDi(v, sR.t, x.oreReali), aR = Math.max(0.1, qR.length / 8766), ris = riserva(M, qR, sR.t, torre ? sorgente(sR, "torre", v.avv, qR) : null, v.tw, v.critico / 100), ferme = ris.slice(1), peggio = ferme.reduce((b, y) => (y.kw > b.kw ? y : b)), crit = ferme.reduce((b, y) => Math.max(b, y.kwC), 0);
      const E = r.migliore.kwh / a, d1 = r.ordine.kwh / a - E, d2 = r.tutte.kwh / a - E, eur = fin(v.prezzo), nomi = (b) => numeri(b, M.length).map((j) => M[j - 1].nome).join(" + ");
      const scelta = (c) => { let id = -1, m = 0, t = 0; for (const [k, y] of c) { t += y; if (y > m) { m = y; id = k; } } const b = id >> 3, mo = id & 7; return { t, quota: m / t, testo: id < 0 ? "—" : nomi(b) + (mo ? ` (le altre piene, modula ${M[mo - 1].nome})` : accese(b) > 1 ? " (a pari carico)" : "") }; };
      const diff = (d) => `${fmt(Math.abs(d) / 1000, 1)} MWh in ${d >= 0 ? "meno" : "più"}`, strat = [["Scelta migliore a ogni ora", r.migliore], ["Nell'ordine dell'elenco, una alla volta", r.ordine], ["Tutte sempre accese", r.tutte]], g = peggio.quando >= 0 ? `${x.oreReali.giorno[peggio.quando]}/${x.oreReali.mese[peggio.quando]}/${x.oreReali.anno[peggio.quando]}` : null;
      return {
        frase: `${M.length > 1 ? `Scegliendo a ogni ora le macchine giuste si consumano ${fmt(E / 1000)} MWh l'anno: ${diff(d1)} che accendendole nell'ordine dell'elenco e ${diff(d2)} che tenendole tutte accese.` : `Con una sola macchina si consumano ${fmt(E / 1000)} MWh l'anno, ausiliari compresi.`} ${peggio.kw > 0 ? `Se si ferma ${M[peggio.j].nome} mancano fino a ${fmt(peggio.kw)} kW, per ${fmt(peggio.ore / aR)} ore l'anno.` : "Se una qualsiasi si ferma, le altre coprono sempre tutto il carico."}`,
        cifre: [{ v: E / 1000, dec: 0, u: "MWh/anno", et: "con la sequenza migliore", nota: eur ? `circa ${fmt(E * v.prezzo)} € l'anno` : "" }, { v: r.freddo / r.migliore.kwh, dec: 2, et: "EER medio di centrale", nota: "pompe e ventilatori compresi" }, { v: 100 * d1 / Math.max(1e-9, r.ordine.kwh / a), dec: 1, u: "%", et: "risparmio sull'ordine dell'elenco", nota: eur ? `circa ${fmt(d1 * v.prezzo)} € l'anno` : "" }, { v: peggio.kw, u: "kW", et: "mancano con la macchina più importante ferma" }, { v: crit, u: "kW", et: "da aggiungere per garantire il carico essenziale", nota: `${fmt(v.critico)} % del carico` }],
        avvisi: [...(ris[0].ore ? [{ testo: `Anche con tutte le macchine accese la potenza non basta per ${fmt(ris[0].ore / aR, 1)} ore l'anno: mancano fino a ${fmt(ris[0].kw)} kW.`, grave: true }] : []), ...(crit > 0 ? [{ testo: "Con una macchina ferma non è garantito nemmeno il carico essenziale: serve altra potenza o un attacco per un gruppo a noleggio.", grave: true }] : []), ...(r.migliore.avv > r.ordine.avv * 1.3 ? [{ testo: `La sequenza migliore fa più avviamenti (${fmt(r.migliore.avv / a)} l'anno contro ${fmt(r.ordine.avv / a)}): se sono troppi, alza la soglia di risparmio sotto cui non si cambia.` }] : []), { testo: "Accendere una macchina in più a volte conviene, perché lavora a carico ridotto; altre volte le sue pompe costano più di quello che si guadagna. Dipende dai kW degli ausiliari: misurali." }, ...avvisoSerie(v, x)],
        grafici: [{ titolo: "Elettricità con i tre modi di accendere", tipo: "barre", x: ["Migliore", "In ordine", "Tutte"], serie: [{ nome: "elettricità", y: strat.map((y) => y[1].kwh / a / 1000), colore: 2 }], assey: "MWh/anno" }, { titolo: "Ore di marcia di ogni macchina", tipo: "barre", x: M.map((m) => m.nome), serie: [{ nome: "sequenza migliore", y: r.migliore.ore.map((y) => y / a), colore: 5 }, { nome: "ordine dell'elenco", y: r.ordine.ore.map((y) => y / a), colore: 6 }], assey: "ore/anno" }],
        tabelle: [{ titolo: "Che cosa accendere", testa: ["Carico [kW]", "Ore l'anno", "Macchine accese più spesso", "Quota delle ore [%]", "EER di centrale"], dec: [null, 0, null, 0, 2], righe: r.conta.map((c, i) => { const s = scelta(c); return [`${fmt(r.qm * i / 10)}–${fmt(r.qm * (i + 1) / 10)}`, r.classi[i].ore / a, s.testo, s.t ? 100 * s.quota : null, r.classi[i].e > 0 ? r.classi[i].q / r.classi[i].e : null]; }).filter((y) => y[1] > 0), nota: "Dove la quota è bassa la scelta cambia con la temperatura esterna." },
          { titolo: "Confronto fra i modi di accendere", testa: ["Modo", "MWh l'anno", ...(eur ? ["€ l'anno"] : []), "EER di centrale", "Avviamenti l'anno"], dec: [null, 1, ...(eur ? [0] : []), 2, 0], righe: strat.map(([t, y]) => [t, y.kwh / a / 1000, ...(eur ? [y.kwh / a * v.prezzo] : []), r.freddo / y.kwh, y.avv / a]), nota: "Avviamenti decisi dalla sequenza, senza gli accendi e spegni sotto il minimo." },
          { titolo: "Se una macchina si ferma", testa: ["Macchina ferma", "Ore l'anno scoperte", "kWh l'anno mancanti", "Potenza mancante al peggio [kW]", "Ore l'anno senza il carico essenziale"], dec: [null, 0, 0, 0, 0], righe: ris.map((y) => [y.j < 0 ? "Nessuna" : M[y.j].nome, y.ore / aR, y.kwh / aR, y.kw, y.oreC / aR]), nota: `Come se restasse ferma per tutto l'anno.${g ? ` Momento peggiore: ${g}.` : ""}` }],
      };
    },
    metodo: ["Per ogni ora si provano tutte le combinazioni di macchine che coprono il carico (fino a 63). Per ognuna si prova a dividere il carico in parti uguali in percentuale, oppure a tenere piene tutte le macchine tranne una.", "Consumo = somma di freddo / EER di ogni macchina accesa + pompe e ventilatori delle macchine accese. Vince la combinazione che consuma meno; quella già accesa resta finché la differenza è sotto la soglia scritta.", MET.resa, MET.parz, MET.cap, "Per la velocità le ore simili (1 °C, 0,5 % del carico massimo) sono raggruppate. La riserva è calcolata ora per ora sulla serie meteo degli anni veri, non sull'anno tipo."],
    limiti: ["Non controlla le portate d'acqua: una macchina spenta deve avere la valvola chiusa, altrimenti l'acqua di ritorno si mescola a quella fredda.", "Le curve di resa sono ipotesi uguali per tutte le macchine dello stesso tipo: con i dati del costruttore l'ordine può cambiare."],
    fonti: FISICA,
  };

  // ================================================================== 21. polivalente, recupero, macchine separate
  // Calore disponibile disp(i) e richiesto Lc(i), accumulo in kWh: prima l'uso diretto, poi l'accumulo, poi la ricarica.
  function recupera(disp, Lc, accumulo) {
    const n = Lc.length, usato = new Float64Array(n), resto = new Float64Array(n); let s = 0, tot = 0;
    for (let i = 0; i < n; i++) { const a = Math.min(disp[i], Lc[i]), b = Math.min(s, Lc[i] - a), c = Math.min(disp[i] - a, accumulo - s + b); s += c - b; usato[i] = a + c; resto[i] = Lc[i] - a - b; tot += a + b; }
    return { usato, resto, coperto: tot, rimasto: s };
  }
  const polivalente = {
    n: 21, id: "polivalente", titolo: "Polivalente, recupero o macchine separate", clima: true,
    domanda: "Quante ore l'anno servono insieme caldo e freddo, e quanto consumano polivalente, recupero di calore e macchine separate.",
    gruppi: [
      campiCarico({ picco: 300, fisso: 30 }),
      { titolo: "Calore richiesto", campi: [N("caldo", "Riscaldamento con il freddo di progetto [kW]", 250, 0, 50000, 0), N("t_inv", "T esterna invernale di progetto [°C]", -5, -25, 12, 1), N("t_caldo0", "Sopra questa T non si riscalda [°C]", 16, 5, 25, 1), N("continuo", "Calore sempre richiesto (acqua calda, ricircolo) [kW]", 15, 0, 20000, 1), N("post", "Post-riscaldamento quando si raffresca [kW]", 40, 0, 20000, 1), N("twc", "Acqua calda richiesta [°C]", 45, 30, 65, 0)] },
      { titolo: "Macchine", campi: [N("eer", "EER di targa del gruppo frigo (35/7)", 3.1, 1.2, 6, 2), N("cop", "COP di targa in pompa di calore (aria 7 °C, acqua 45 °C)", 3.2, 1.5, 6, 2), N("eer_rec", "EER in recupero totale", null, 1, 8, 2, { facoltativo: true, aiuto: "Resa in freddo con l'acqua calda richiesta. Vuoto = calcolata." }), N("parte_desurr", "Calore dato dal desurriscaldatore [% del calore smaltito]", 20, 5, 40, 0), N("accumulo", "Accumulo di acqua calda [litri]", 2000, 0, 500000, 0), N("banda", "Salto utile dell'accumulo [K]", 8, 2, 30, 0), N("ore_base", "La macchina di base deve lavorare almeno [ore/anno]", 4000, 500, 8000, 0), N("caldaia", "Rendimento della caldaia [%]", 92, 60, 108, 0)] },
      { titolo: "Costo", campi: [PREZZO, N("prezzo_gas", "Prezzo del gas [€ per kWh di combustibile]", null, 0.01, 1, 3, { facoltativo: true, aiuto: "€ per m³ diviso 9,525 se il prezzo è al metro cubo." })] },
    ],
    calcola(v, x) {
      const er = erroreCarico(v); if (er) return { errore: er }; if (v.t_caldo0 < v.t_inv + 2) return { errore: "La temperatura senza riscaldamento deve superare di almeno 2 °C quella invernale di progetto." };
      const { t, ur, p } = x.serie, n = t.length, a = x.anni, Lf = caricoDi(v, t, x.ore), Lc = B.carico(t, x.ore, { picco: v.caldo + v.continuo, tProgetto: v.t_inv, tZero: v.t_caldo0, base: v.continuo }), k = macchina({ kw: 1, eer: v.eer, fonte: "aria" }), pdc = B.pompa({ cop: v.cop, ts: 7, tw: 45 });
      for (let i = 0; i < n; i++) if (Lf[i] > v.fisso * 1.0001) Lc[i] += v.post;
      // recupero: la condensazione segue l'acqua calda, non l'aria; stessa η di Carnot del gruppo
      const eerR = fin(v.eer_rec) ? v.eer_rec : Math.max(1, k.eta * B.carnotFreddo(TARGA.tw - B.SALTI.ariaFredda, v.twc + B.SALTI.condCaldo)), fr = 1 + 1 / eerR, eA = new Float64Array(n), copA = new Float64Array(n);
      let F = 0, C = 0, insieme = 0, sovr = 0, oreC = 0, oreF = 0; const sim = new Float64Array(n), dTot = new Float64Array(n), dDes = new Float64Array(n), mC = new Array(12).fill(0), mR = new Array(12).fill(0);
      for (let i = 0; i < n; i++) { if (!fin(t[i])) continue; eA[i] = k.eer(t[i]); const c0 = pdc.cop(t[i], v.twc); copA[i] = c0 * (1 - (ur[i] >= 0 && Lc[i] > 0 ? B.brina(t[i], ur[i], { p }).perdita * (1 - 1 / c0) : 0)); F += Lf[i]; C += Lc[i]; if (Lf[i] > 0) oreF++; if (Lc[i] > 0) oreC++; sim[i] = Math.min(Lf[i], Lc[i] / fr); if (sim[i] > 0) insieme++; sovr += sim[i] * fr; dTot[i] = Lf[i] * fr; dDes[i] = v.parte_desurr / 100 * Lf[i] * (1 + 1 / eA[i]); mC[x.ore.mese[i] - 1] += Lc[i]; }
      if (!(F > 0) || !(C > 0)) return { errore: F > 0 ? "Scrivi almeno un carico di caldo: senza, il recupero non ha senso." : "In questo comune, con questi dati, non serve mai freddo." };
      const taglia = v.ore_base * a < n ? Math.max(0, B.quantile(sim, 1 - v.ore_base * a / n)) : 0, dWw = new Float64Array(n); let oreWw = 0;
      for (let i = 0; i < n; i++) { const q = Math.min(sim[i], taglia); if (q > 0 && q >= 0.25 * taglia) { dWw[i] = q * fr; oreWw++; } }
      const acc = B.CW * v.accumulo / 1000 * v.banda, rT = recupera(dTot, Lc, acc), rD = recupera(dDes, Lc, acc), rW = recupera(dWw, Lc, 0), zero = { usato: new Float64Array(n), resto: Lc, coperto: 0 };
      const conto = (r, totale, conPdc) => { let el = 0, gas = 0; for (let i = 0; i < n; i++) { if (!(Lf[i] > 0) && !(r.resto[i] > 0)) continue; const f = totale ? Math.min(Lf[i], r.usato[i] / fr) : 0; el += f / eerR + (Lf[i] - f) / (eA[i] || 1); if (conPdc) el += r.resto[i] / (copA[i] || 1); else gas += r.resto[i] / (v.caldaia / 100); } return { el: el / a, gas: gas / a, cop: r.coperto / C }; };
      for (let i = 0; i < n; i++) mR[x.ore.mese[i] - 1] += Lc[i] - rT.resto[i];
      const S_ = [["Polivalente (recupero, poi pompa di calore ad aria)", conto(rT, true, true)], ["Macchina acqua-acqua di base + frigo + pompa di calore", conto(rW, true, true)], ["Frigo e pompa di calore separati", conto(zero, false, true)], ["Frigo con recupero totale + caldaia", conto(rT, true, false)], ["Frigo con desurriscaldatore + caldaia", conto(rD, false, false)], ["Frigo + caldaia", conto(zero, false, false)]];
      const eur = fin(v.prezzo) && fin(v.prezzo_gas), costo = (s) => s.el * v.prezzo + s.gas * v.prezzo_gas, pol = S_[0][1], sep = S_[2][1], ter = (F + C) / a / pol.el, terMax = eerR + fr * eerR, ordine = eur ? [...S_].sort((y, z) => costo(y[1]) - costo(z[1])) : null, dEl = sep.el - pol.el, M = 1000, H = Array.from({ length: 36 }, (_, i) => i * 250);
      return {
        frase: `A ${x.comune} caldo e freddo servono insieme per ${fmt(insieme / a)} ore l'anno, e il recupero copre il ${fmt(100 * pol.cop)} % del calore. Il polivalente consuma ${fmt(Math.abs(dEl) / M, 1)} MWh l'anno ${dEl >= 0 ? "in meno" : "in più"} di frigo e pompa di calore separati.${eur ? ` Ai tuoi prezzi la spesa di energia più bassa è: ${ordine[0][0].toLowerCase()}.` : ""}`,
        cifre: [{ v: insieme / a, u: "ore/anno", et: "con caldo e freddo insieme", nota: `su ${fmt(oreF / a)} di freddo e ${fmt(oreC / a)} di caldo` }, { v: 100 * pol.cop, u: "%", et: "del calore coperto con il recupero" }, { v: ter, dec: 2, et: "resa complessiva vera del polivalente", nota: `in recupero pieno ${fmt(terMax, 1)}` }, { v: eerR, dec: 2, et: `EER in recupero con acqua a ${fmt(v.twc)} °C`, nota: fin(v.eer_rec) ? "scritto da te" : "calcolato" }, { v: dEl / M, dec: 1, u: "MWh/anno", et: "risparmiati dal recupero rispetto alle macchine separate", nota: fin(v.prezzo) ? `circa ${fmt(dEl * v.prezzo)} € l'anno` : "" }, { v: taglia, u: "kW di freddo", et: `taglia che lavora ${fmt(v.ore_base)} ore l'anno`, nota: taglia > 0.5 ? `dà ${fmt(taglia * fr)} kW di calore` : "nessuna: troppo poche ore insieme" }],
        avvisi: [...(pol.cop < 0.15 ? [{ testo: "Caldo e freddo servono quasi sempre in ore diverse: il polivalente lavorerebbe come una normale pompa di calore o un normale frigo. La resa alta del catalogo qui non si vede.", grave: true }] : []), ...(v.twc > 55 ? [{ testo: "Oltre 55 °C molte macchine non arrivano in recupero totale: chiedi il limite al costruttore.", grave: true }] : []), ...(taglia <= 0.5 ? [{ testo: `Non c'è una potenza che serva insieme in caldo e in freddo per ${fmt(v.ore_base)} ore l'anno: la macchina acqua-acqua di base non ha una taglia utile e la sua riga coincide con le macchine separate.` }] : []), { testo: "Il recupero esiste solo mentre il gruppo fa freddo. Il desurriscaldatore segue il freddo: non si accende perché serve acqua calda." }],
        grafici: [{ titolo: "Calore richiesto e calore recuperato", tipo: "barre", x: MESI, serie: [{ nome: "richiesto", y: mC.map((y) => y / a / M), colore: 1 }, { nome: "coperto con il recupero", y: mR.map((y) => y / a / M), colore: 5 }], assey: "MWh/mese" }, { titolo: "Per quante ore l'anno servono insieme", tipo: "linee", x: H, serie: [{ nome: "freddo usabile con il recupero", y: durata(sim, H, a), colore: 2 }], assex: "ore all'anno", assey: "kW di freddo" }],
        tabelle: [{ titolo: "Sei soluzioni a confronto", testa: ["Soluzione", "Elettricità [MWh/anno]", "Gas [MWh/anno]", "Calore dal recupero [%]", ...(eur ? ["Energia [€/anno]"] : [])], dec: [null, 1, 1, 0, ...(eur ? [0] : [])], righe: S_.map(([t_, s]) => [t_, s.el / M, s.gas / M, 100 * s.cop, ...(eur ? [costo(s)] : [])]), nota: `Gas in energia del combustibile.${eur ? "" : " Scrivi i due prezzi per vedere la spesa."}` }, { titolo: "Energia richiesta", testa: ["Voce", "MWh l'anno"], dec: [null, 1], righe: [["Freddo", F / a / M], ["Caldo", C / a / M], ["Caldo che si potrebbe recuperare nella stessa ora", sovr / a / M], ["Caldo recuperato con l'accumulo", rT.coperto / a / M]] }],
      };
    },
    metodo: ["Per ogni ora: calore recuperabile = freddo · (1 + 1/EER in recupero), fino al calore richiesto. Il caldo che manca si fa con la pompa di calore ad aria o con la caldaia; il freddo che avanza si fa smaltendo in aria.", "EER in recupero: stesso ciclo di Carnot del gruppo, ma con la condensazione 5 K sopra l'acqua calda. Più l'acqua è calda, meno il recupero è gratis. Vale anche per la macchina acqua-acqua di base.", MET.resa, "Accumulo: prende il calore che avanza e lo rende nelle ore dopo, fra il salto utile scritto. Macchina di base: la potenza in freddo usabile insieme al caldo per le ore scritte; sotto il 25 % resta ferma.", "Pompa di calore ad aria: ciclo di Carnot tarato sulla targa, con la brina calcolata dall'umidità dell'aria."],
    limiti: ["Le potenze delle macchine si considerano sufficienti e la resa è quella a pieno carico. L'accumulo è senza perdite.", "La spesa è solo di energia: mancano costo delle macchine, manutenzione e vita utile.", "Il carico di caldo e quello di freddo sono rette con la temperatura: se hai i dati misurati, confronta prima le ore insieme."],
    fonti: FISICA,
  };
  // valori superati per h ore l'anno
  function durata(v, H, a) { const o = Float64Array.from(v).sort(), n = o.length; return H.map((h) => { const i = n - 1 - Math.round(h * a); return i >= 0 ? o[i] : null; }); }

  // ================================================================== 22. post-riscaldamento con il calore del gruppo
  // Batteria calda in controcorrente, ε-NTU. Taratura da un punto noto: aria t1 → t2 con acqua w1 → w2
  const efficacia = (ntu, r) => (ntu <= 0 ? 0 : Math.abs(1 - r) < 1e-6 ? ntu / (1 + ntu) : (1 - Math.exp(-ntu * (1 - r))) / (1 - r * Math.exp(-ntu * (1 - r))));
  function batteriaCalda(o) {
    const e = (o.t2 - o.t1) / (o.w1 - o.t1), r = (o.w1 - o.w2) / (o.t2 - o.t1); if (!(e > 0 && e < 1) || !(r > 0) || !(e * r < 1)) return null;
    const ntu = Math.abs(1 - r) < 1e-6 ? e / (1 - e) : Math.log((1 - e * r) / (1 - e)) / (1 - r);
    // lato aria 2/3 della resistenza; con acqua meno calda il coefficiente lato acqua scende (stesse costanti di batterie_aria.js)
    const nt = (w) => ntu / (2 / 3 + 1 / 3 / Math.max(0.3, 1 + 0.014 * (w - o.w1) / (1 + 0.014 * o.w1)));
    const uscita = (t, w, k = 1) => (w > t ? t + efficacia(k * nt(w), r) * (w - t) : t);
    const cerca = (f, lo, hi) => { if (!f(hi)) return Infinity; for (let i = 0; i < 50; i++) { const m = (lo + hi) / 2; if (f(m)) hi = m; else lo = m; } return hi; };
    return { ntu, r, uscita, ritorno: (t, w) => w - r * (uscita(t, w) - t), acquaMinima: (t, voluta) => (voluta <= t ? t : cerca((w) => uscita(t, w) >= voluta, voluta, 120)), superficie: (t, w, voluta) => (voluta >= w ? Infinity : cerca((k) => uscita(t, w, k) >= voluta, 0, 50)) };
  }
  const post = {
    n: 22, id: "post", titolo: "Post-riscaldamento con il calore del frigo", clima: true,
    domanda: "D'estate puoi spegnere la caldaia e riscaldare l'aria deumidificata con il calore che il gruppo frigo butta via, e la batteria ce la fa con acqua tiepida?",
    gruppi: [
      { titolo: "Aria trattata", campi: [N("portata", "Portata d'aria [m³/h]", 20000, 100, 1000000, 0), N("esterna", "Aria esterna [%]", 100, 5, 100, 0), N("ta", "T ambiente [°C]", 25, 18, 32, 1), N("ura", "Umidità in ambiente [%]", 50, 30, 75, 0), N("t_us", "Aria dopo la batteria fredda [°C]", 13, 7, 20, 1), N("t_imm", "Aria immessa nei locali [°C]", 20, 10, 30, 1), N("mese_da", "Dal mese", 5, 1, 12, 0), N("mese_a", "Al mese", 9, 1, 12, 0), N("ora_da", "Acceso dalle ore", 0, 0, 23, 0), N("ora_a", "Alle ore (24 = mezzanotte)", 24, 1, 24, 0), S("giorni", "Giorni", GIORNI, "tutti")] },
      { titolo: "Gruppo frigo", campi: [N("eer", "EER di targa", 3.1, 1.2, 6, 2), S("recupero", "Tipo di recupero", [["totale", "Totale (tutto il calore)"], ["desurr", "Desurriscaldatore (una parte)"]], "totale"), N("parte_desurr", "Calore dato dal desurriscaldatore [% del calore smaltito]", 20, 5, 40, 0, { se: (v) => v.recupero === "desurr" }), N("twc", "Acqua calda prodotta [°C]", 45, 28, 65, 0), N("altro", "Altro freddo che il gruppo fa nelle stesse ore [kW]", 0, 0, 20000, 0)] },
      { titolo: "Batteria di post-riscaldamento che c'è già", nota: "Un punto di funzionamento noto, dalla scheda della batteria, con la stessa portata d'aria.", campi: [N("p_t1", "Aria in ingresso [°C]", 12, -10, 30, 1), N("p_t2", "Aria in uscita [°C]", 30, 10, 60, 1), N("p_w1", "Acqua in ingresso [°C]", 80, 30, 95, 0), N("p_w2", "Acqua in uscita [°C]", 60, 20, 90, 0), N("caldaia", "Rendimento della caldaia con la rete d'estate [%]", 80, 20, 108, 0, { aiuto: "Conta anche le dispersioni della rete: d'estate può essere molto basso." }), PREZZO, N("prezzo_gas", "Prezzo del gas [€ per kWh di combustibile]", null, 0.01, 1, 3, { facoltativo: true })] },
    ],
    calcola(v, x) {
      const { t, ur, p } = x.serie, n = t.length, a = x.anni, b = batteriaCalda({ t1: v.p_t1, t2: v.p_t2, w1: v.p_w1, w2: v.p_w2 });
      if (!(v.p_t2 > v.p_t1 && v.p_w1 > v.p_w2 && v.p_w1 > v.p_t2 && v.p_w2 > v.p_t1) || !b) return { errore: "Controlla il punto noto della batteria: l'aria deve scaldarsi, l'acqua raffreddarsi e restare più calda dell'aria." };
      if (v.t_imm <= v.t_us) return { errore: "L'aria immessa deve essere più calda di quella dopo la batteria fredda: altrimenti non serve post-riscaldamento." };
      const xa = P.xDaUR(v.ta, v.ura, p), xs = P.xDaUR(v.t_us, 95, p), m = v.portata / 3600 / P.volume(v.t_us, xs, p), qe = v.esterna / 100, k = macchina({ kw: 1, eer: v.eer, fonte: "aria" }), eR = Math.max(1, k.eta * B.carnotFreddo(TARGA.tw - B.SALTI.ariaFredda, v.twc + B.SALTI.condCaldo)), tot = v.recupero === "totale";
      const mesi = (q) => (v.mese_da <= v.mese_a ? q >= v.mese_da && q <= v.mese_a : q >= v.mese_da || q <= v.mese_a), mQ = new Array(12).fill(0), mR = new Array(12).fill(0); let Q = 0, Rq = 0, ore = 0, scarse = 0, perBatt = 0, perFrigo = 0, extra = 0, freddo = 0, elOggi = 0;
      for (let i = 0; i < n; i++) {
        const h = x.ore.ora[i], mm = x.ore.mese[i]; if (!mesi(mm) || (v.giorni === "feriali" && x.ore.dow[i] > 4) || (v.ora_da < v.ora_a ? h < v.ora_da || h >= v.ora_a : v.ora_da > v.ora_a && h < v.ora_da && h >= v.ora_a) || !fin(t[i]) || !(ur[i] >= 0)) continue;
        const ti = qe * t[i] + (1 - qe) * v.ta, xi = qe * P.xDaUR(t[i], ur[i], p) + (1 - qe) * xa, umida = xi > xs, tu = umida ? Math.min(ti, v.t_us) : Math.min(ti, v.t_imm), Lf = Math.max(0, m * (P.entalpia(ti, xi) - P.entalpia(tu, umida ? xs : xi))) + v.altro, eA = k.eer(t[i]), serve = Math.max(0, m * P.cpUmido(Math.min(xi, xs)) * (v.t_imm - tu)); freddo += Lf; elOggi += Lf / eA;
        if (!(serve > 1e-9)) continue; const disp = tot ? Lf * (1 + 1 / eR) : v.parte_desurr / 100 * Lf * (1 + 1 / eA), batt = m * P.cpUmido(Math.min(xi, xs)) * Math.max(0, b.uscita(tu, v.twc) - tu), r = Math.min(serve, disp, batt);
        ore++; Q += serve; Rq += r; mQ[mm - 1] += serve; mR[mm - 1] += r; if (r < serve * 0.999) { scarse++; if (disp < batt) perFrigo++; else perBatt++; } if (tot) { const f = Math.min(Lf, r / (1 + 1 / eR)); extra += f * (1 / eR - 1 / eA); }
      }
      if (!(Q > 0)) return { errore: "In questo comune, con questi dati, il post-riscaldamento non lavora mai." };
      const tMax = b.uscita(v.t_us, v.twc), wMin = b.acquaMinima(v.t_us, v.t_imm), sup = b.superficie(v.t_us, v.twc, v.t_imm), regge = tMax >= v.t_imm - 0.05, gas = Rq / a / (v.caldaia / 100), eur = fin(v.prezzo) && fin(v.prezzo_gas), ris = eur ? gas * v.prezzo_gas - extra / a * v.prezzo : null, M = 1000, Qn = m * P.cpUmido(xs) * (v.t_imm - v.t_us), ordine = MESI.map((_, i) => i).filter((i) => mQ[i] > 0);
      const righeW = [35, 40, 45, 50, 55, 60].map((w) => [w, b.uscita(v.t_us, w), m * P.cpUmido(xs) * (b.uscita(v.t_us, w) - v.t_us), b.ritorno(v.t_us, w), b.uscita(v.t_us, w) >= v.t_imm - 0.05 ? "sì" : "no", Math.max(1, k.eta * B.carnotFreddo(TARGA.tw - B.SALTI.ariaFredda, w + B.SALTI.condCaldo))]);
      return {
        frase: `${regge ? `La batteria regge: con acqua a ${fmt(v.twc)} °C l'aria può arrivare a ${fmt(tMax, 1)} °C e ne servono ${fmt(v.t_imm, 1)}.` : `La batteria non regge: con acqua a ${fmt(v.twc)} °C l'aria si ferma a ${fmt(tMax, 1)} °C e ne servono ${fmt(v.t_imm, 1)}.`} Il calore del gruppo copre il ${fmt(100 * Rq / Q)} % del post-riscaldamento della stagione ed evita ${fmt(gas / M, 1)} MWh di gas.`,
        cifre: [{ v: 100 * Rq / Q, u: "%", et: "del post-riscaldamento coperto" }, { v: gas / M, dec: 1, u: "MWh/anno", et: "di gas evitato", nota: `circa ${fmt(gas / 9.525)} m³` }, { v: extra / a / M, dec: 1, u: "MWh/anno", et: "di elettricità in più", nota: tot ? "il gruppo condensa più caldo; negativo = in meno" : "nessuna con il desurriscaldatore" }, { v: wMin, dec: 1, u: "°C", et: "acqua minima che basta alla batteria" }, { v: scarse / a, u: "ore/anno", et: "in cui il recupero non basta", nota: `su ${fmt(ore / a)} di post-riscaldamento` }, ...(eur ? [{ v: ris, u: "€/anno", et: "risparmio netto di energia" }] : [])],
        avvisi: [...(!regge ? [{ testo: fin(sup) ? `Per arrivare a ${fmt(v.t_imm, 1)} °C con acqua a ${fmt(v.twc)} °C serve una superficie ${fmt(sup, 1)} volte quella di oggi, oppure acqua ad almeno ${fmt(wMin, 1)} °C.` : "Con quest'acqua nessuna batteria può scaldare l'aria fino alla temperatura voluta.", grave: true }] : []), ...(perFrigo / a > 20 ? [{ testo: `Per ${fmt(perFrigo / a)} ore l'anno manca il calore perché il gruppo lavora poco: in quelle ore serve una riserva (caldaia, pompa di calore o accumulo).` }] : []), ...(tot && v.twc > 55 ? [{ testo: "Oltre 55 °C molti gruppi non arrivano in recupero totale: chiedi il limite al costruttore.", grave: true }] : []), ...(!tot ? [{ testo: "Il desurriscaldatore dà calore solo mentre il gruppo lavora e non si regola sul bisogno: prevedi un accumulo." }] : []), { testo: "Prima di recuperare calore, controlla se il post-riscaldamento serve davvero: meno aria o aria immessa più fredda riducono sia il freddo sia il caldo." }],
        grafici: [{ titolo: "Post-riscaldamento richiesto e coperto", tipo: "barre", x: ordine.map((i) => MESI[i]), serie: [{ nome: "richiesto", y: ordine.map((i) => mQ[i] / a / M), colore: 1 }, { nome: "coperto con il recupero", y: ordine.map((i) => mR[i] / a / M), colore: 5 }], assey: "MWh/mese" }],
        tabelle: [{ titolo: "La batteria con acqua meno calda", testa: ["Acqua [°C]", "Aria in uscita [°C]", "Potenza [kW]", "Ritorno dell'acqua [°C]", "Basta", "EER in recupero"], dec: [0, 1, 0, 1, null, 2], righe: righeW, nota: `Stesse portate d'aria e d'acqua di oggi; aria in ingresso a ${fmt(v.t_us, 1)} °C; potenza che serve ${fmt(Qn)} kW.` },
          { titolo: "Bilancio della stagione", testa: ["Voce", "MWh l'anno"], dec: [null, 1], righe: [["Freddo prodotto dal gruppo", freddo / a / M], ["Elettricità del gruppo smaltendo in aria", elOggi / a / M], ["Post-riscaldamento richiesto", Q / a / M], ["Coperto con il recupero", Rq / a / M], ["Resta alla caldaia o ad altra fonte", (Q - Rq) / a / M]] }, { titolo: "Perché non basta", testa: ["Causa", "Ore l'anno"], dec: [null, 0], righe: [["Il gruppo lavora troppo poco", perFrigo / a], ["La batteria è piccola per quest'acqua", perBatt / a]] }],
      };
    },
    metodo: ["Batteria fredda: quando l'aria è più umida del voluto la porta alla temperatura scritta, con umidità relativa del 95 %; con aria secca raffredda solo fino alla temperatura di immissione. Il post-riscaldamento copre il resto.", "Calore disponibile = freddo · (1 + 1/EER), tutto con il recupero totale, solo la quota scritta con il desurriscaldatore. Con il recupero totale la condensazione sta 5 K sopra l'acqua calda: l'EER cambia e la differenza di elettricità è contata.", "Batteria calda: efficacia e numero di unità di trasporto in controcorrente, ricavati dal punto noto. Con acqua meno calda lo scambio lato acqua peggiora un po'. Portate d'aria e d'acqua restano quelle di oggi.", MET.resa],
    limiti: ["Il gruppo è considerato a pieno carico e senza limiti di potenza.", "Se la batteria serve anche d'inverno, la regolazione va limitata alla stessa temperatura dell'acqua, altrimenti la valvola pendola.", "Con ricircolo lo stato dell'aria ambiente è fisso ai valori scritti."],
    fonti: [["Metodo ε-NTU per gli scambiatori e ciclo di Carnot", null], ["Equazioni dell'aria umida: ASHRAE Handbook Fundamentals 2017, cap. 1", null]],
  };

  // ================================================================== 23. sostituzione
  // flusso costante: risparmio annuo [€], spesa [€], tasso reale (0–1), anni → rientro semplice, valore attuale netto, spesa massima
  function convenienza(annuo, spesa, tasso, anni) { const f = B.fattoreAttuale(tasso, anni); return { rientro: annuo > 0 ? spesa / annuo : Infinity, van: annuo * f - spesa, massimo: Math.max(0, annuo * f) }; }
  const campiMac = (p, o) => [N(`${p}_kw`, "Potenza di targa [kW]", o.kw, 1, 50000, 0), N(`${p}_eer`, "EER di targa", o.eer, 1.2, 9, 2), S(`${p}_fonte`, "Smaltisce il calore in", FONTE, "aria"), S(`${p}_tipo`, "Come si regola", TIPI, o.tipo), N(`${p}_min`, "Minimo o primo gradino [%]", o.min, 5, 100, 0)];
  const sostituzione = {
    n: 23, id: "sostituzione", titolo: "Sostituire il vecchio gruppo frigo", clima: true,
    domanda: "Quanto si risparmia davvero cambiando il gruppo frigo, con lo stesso carico per le due macchine, e in quanti anni rientra la spesa.",
    gruppi: [
      campiCarico({ picco: 300 }),
      { titolo: "Macchina di oggi", campi: [...campiMac("v", { kw: 360, eer: 2.6, tipo: "gradini", min: 50 }), N("v_degrado", "Resa persa con gli anni [%]", 0, 0, 50, 0, { aiuto: "Zero se non l'hai misurata." }), N("v_misura", "Consumo misurato [kWh/anno]", null, 100, 100000000, 0, { facoltativo: true, aiuto: "Solo gruppo frigo. Se c'è, il carico viene corretto per ritrovarlo." })] },
      { titolo: "Macchina nuova", campi: [...campiMac("n", { kw: 350, eer: 3.2, tipo: "inverter", min: 25 }), N("n_guadagno", "Resa in più al minimo [%]", 15, 0, 60, 0, { se: (v) => v.n_tipo === "inverter" }), N("n_seer", "Resa stagionale di catalogo (SEER)", 4.8, 1.5, 14, 2, { facoltativo: true })] },
      { titolo: "Ipotesi e conti", campi: [N("tw", "Acqua fredda prodotta [°C]", 7, 3, 20, 1), N("avv", "Acqua di torre sopra il bulbo umido [K]", 4, 1, 15, 1, { se: (v) => v.v_fonte === "torre" || v.n_fonte === "torre" }), N("perdita", "Perdita per accendi e spegni [%]", 15, 0, 40, 0), PREZZO, N("spesa", "Spesa netta per la sostituzione [€]", null, 0, 100000000, 0, { facoltativo: true, aiuto: "Dal preventivo, tolti gli incentivi sicuri. Se la vecchia macchina va cambiata comunque, scrivi solo la differenza." }), N("manutenzione", "Manutenzione risparmiata [€/anno]", 0, -1000000, 1000000, 0), N("anni_vita", "Anni considerati", 15, 1, 40, 0), N("tasso", "Tasso reale di sconto [%]", 3, 0, 15, 1)] },
    ],
    calcola(v, x) {
      const er = erroreCarico(v); if (er) return { errore: er };
      const a = x.anni, q = caricoDi(v, x.serie.t, x.ore), cd = v.perdita / 100, fai = (o) => simula({ q, ts: sorgente(x.serie, o.fonte, v.avv, q), mac: macchina({ cd, ...o }), tw: v.tw, mese: x.ore.mese, min: o.min });
      const old = { kw: v.v_kw, eer: v.v_eer * (1 - v.v_degrado / 100), fonte: v.v_fonte, tipo: v.v_tipo, min: v.v_min / 100 }, nuo = { kw: v.n_kw, eer: v.n_eer, fonte: v.n_fonte, tipo: v.n_tipo, min: v.n_min / 100, guad: v.n_guadagno / 100 }, V = fai(old), W = fai(nuo), Wp = fai({ ...nuo, guad: 0 }); if (!(V.freddo > 0)) return { errore: "In questo comune, con questi dati, non serve mai freddo." };
      // stesso freddo per le due macchine, anche se una non copre la punta: la resa media di ognuna vale per tutto il carico
      const Q0 = somma(Array.from(x.ore.mese, (_, i) => (fin(x.serie.t[i]) ? q[i] : 0))) / a, eV = V.freddo / V.kwh, eN = W.freddo / W.kwh, eP = Wp.freddo / Wp.kwh, k = fin(v.v_misura) ? v.v_misura * eV / Q0 : 1, Q = Q0 * k, eur = fin(v.prezzo), M = 1000;
      const casi = [["Come nel preventivo: targa vecchia contro SEER nuovo", v.v_eer, v.n_seer], ["Targa contro targa", old.eer, v.n_eer], ["Ora per ora", eV, eN], ["Ora per ora, nuova senza resa in più a carico ridotto", eV, eP]].filter((y) => fin(y[2])).map(([t, e1, e2]) => ({ t, e1, e2, v: Q / e1, n: Q / e2, r: Q / e1 - Q / e2 })), carta = fin(v.n_seer) ? casi[0] : null, veri = casi.slice(carta ? 1 : 0), vero = veri[1], min = veri.reduce((b, y) => Math.min(b, y.r), Infinity), max = veri.reduce((b, y) => Math.max(b, y.r), -Infinity);
      const quota = carta && carta.r > 0 ? 100 * (1 - vero.r / carta.r) : null, conto = (r) => convenienza(r * v.prezzo + v.manutenzione, v.spesa || 0, v.tasso / 100, v.anni_vita), c = eur ? conto(vero.r) : null, sp = fin(v.spesa), anniT = (y) => (fin(y) ? `${fmt(y, 1)} anni` : "mai"), bene = c && sp ? c.van > 0 : null;
      const assex = Array.from({ length: v.anni_vita + 1 }, (_, i) => i);
      return {
        frase: `${vero.r >= 0 ? `Il risparmio vero è di circa ${fmt(vero.r / M, 1)} MWh elettrici l'anno (${fmt(100 * vero.r / vero.v)} %), fra ${fmt(min / M, 1)} e ${fmt(max / M, 1)} secondo le ipotesi.` : `La macchina nuova consuma ${fmt(-vero.r / M, 1)} MWh l'anno in più di quella di oggi: controlla i dati.`}${quota !== null && quota >= 100 ? " Il risparmio che risulta dal confronto fra targa vecchia e SEER nuovo esiste solo sulla carta." : quota !== null && quota > 1 ? ` Il ${fmt(quota)} % del risparmio che risulta dal confronto fra targa vecchia e SEER nuovo esiste solo sulla carta.` : ""}${c && sp ? ` La spesa ${fin(c.rientro) ? `rientra in ${fmt(c.rientro, 1)} anni` : "non rientra mai"}.` : ""}`,
        cifre: [{ v: vero.r / M, dec: 1, u: "MWh/anno", et: "risparmio calcolato ora per ora", nota: eur ? `circa ${fmt(vero.r * v.prezzo)} € l'anno` : "" }, { v: eV, dec: 2, et: "EER medio della macchina di oggi" }, { v: eN, dec: 2, et: "EER medio della macchina nuova" }, ...(quota !== null ? [{ v: lim(quota, 0, 100), u: "%", et: "del risparmio esiste solo sulla carta", nota: `da preventivo ${fmt(carta.r / M, 1)} MWh/anno` }] : []),
          ...(c ? [{ v: c.massimo, u: "€", et: "spesa massima che si ripaga", nota: `in ${fmt(v.anni_vita)} anni, tasso ${fmt(v.tasso, 1)} %` }] : []), ...(c && sp ? [{ v: c.van, u: "€", et: "guadagno netto attualizzato", nota: bene ? "conviene" : "non conviene" }] : [])],
        avvisi: [...(W.oreSc / a > 20 ? [{ testo: `La macchina nuova non copre il carico per ${fmt(W.oreSc / a)} ore l'anno: la potenza è scarsa.`, grave: true }] : []), ...(V.oreSc / a > 20 ? [{ testo: `Secondo questi dati la macchina di oggi non copre il carico per ${fmt(V.oreSc / a)} ore l'anno: se non è così, la potenza di punta scritta è troppo alta.` }] : []), ...(fin(v.v_misura) && (k < 0.6 || k > 1.6) ? [{ testo: `Il consumo misurato è ${fmt(k, 1)} volte quello calcolato: prima di decidere controlla carico, orari e che cosa c'è sotto quel contatore.`, grave: true }] : []), ...(!fin(v.v_misura) ? [{ testo: "Con il consumo misurato del gruppo di oggi il risultato diventa molto più affidabile: anche poche settimane estive aiutano." }] : []), ...(!eur ? [{ testo: "Scrivi il prezzo dell'elettricità e la spesa per vedere rientro e guadagno." }] : []), ...avvisoSerie(v, x)],
        grafici: [{ titolo: "Elettricità all'anno secondo il modo di contare", tipo: "barre", x: casi.map((_, i) => (carta ? ["Preventivo", "Targhe", "Ora per ora", "Prudente"] : ["Targhe", "Ora per ora", "Prudente"])[i]), serie: [{ nome: "macchina di oggi", y: casi.map((y) => y.v / M), colore: 6 }, { nome: "macchina nuova", y: casi.map((y) => y.n / M), colore: 5 }], assey: "MWh/anno" },
          ...(c && sp ? [{ titolo: "Guadagno attualizzato nel tempo", tipo: "linee", x: assex, serie: [{ nome: "guadagno netto", y: assex.map((n) => (vero.r * v.prezzo + v.manutenzione) * B.fattoreAttuale(v.tasso / 100, n) - v.spesa), colore: 2 }], assex: "anni", assey: "€" }] : [])],
        tabelle: [{ titolo: "Quattro modi di contare il risparmio", testa: ["Confronto", "Resa di oggi", "Resa nuova", "Risparmio [MWh/anno]", ...(eur ? ["Risparmio [€/anno]"] : []), ...(eur && sp ? ["Rientro"] : [])], dec: [null, 2, 2, 1, ...(eur ? [0] : [])], righe: casi.map((y) => [y.t, y.e1, y.e2, y.r / M, ...(eur ? [y.r * v.prezzo] : []), ...(eur && sp ? [anniT(conto(y.r).rientro)] : [])]), nota: "Il primo confronta due grandezze diverse: una misurata a pieno carico con 35 °C, l'altra media di una stagione convenzionale." },
          { titolo: "Carico uguale per le due macchine", testa: ["Voce", "Valore"], dec: [null, 1], righe: [["Freddo richiesto [MWh/anno]", Q / M], ["Ore di funzionamento l'anno", V.ore / a], ["Correzione dal consumo misurato", fin(v.v_misura) ? k : null]] }],
      };
    },
    metodo: ["Le due macchine coprono lo stesso carico, ora per ora. Risparmio = freddo / resa media di oggi − freddo / resa media nuova. Se c'è il consumo misurato, il carico è moltiplicato per il rapporto fra misurato e calcolato.", MET.resa, MET.parz, MET.cap, "Rientro = spesa / risparmio annuo. Guadagno netto = risparmio annuo · fattore di attualizzazione − spesa, con fattore = [1 − (1 + tasso)^−anni] / tasso. La spesa massima che si ripaga è il primo termine."],
    limiti: ["Pompe e ausiliari si considerano uguali prima e dopo. Il prezzo dell'energia è costante in moneta di oggi.", "La perdita di resa con gli anni è una scelta tua: EuGEnio non la presume.", "Se la macchina di oggi ha già una regolazione continua, qui non riceve la resa in più a carico ridotto: il confronto alla pari è la riga «nuova senza resa in più».", "Una macchina nuova ben regolata con acqua sbagliata o portate mescolate rende come la vecchia: controlla prima l'impianto."],
    fonti: FISICA,
  };

  const API = { strumenti: [consumo, acqua, seq, polivalente, post, sostituzione], macchina, gradini, sorgente, simula, tarata, acquaMassima, quotaAcqua, regolaAria, combinazione, sequenza, riserva, recupera, batteriaCalda, convenienza };
  (radice.EUGENIO_PDC_STRUMENTI = radice.EUGENIO_PDC_STRUMENTI || []).push(...API.strumenti);
  if (typeof module !== "undefined" && module.exports) module.exports = API;
})(typeof self !== "undefined" ? self : globalThis);
