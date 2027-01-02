"use strict";
// Pompe di calore › Impianto e terminali, calcoli 12–17 (regole in formule_pdc/CONTRATTO.md; formule in formule_pdc/impianto.md).
(function (radice) {
  const nodo = typeof require === "function" && typeof document === "undefined";
  const B = nodo ? require("./pdc_base.js") : radice.EUGENIO_PDC_BASE, P = nodo ? require("./psicro.js") : radice.EUGENIO_PSICRO, { N, S, C, R, fmt } = nodo ? require("./pdc_pagina.js") : radice.EUGENIO_PDC_PAGINA;
  const fin = Number.isFinite, MESI = ["gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"];
  const INVERNO = [10, 11, 12, 1, 2, 3, 4], ESTATE = [5, 6, 7, 8, 9], CALDO = (v) => v.uso === "caldo", FREDDO = (v) => v.uso === "freddo";
  const soldi = (kwh, prezzo) => (fin(prezzo) ? [{ v: kwh * prezzo, u: "€/anno", et: "in più, con il tuo prezzo" }] : []);
  const euroKwh = (o) => N("prezzo", "Prezzo dell'elettricità [€/kWh]", null, 0, 2, 3, { facoltativo: true, ...o });
  const USO = S("uso", "Stagione", [["caldo", "Riscaldamento"], ["freddo", "Raffrescamento"]], "caldo");

  // ================================================================== 12. volano
  // acqua che serve [litri], voce per voce. o = { pmin, banda, perOra, minuti, minSbr, kwSbr, caloSbr, costruttore }
  function litriNecessari(o) {
    const accendi = B.litriVolano(o.pmin, o.banda, o.perOra), marcia = B.litriPer(o.pmin * o.minuti / 60, o.banda);
    const sbrina = o.kwSbr > 0 ? B.litriPer(o.kwSbr * o.minSbr / 60, o.caloSbr) : 0, costruttore = fin(o.costruttore) ? o.costruttore : 0;
    return { accendi, marcia, sbrina, costruttore, serve: Math.max(accendi, marcia, sbrina, costruttore) };
  }
  // ore sotto il minimo e accensioni sull'intera serie per 1 litro in circolo: con V litri sono perLitro / V
  function cicli(q, pmin, banda, mese) {
    let ore = 0, perLitro = 0; const oreMese = new Float64Array(12), litroMese = new Float64Array(12);
    for (let i = 0; i < q.length; i++) { if (!(q[i] > 0 && q[i] < pmin)) continue; const a = B.accensioni(q[i], pmin, 1, banda); ore++; perLitro += a; if (mese) { oreMese[mese[i] - 1]++; litroMese[mese[i] - 1] += a; } }
    return { ore, perLitro, oreMese, litroMese };
  }
  const volano = {
    n: 12, id: "volano", titolo: "Volano e accensioni", clima: true,
    domanda: "Quanti litri d'acqua servono perché la macchina non si accenda e spenga di continuo, e quante accensioni fa in un anno.",
    gruppi: [
      { titolo: "Carico", campi: [USO,
        N("picco", "Potenza con il freddo di progetto [kW]", 10, 0.5, 5000, 1, { se: CALDO }), N("t_progetto", "T esterna di progetto [°C]", -5, -30, 10, 1, { se: CALDO }), N("t_zero", "Sopra questa T non serve calore [°C]", 16, 5, 25, 1, { se: CALDO }),
        N("picco_f", "Potenza con il caldo di progetto [kW]", 8, 0.5, 5000, 1, { se: FREDDO }), N("t_progetto_f", "T esterna di progetto [°C]", 34, 24, 48, 1, { se: FREDDO }), N("t_zero_f", "Sotto questa T non serve freddo [°C]", 22, 5, 32, 1, { se: FREDDO }),
        C("stagione", "Conta solo la stagione (ottobre–aprile, maggio–settembre)", true)] },
      { titolo: "Macchina", nota: "Conta la potenza minima in kW, non la percentuale di modulazione: cercala nella scheda alla temperatura di mezza stagione, perché cambia con l'aria esterna.",
        campi: [N("pmin", "Potenza minima [kW]", 4, 0.2, 3000, 1), N("banda", "Gradi fra spegnimento e riaccensione [K]", 5, 1, 20, 1), N("per_ora", "Accensioni ammesse in un'ora", 4, 1, 12, 0), N("minuti", "Marcia minima voluta [minuti]", 6, 1, 60, 0), N("litri_costr", "Minimo scritto dal costruttore [litri]", null, 0, 100000, 0, { facoltativo: true })] },
      { titolo: "Sbrinamento", se: CALDO, nota: "Mentre sbrina, la macchina toglie calore all'acqua dell'impianto. Potenza e durata si trovano solo nel manuale: questi sono esempi.",
        campi: [N("kw_sbr", "Potenza tolta all'acqua [kW]", 10, 0, 5000, 1), N("min_sbr", "Durata [minuti]", 5, 1, 20, 0), N("calo_sbr", "Calo ammesso dell'acqua [K]", 10, 1, 20, 1)] },
      { titolo: "Acqua dell'impianto", nota: "Quando le testine chiudono, resta in circolo solo l'acqua dei circuiti sempre aperti: è quella che conta.",
        campi: [N("litri_tutto", "Con tutti i circuiti aperti [litri]", 120, 0, 200000, 0), N("litri_chiuse", "Con le testine chiuse [litri]", 30, 0, 200000, 0), N("volano_c", "Volano che c'è già [litri]", 0, 0, 100000, 0), N("perdita", "Dispersione del volano nuovo [W]", null, 0, 2000, 0, { facoltativo: true })] },
    ],
    calcola(v, x) {
      const fr = v.uso === "freddo", picco = fr ? v.picco_f : v.picco, tp = fr ? v.t_progetto_f : v.t_progetto, t0 = fr ? v.t_zero_f : v.t_zero;
      if (Math.abs(tp - t0) < 2 || (tp > t0) !== fr) return { errore: "La temperatura di progetto e quella di carico nullo devono distare almeno 2 °C, nel verso giusto." };
      if (v.litri_chiuse > v.litri_tutto) return { errore: "I litri con le testine chiuse non possono superare quelli con tutti i circuiti aperti." };
      const q = B.carico(x.serie.t, x.ore, { picco, tProgetto: tp, tZero: t0, mesi: v.stagione ? (fr ? ESTATE : INVERNO) : null }), c = cicli(q, v.pmin, v.banda, x.ore.mese);
      let oreCarico = 0; for (let i = 0; i < q.length; i++) if (q[i] > 0) oreCarico++;
      if (!oreCarico) return { errore: "In questo comune, con questi dati, la macchina non serve mai." };
      const L = litriNecessari({ pmin: v.pmin, banda: v.banda, perOra: v.per_ora, minuti: v.minuti, minSbr: v.min_sbr, kwSbr: fr ? 0 : v.kw_sbr, caloSbr: v.calo_sbr, costruttore: v.litri_costr });
      const oggi = v.litri_chiuse + v.volano_c, manca = Math.max(0, L.serve - oggi), dopo = oggi + manca, acc = (l) => (c.perLitro ? (l > 0 ? c.perLitro / l / x.anni : Infinity) : 0), voci = [["accensioni ammesse in un'ora", L.accendi], ["marcia minima", L.marcia], ["sbrinamento", L.sbrina], ["minimo del costruttore", L.costruttore]];
      const comanda = voci.reduce((a, b) => (b[1] > a[1] ? b : a)), minuti = (kWh) => 60 * kWh, riga = (f, l) => { const e = B.CW * l / 1000 * v.banda, Q = f * v.pmin; return [minuti(e / (v.pmin - Q)), minuti(e / Q), B.accensioni(Q, v.pmin, l, v.banda)]; };
      const litri = [0.25, 0.5, 0.75, 1, 1.25, 1.5, 2, 2.5, 3, 4].map((k) => k * dopo), ordine = fr ? [4, 5, 6, 7, 8] : [8, 9, 10, 11, 0, 1, 2, 3, 4], mesi = v.stagione ? ordine.filter((k) => (fr ? ESTATE : INVERNO).includes(k + 1)) : [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11];
      const casi = [["oggi, testine chiuse", oggi], ["oggi, tutto aperto", v.litri_tutto + v.volano_c], ["con il volano, testine chiuse", dopo], ["con il volano, tutto aperto", v.litri_tutto + v.volano_c + manca]].filter(([, l]) => l > 0);
      return {
        frase: manca > 0.5 ? `Servono almeno ${fmt(L.serve)} litri sempre in circolo: ne mancano ${fmt(manca)}. Comanda la voce «${comanda[0]}».` : `I ${fmt(oggi)} litri sempre in circolo bastano: ne servono ${fmt(L.serve)}.`,
        cifre: [{ v: manca, u: "litri", et: "di volano da aggiungere" }, { v: c.ore / x.anni, u: "ore/anno", et: "sotto la potenza minima", nota: `il ${fmt(100 * c.ore / oreCarico)} % delle ore di servizio` }, { v: acc(oggi), u: "accensioni/anno", et: "con l'acqua di oggi, testine chiuse" }, { v: acc(dopo), u: "accensioni/anno", et: "con il volano, testine chiuse" }, { v: L.serve / v.pmin, dec: 1, u: "l/kW", et: "litri per kW di potenza minima" },
          ...(fin(v.perdita) ? [{ v: v.perdita * oreCarico / x.anni / 1000, u: "kWh/anno", et: "dispersi dal volano nelle ore di servizio" }] : [])],
        avvisi: [...(v.pmin >= picco ? [{ testo: "La potenza minima supera il carico massimo: la macchina va a cicli per tutta la stagione. È troppo grande, e nessun volano lo corregge.", grave: true }] : c.ore > 0.6 * oreCarico ? [{ testo: "La macchina sta sotto il minimo per più di metà delle ore: prima del volano valuta una taglia più piccola o una modulazione più bassa.", grave: true }] : []),
          { testo: "Un volano più grande dirada le accensioni, non le toglie: spariscono solo quando il carico supera la potenza minima." }, { testo: "Se il costruttore indica un tempo minimo fra fermata e riavvio, o litri minimi maggiori, vale il suo dato." }],
        grafici: [{ titolo: "Più litri, meno accensioni", tipo: "linee", x: litri, serie: [{ nome: "accensioni all'anno", y: litri.map(acc) }], assex: "acqua sempre in circolo [litri]", assey: "accensioni/anno", decx: 0, decy: 0 },
          { titolo: "Ore sotto la potenza minima, mese per mese", tipo: "barre", x: mesi.map((k) => MESI[k]), serie: [{ nome: "ore sotto il minimo", y: mesi.map((k) => c.oreMese[k] / x.anni) }], assey: "ore/mese" }],
        tabelle: [{ titolo: "Quanta acqua serve, e perché", testa: ["Motivo", "Litri in circolo"], dec: [null, 0], righe: voci.map(([n, l]) => [n, l || null]) },
          { titolo: "Accensioni in un anno", testa: ["Acqua in circolo", "Litri", "Accensioni all'anno", "Nell'ora peggiore"], dec: [null, 0, 0, 1], righe: casi.map(([n, l]) => [n, l, acc(l), v.pmin / (4 * B.CW * l / 1000 * v.banda)]), nota: "L'ora peggiore è quella con il carico pari a metà della potenza minima." },
          { titolo: `Quanto dura un ciclo con ${fmt(dopo)} litri`, testa: ["Carico", "Minuti accesa", "Minuti spenta", "Accensioni l'ora"], dec: [null, 0, 0, 1], righe: [0.25, 0.5, 0.75].map((f) => [`${fmt(100 * f)} % della potenza minima`, ...riga(f, dopo)]) }],
      };
    },
    metodo: ["Sotto la potenza minima la macchina va a cicli. L'acqua si scalda dei gradi indicati in 1,163 · V · ΔT / (Pmin − Q) ore e si raffredda in 1,163 · V · ΔT / Q ore, con V in m³. Le accensioni in un'ora sono Q · (Pmin − Q) / (1,163 · V · ΔT · Pmin) e si sommano su tutte le ore.",
      "Litri per le accensioni ammesse: 1.000 · Pmin / (4 · 1,163 · ΔT · accensioni l'ora), cioè il caso peggiore con il carico a metà del minimo. Litri per la marcia minima: potenza minima per il tempo, con carico quasi nullo. Litri per lo sbrinamento: potenza tolta all'acqua per la durata, diviso il calo ammesso.",
      "Vale il maggiore dei quattro. Dal totale si tolgono solo il volano che c'è già e l'acqua dei circuiti che restano aperti."],
    limiti: ["Acqua tutta mescolata e potenza minima costante: nella realtà cambia con l'aria esterna e con la temperatura dell'acqua.", "Il carico è in linea retta con la temperatura esterna: accensioni per acqua calda, termostati e programmi della macchina non ci sono."],
    fonti: [["Bilancio di energia dell'acqua in circolo", null]],
  };

  // ================================================================== 13. tubi e circolatori
  const rhoAcqua = (t) => 1000 * (1 - (t + 288.9414) / (508929.2 * (t + 68.12963)) * (t - 3.9863) ** 2);           // kg/m³
  const muAcqua = (t) => 2.414e-5 * 10 ** (247.8 / (t + 133.15));                                                   // Pa·s
  // fattore d'attrito di Darcy, formula esplicita di Churchill (1977): moto laminare, di passaggio e turbolento; rel = rugosità/diametro
  function attrito(re, rel) {
    if (!(re > 0)) return 0;
    const a = (2.457 * Math.log(1 / ((7 / re) ** 0.9 + 0.27 * rel))) ** 16, b = (37530 / re) ** 16;
    return 8 * ((8 / re) ** 12 + (a + b) ** -1.5) ** (1 / 12);
  }
  // tubo: lh [l/h], di e rug [mm], fluido { rho, mu } → velocità [m/s], Pa al metro, Reynolds
  function tubo(lh, di, rug, fl) {
    const d = di / 1000, v = lh / 3.6e6 / (Math.PI * d * d / 4), re = fl.rho * v * d / fl.mu, f = attrito(re, rug / di);
    return { v, re, f, paM: f / d * fl.rho * v * v / 2, dinamica: fl.rho * v * v / 2 };
  }
  const bisezione = (f, a, b) => { for (let i = 0; i < 60; i++) { const m = (a + b) / 2; if (f(m)) a = m; else b = m; } return (a + b) / 2; };   // f vera da a fino alla soglia
  const portataMax = (di, rug, fl, paMax, vMax) => bisezione((g) => { const t = tubo(g, di, rug, fl); return t.paM <= paMax && t.v <= vMax; }, 0, 3.6e6 * vMax * Math.PI * (di / 1000) ** 2 / 4 + 1);
  const diametroMin = (lh, rug, fl, paMax, vMax) => bisezione((d) => { const t = tubo(lh, d, rug, fl); return t.paM > paMax || t.v > vMax; }, 1, 2000);
  // superficie dell'isolante: de tubo e sp isolante [mm], lam [W/(m·K)], h [W/(m²·K)] → °C, W/m presi dall'acqua
  function isolante(ta, tw, de, sp, lam, h) {
    const r1 = de / 2000, r2 = r1 + sp / 1000, Ri = Math.log(r2 / r1) / (2 * Math.PI * lam), Re = 1 / (2 * Math.PI * r2 * h);
    return { ts: ta - (ta - tw) * Re / (Ri + Re), wm: (ta - tw) / (Ri + Re) };
  }
  const spessoreMin = (ta, tw, de, lam, h, tr) => (tw >= tr ? 0 : tr >= ta ? Infinity : bisezione((s) => isolante(ta, tw, de, s, lam, h).ts < tr, 0, 500));
  const RUG = { liscio: 0.0015, multistrato: 0.007, acciaio: 0.045, vecchio: 0.2 };
  const tubi = {
    n: 13, id: "tubi", titolo: "Tubi e circolatori esistenti",
    domanda: "I tubi e il circolatore che ci sono già portano tutta l'acqua che serve a una pompa di calore?",
    gruppi: [
      { titolo: "Uso", campi: [USO, N("dt", "Salto d'acqua con la pompa di calore [K]", 5, 2, 20, 1), N("dt_prima", "Salto d'acqua con la caldaia [K]", 20, 5, 40, 1, { se: CALDO }), N("t_acqua", "Temperatura media dell'acqua [°C]", 40, 20, 90, 0, { se: CALDO }), N("t_fredda", "Acqua fredda di mandata [°C]", 7, 3, 22, 0, { se: FREDDO })] },
      { titolo: "Percorso", nota: "Scrivi i tratti uno dopo l'altro, dalla macchina al terminale più lontano. I metri sono andata più ritorno. Curve, raccordi e valvole: somma dei loro coefficienti (circa 1 per una curva stretta, 2–10 per una valvola).",
        campi: [S("materiale", "Tubo", [["liscio", "Rame"], ["multistrato", "Plastica o multistrato"], ["acciaio", "Acciaio"], ["vecchio", "Acciaio vecchio e incrostato"]], "multistrato"),
          R("tratti", "Tratti in fila", [{ k: "nome", et: "Tratto", tipo: "testo" }, { k: "kw", et: "Potenza [kW]", min: 0.05, max: 5000, dec: 2 }, { k: "di", et: "Diametro interno [mm]", min: 4, max: 600, dec: 1 }, { k: "de", et: "Diametro esterno [mm]", min: 5, max: 650, dec: 1 }, { k: "m", et: "Metri, andata e ritorno", min: 0.1, max: 2000, dec: 1 }, { k: "z", et: "Curve e valvole [coefficiente]", min: 0, max: 200, dec: 1 }],
            [["dorsale", 10, 26, 32, 20, 10], ["piano", 5, 20, 26, 16, 8], ["stacco", 1.5, 16, 20, 12, 12]], { max: 30 })] },
      { titolo: "Limiti e circolatore", nota: "I due limiti sono scelte di progetto, non obblighi: più sono alti, più il circolatore consuma e il tubo si sente.",
        campi: [N("pa_max", "Perdita massima al metro [Pa/m]", 250, 50, 1000, 0), N("v_max", "Velocità massima [m/s]", 1, 0.3, 3, 1), N("altro", "Terminale, valvola e macchina [kPa]", 20, 0, 200, 1), N("prevalenza", "Prevalenza del circolatore a quella portata [m]", 5, 0.5, 60, 1, { facoltativo: true }), N("rend", "Rendimento del circolatore [%]", 35, 5, 85, 0), N("ore", "Ore di funzionamento all'anno", 3000, 0, 8760, 0)] },
      { titolo: "Isolamento per il freddo", se: FREDDO, campi: [N("t_amb", "Aria intorno al tubo [°C]", 28, 10, 45, 1), N("ur_amb", "Umidità intorno al tubo [%]", 60, 10, 98, 0), N("sp", "Spessore dell'isolante [mm]", 9, 0, 100, 0), N("lam", "Conducibilità dell'isolante [W/(m·K)]", 0.04, 0.015, 0.1, 3), N("h", "Scambio con l'aria ferma [W/(m²·K)]", 8, 3, 15, 1)] },
    ],
    calcola(v) {
      const fr = v.uso === "freddo", tr = v.tratti; if (!tr.length) return { errore: "Scrivi almeno un tratto di tubo." };
      const storto = tr.find((r) => r.de <= r.di); if (storto) return { errore: `Tratto «${storto.nome || "senza nome"}»: il diametro esterno deve superare quello interno.` };
      const tm = fr ? v.t_fredda + v.dt / 2 : v.t_acqua, fl = { rho: rhoAcqua(tm), mu: muAcqua(tm) }, rug = RUG[v.materiale], metri = (pa) => pa / 9806.65;
      const righe = tr.map((r, i) => { const lh = 1000 * B.portata(r.kw, v.dt), t = tubo(lh, r.di, rug, fl), g = portataMax(r.di, rug, fl, v.pa_max, v.v_max) / 1000, lp = 1000 * B.portata(r.kw, v.dt_prima), p = tubo(lp, r.di, rug, fl);
        return { nome: r.nome || `tratto ${i + 1}`, r, lh, t, g, kwMax: B.potenza(g, v.dt), dMin: diametroMin(lh, rug, fl, v.pa_max, v.v_max), dp: t.paM * r.m + r.z * t.dinamica, lp, p, dpPrima: p.paM * r.m + r.z * p.dinamica, passa: t.paM <= v.pa_max && t.v <= v.v_max }; });
      const dp = righe.reduce((s, y) => s + y.dp, 0), serve = metri(dp + 1000 * v.altro), gMax = Math.max(...righe.map((y) => y.lh)) / 1000, kw = B.pompaKW(gMax, serve, v.rend / 100), stretti = righe.filter((y) => !y.passa);
      const gPrima = Math.max(...righe.map((y) => y.lp)) / 1000, prima = metri(righe.reduce((s, y) => s + y.dpPrima, 0) + 1000 * v.altro * (gPrima / gMax) ** 2), basta = !fin(v.prevalenza) || v.prevalenza >= serve;
      let gelo = null;
      if (fr) { const ru = P.tRugiada(P.xDaUR(v.t_amb, v.ur_amb, 101325), 101325); gelo = { ru, righe: righe.map((y) => { const i = isolante(v.t_amb, v.t_fredda, y.r.de, v.sp, v.lam, v.h); return { nome: y.nome, ...i, min: spessoreMin(v.t_amb, v.t_fredda, y.r.de, v.lam, v.h, ru), calore: i.wm * y.r.m }; }) }; }
      const bagnati = gelo ? gelo.righe.filter((y) => y.ts < gelo.ru) : [];
      return {
        frase: stretti.length ? `${stretti.length === 1 ? "Un tratto è stretto" : `${fmt(stretti.length)} tratti sono stretti`}: ${stretti.map((y) => y.nome).join(", ")}. ${!basta ? "E il circolatore non basta." : stretti.length < righe.length ? "Il resto del percorso va bene." : "Il circolatore invece basta."}` : basta ? "I tubi portano l'acqua che serve dentro i limiti scelti." : "I tubi vanno bene, ma il circolatore non ha abbastanza prevalenza.",
        cifre: [{ v: gMax * 1000, u: "l/h", et: "di acqua nel tratto più carico", ...(fr ? {} : { nota: `con la caldaia erano ${fmt(gPrima * 1000)}` }) }, { v: serve, dec: 1, u: "m", et: "di prevalenza che serve", ...(fr ? {} : { nota: `con la caldaia ${fmt(prima, 1)}` }) }, { v: 1000 * kw, u: "W", et: "elettrici del circolatore" }, { v: kw * v.ore, u: "kWh/anno", et: "consumati dal circolatore" },
          ...(gelo ? [{ v: Math.max(...gelo.righe.map((y) => y.min)), dec: 1, u: "mm", et: "di isolante per non gocciolare", nota: `rugiada a ${fmt(gelo.ru, 1)} °C` }] : [])],
        avvisi: [...(basta ? [] : [{ testo: `Servono ${fmt(serve, 1)} m e il circolatore ne dà ${fmt(v.prevalenza, 1)}: la portata vera sarà più bassa. Cambia circolatore, allarga i tratti stretti o separa i circuiti.`, grave: true }]), ...(bagnati.length ? [{ testo: `L'isolante gocciola su: ${bagnati.map((y) => y.nome).join(", ")}. Serve più spessore, continuo e chiuso al vapore anche su curve e valvole.`, grave: true }] : []),
          ...(fr ? [{ testo: "Per il freddo servono anche lo scarico della condensa e la corrente a ogni ventilconvettore. I radiatori non vanno usati: gocciolano." }] : []), { testo: "Leggi la prevalenza del circolatore sulla sua curva alla portata nuova, non il valore massimo di targa." }],
        grafici: [{ titolo: "Perdita al metro, tratto per tratto", tipo: "barre", x: righe.map((y) => y.nome), serie: [{ nome: `salto di ${fmt(v.dt, 0)} K`, y: righe.map((y) => y.t.paM), colore: 1 }, ...(fr ? [] : [{ nome: `caldaia, salto di ${fmt(v.dt_prima, 0)} K`, y: righe.map((y) => y.p.paM), colore: 2 }])], assey: "Pa/m" }],
        tabelle: [{ titolo: "Tratto per tratto", testa: ["Tratto", "Portata [l/h]", "Velocità [m/s]", "Perdita [Pa/m]", "Perdita totale [kPa]", "Potenza massima [kW]", "Diametro interno minimo [mm]", "Esito"], dec: [null, 0, 2, 0, 1, 1, 1], righe: righe.map((y) => [y.nome, y.lh, y.t.v, y.t.paM, y.dp / 1000, y.kwMax, y.dMin, y.passa ? "va bene" : "stretto"]), nota: "Potenza massima: quella che il tubo porta restando dentro i due limiti." },
          { titolo: "Quanti kW porta ogni tubo secondo il salto d'acqua", testa: ["Tratto", "5 K", "7 K", "10 K", "15 K"], dec: [null, 1, 1, 1, 1], righe: righe.map((y) => [y.nome, ...[5, 7, 10, 15].map((d) => B.potenza(y.g, d))]) },
          ...(gelo ? [{ titolo: "Isolamento per il freddo", testa: ["Tratto", "Superficie [°C]", "Margine sulla rugiada [K]", "Spessore minimo [mm]", "Calore preso [W]"], dec: [null, 1, 1, 1, 0], righe: gelo.righe.map((y) => [y.nome, y.ts, y.ts - gelo.ru, y.min, y.calore]), nota: "Lo spessore minimo porta la superficie alla temperatura di rugiada: aggiungi un margine." }] : [])],
      };
    },
    metodo: ["Portata = potenza / (1,163 · salto d'acqua). A pari potenza, con 5 K invece di 20 K serve quattro volte l'acqua e la perdita di carico cresce di circa dodici volte.",
      "Perdita al metro con Darcy-Weisbach: f / d · ρ · v² / 2. Il fattore d'attrito f viene dalla formula esplicita di Churchill, che vale per moto laminare e turbolento. Curve e valvole: coefficiente · ρ · v² / 2. Densità e viscosità sono quelle dell'acqua alla temperatura media.",
      "Le perdite dei tratti in fila si sommano a quelle del terminale e della macchina: il totale è la prevalenza. Potenza del circolatore = portata · metri / (367 · rendimento).",
      "Isolante: la sua superficie sta fra la temperatura dell'aria e quella dell'acqua, secondo la resistenza dell'isolante e quella dell'aria ferma. Gocciola se scende sotto la rugiada dell'aria intorno."],
    limiti: ["Rugosità dei tubi: ipotesi di EuGEnio (rame 0,0015 mm, plastica 0,007, acciaio 0,045, acciaio vecchio 0,2). In un impianto vecchio i depositi possono stringere il passaggio: conta il diametro libero.", "I raccordi del multistrato possono pesare più del tubo: usa i coefficienti del costruttore."],
    fonti: [["S. W. Churchill, Friction-factor equation spans all fluid-flow regimes, Chemical Engineering 84 (1977)", null], ["Bilancio di energia e equazione di Darcy-Weisbach", null]],
  };

  // ================================================================== 14. miscelazione fra primario e secondario
  // quattro temperature: tp1, tp2 mandata e ritorno della macchina; ts1, ts2 mandata e ritorno dell'impianto; eT errore di una sonda [K]
  function diagnosi(o) {
    const dp = o.tp1 - o.tp2, ds = o.ts1 - o.ts2, segno = dp >= 0 ? 1 : -1, r = dp / ds;             // r = portata secondaria / primaria
    const attesa = r > 1 ? (o.tp1 + (r - 1) * o.ts2) / r : o.tp1, persi = segno * (o.tp1 - o.ts1), bilancio = segno * (o.tp1 - attesa), interni = segno * (attesa - o.ts1);
    const errR = r * Math.SQRT2 * o.eT * Math.hypot(1 / dp, 1 / ds), errInt = Math.SQRT2 * o.eT / Math.max(1, r);
    return { r, attesa, persi, bilancio, interni, errR, errInt, esito: interni > 1.5 * errInt ? "interna" : interni < -1.5 * errInt ? "incoerente" : r > 1 + errR ? "portata" : "buono" };
  }
  // costo dei gradi persi: q [kW per ora], k [K persi per kW di carico], fissi [K persi sempre], resa(te, tw) e acqua(te) = temperatura che serve all'impianto
  function costoMiscela(t, q, k, segno, resa, acqua, fissi = 0) {
    let senza = 0, con = 0, calore = 0; for (let i = 0; i < t.length; i++) { if (!(q[i] > 0)) continue; const tw = acqua(t[i]); calore += q[i]; senza += q[i] / resa(t[i], tw); con += q[i] / resa(t[i], tw + segno * (fissi + k * q[i])); } return { senza, con, extra: con - senza, calore };
  }
  const PORTATE = (v) => v.modo === "portate", MISURE = (v) => v.modo === "misure", GRADI = (v) => v.modo === "gradi", NO_PORTATE = (v) => v.modo !== "portate";
  const miscela = {
    n: 14, id: "miscela", titolo: "Miscelazione primario e secondario", clima: true,
    domanda: "Quanti gradi si perdono nel separatore o nel serbatoio a quattro attacchi, e quanta elettricità costano in un anno.",
    gruppi: [
      { titolo: "Che cosa sai", campi: [USO, S("modo", "Dati che hai", [["portate", "Portate di progetto"], ["misure", "Quattro temperature misurate"], ["gradi", "Solo i gradi persi"]], "portate")] },
      { titolo: "Portate", se: PORTATE, nota: "Il primario è il circuito della macchina, il secondario quello dell'impianto. Le temperature sono quelle a pieno carico.",
        campi: [N("gp", "Portata del primario [m³/h]", 1.7, 0.05, 5000, 2), N("gs", "Portata del secondario [m³/h]", 3, 0.05, 5000, 2), N("tm", "Mandata della macchina [°C]", 40, 20, 80, 1, { se: CALDO }), N("tr", "Ritorno dall'impianto [°C]", 35, 15, 75, 1, { se: CALDO }), N("tm_f", "Mandata della macchina [°C]", 7, 3, 22, 1, { se: FREDDO }), N("tr_f", "Ritorno dall'impianto [°C]", 12, 5, 30, 1, { se: FREDDO })] },
      { titolo: "Temperature misurate", se: MISURE, nota: "Misura a regime, con la macchina accesa da almeno un quarto d'ora e le quattro sonde confrontate fra loro.",
        campi: [N("tp1", "Mandata della macchina [°C]", 40, 20, 80, 1, { se: CALDO }), N("tp2", "Ritorno alla macchina [°C]", 35.6, 15, 75, 1, { se: CALDO }), N("ts1", "Mandata all'impianto [°C]", 36.4, 15, 80, 1, { se: CALDO }), N("ts2", "Ritorno dall'impianto [°C]", 34, 15, 75, 1, { se: CALDO }),
          N("tp1_f", "Mandata della macchina [°C]", 7, 3, 25, 1, { se: FREDDO }), N("tp2_f", "Ritorno alla macchina [°C]", 12, 3, 35, 1, { se: FREDDO }), N("ts1_f", "Mandata all'impianto [°C]", 10, 3, 30, 1, { se: FREDDO }), N("ts2_f", "Ritorno dall'impianto [°C]", 12, 3, 35, 1, { se: FREDDO }),
          N("err", "Errore di ogni sonda [K]", 0.3, 0.05, 2, 2), N("kw_mis", "Potenza durante la misura [kW]", 8, 0.1, 20000, 1)] },
      { titolo: "Gradi persi", se: GRADI, nota: "Con due circuiti la macchina segue quello che vuole l'acqua più spinta: per l'altro circuito la differenza di mandata è tutta persa.", campi: [N("gradi", "Gradi fra macchina e impianto [K]", 5, 0, 30, 1)] },
      { titolo: "Che cosa serve all'impianto", se: NO_PORTATE, campi: [N("serve", "Mandata che serve con il freddo di progetto [°C]", 40, 28, 75, 1, { se: CALDO }), N("serve_f", "Mandata che serve d'estate [°C]", 10, 4, 24, 1, { se: FREDDO }), N("picco", "Potenza massima nell'anno [kW]", 10, 0.1, 20000, 1)] },
      { titolo: "Anno", campi: [N("cop", "COP di targa a 7/35", 4.3, 1.5, 8, 2, { se: CALDO }), N("t_progetto", "T esterna di progetto [°C]", -5, -30, 10, 1, { se: CALDO }), N("t_zero", "Sopra questa T non serve calore [°C]", 16, 5, 25, 1, { se: CALDO }),
        N("eer", "EER di targa a 35/7", 3.1, 1.5, 8, 2, { se: FREDDO }), N("t_progetto_f", "T esterna di progetto [°C]", 34, 24, 48, 1, { se: FREDDO }), N("t_zero_f", "Sotto questa T non serve freddo [°C]", 20, 5, 32, 1, { se: FREDDO }), euroKwh()] },
    ],
    calcola(v, x) {
      const fr = v.uso === "freddo", mis = v.modo === "misure", noti = v.modo === "gradi", seg = fr ? -1 : 1, g = (k) => v[fr ? `${k}_f` : k], tp = g("t_progetto"), t0 = g("t_zero");
      if (Math.abs(tp - t0) < 2 || (tp > t0) !== fr) return { errore: "La temperatura di progetto e quella di carico nullo devono distare almeno 2 °C, nel verso giusto." };
      const caldaPiu = fr ? "più fredda" : "più calda"; let d = null, r = null, persi, kwRif, picco, serve, T, gp = null, gs = null;
      if (mis) {
        const o = { tp1: g("tp1"), tp2: g("tp2"), ts1: g("ts1"), ts2: g("ts2"), eT: v.err };
        if (seg * (o.tp1 - o.tp2) < 0.5 || seg * (o.ts1 - o.ts2) < 0.5) return { errore: `In ${fr ? "raffrescamento" : "riscaldamento"} ogni mandata deve essere ${caldaPiu} del suo ritorno di almeno 0,5 °C: controlla di non avere scambiato le sonde.` };
        d = diagnosi(o); r = d.r; persi = Math.max(0, d.persi); kwRif = v.kw_mis; picco = v.picco; gp = B.portata(kwRif, Math.abs(o.tp1 - o.tp2)); gs = B.portata(kwRif, Math.abs(o.ts1 - o.ts2)); serve = g("serve"); T = o;
      } else if (noti) {
        persi = v.gradi; kwRif = picco = v.picco; serve = g("serve"); T = { ts1: serve };
      } else {
        const tm = g("tm"), tr = g("tr"); if (seg * (tm - tr) < 0.5) return { errore: `In ${fr ? "raffrescamento" : "riscaldamento"} la mandata della macchina deve essere ${caldaPiu} del ritorno di almeno 0,5 °C.` };
        const m = B.miscela(v.gp, v.gs, tm, tr); gp = v.gp; gs = v.gs; r = gs / gp; persi = m.persi; serve = m.mandata; kwRif = picco = B.potenza(gs, Math.abs(m.mandata - tr)); T = { tp1: tm, tp2: m.ritorno, ts1: m.mandata, ts2: tr };
      }
      const t = x.serie.t, q = B.carico(t, x.ore, { picco, tProgetto: tp, tZero: t0, mesi: fr ? ESTATE : INVERNO }), mac = fr ? B.frigo({ eer: v.eer, tw: 7, ts: 35, fonte: "aria" }) : B.pompa({ cop: v.cop, ts: 7, tw: 35 });
      const resa = fr ? mac.eer : mac.cop, acqua = fr ? () => serve : (te) => B.curvaAcqua(te, { mandata: Math.max(28, serve), tProgetto: tp }), costo = (k, fissi) => costoMiscela(t, q, k, seg, resa, acqua, fissi), c = noti ? costo(0, persi) : costo(persi / kwRif);
      if (!(c.calore > 0)) return { errore: "In questo comune, con questi dati, la macchina non serve mai." };
      const a = x.anni, rapporti = noti ? [] : [1, 1.25, 1.5, 1.75, 2, 2.5, 3, 4], scala = noti ? [0, 1, 2, 3, 4, 5, 6, 8, 10] : [], perGrado = scala.map((y) => costo(0, y)), curva = rapporti.map((y) => { const k = (1 - 1 / y) / (B.CW * gp); return { persi: k * picco, kwh: costo(k).extra / a }; });
      const testi = { portata: "Il secondario prende più acqua del primario: la differenza torna indietro dall'impianto e si mescola.", interna: "Si perde più di quanto spieghino le portate: dentro il serbatoio o il separatore l'acqua passa da un lato all'altro. Controlla attacchi invertiti, valvole di ritegno e by-pass aperti.", incoerente: "I bilanci non chiudono: c'è una sonda fuori posto, oppure un altro generatore o un'altra utenza in mezzo.", buono: "Non c'è miscelazione che si veda con queste sonde." };
      return {
        frase: persi > 0.05 ? `All'impianto l'acqua arriva ${fmt(persi, 1)} °C ${fr ? "più calda" : "più fredda"}: per compensare, la macchina consuma circa ${fmt(c.extra / a)} kWh in più all'anno.` : noti ? "Con zero gradi persi non c'è costo." : "Nessun grado perso in mandata: il primario porta almeno tanta acqua quanto il secondario.",
        cifre: [{ v: persi, dec: 1, u: "K", et: noti ? "persi in tutte le ore" : mis ? "persi durante la misura" : "persi a pieno carico" }, ...(noti ? [] : [{ v: r, dec: 2, et: "portata secondaria / primaria", ...(mis ? { nota: `± ${fmt(d.errR, 2)} per l'errore delle sonde` } : {}) }]), { v: c.extra / a, u: "kWh/anno", et: "di elettricità in più" }, { v: 100 * c.extra / c.senza, dec: 1, u: "%", et: "in più sul consumo della macchina" }, { v: c.calore / c.con, dec: 2, et: `${fr ? "EER" : "COP"} medio con i gradi persi`, nota: `${fmt(c.calore / c.senza, 2)} senza` }, ...(noti ? [] : [{ v: gp, dec: 2, u: "m³/h", et: "portata secondaria da non superare" }]), ...soldi(c.extra / a, v.prezzo)],
        avvisi: [...(d ? [{ testo: testi[d.esito], grave: d.esito === "interna" || d.esito === "incoerente" }] : noti ? [] : r > 1 ? [{ testo: testi.portata }] : r < 1 ? [{ testo: `Il primario porta più acqua del secondario: alla macchina torna acqua a ${fmt(T.tp2, 1)} °C invece di ${fmt(T.ts2, 1)} °C, e si spegne prima.` }] : []),
          ...(fr && T.ts1 > 9.5 ? [{ testo: `Con acqua a ${fmt(T.ts1, 1)} °C le batterie tolgono meno umidità: verifica la resa latente prima di abbassare ancora la mandata.`, grave: true }] : []), ...(noti || r > 1 + (d ? d.errR : 0) ? [{ testo: "Rimedi: abbassa la portata del secondario fino a quella del primario, oppure alza quella del primario se la macchina lo permette, o metti il serbatoio in serie sul ritorno." }] : []), ...(mis || noti ? [] : [{ testo: "È il minimo: in un serbatoio vero si aggiunge il rimescolamento interno. Si vede solo misurando le quattro temperature." }])],
        grafici: noti ? [{ titolo: "Quanto costa ogni grado perso", tipo: "linee", x: scala, serie: [{ nome: "elettricità in più", y: perGrado.map((y) => y.extra / a), colore: 2 }], assex: "gradi persi [K]", assey: "kWh/anno", decx: 0 }] : [{ titolo: "Più acqua al secondario, più gradi persi", tipo: "linee", x: rapporti, serie: [{ nome: "gradi persi a pieno carico", y: curva.map((y) => y.persi) }], assex: "portata secondaria / primaria", assey: "K" }, { titolo: "Elettricità in più all'anno", tipo: "linee", x: rapporti, serie: [{ nome: "elettricità in più", y: curva.map((y) => y.kwh), colore: 2 }], assex: "portata secondaria / primaria", assey: "kWh/anno" }],
        tabelle: noti ? [{ titolo: "Quanto costa ogni grado perso", testa: ["Gradi persi [K]", "Elettricità in più [kWh/anno]", "In più [%]", `${fr ? "EER" : "COP"} medio`], dec: [0, 0, 1, 2], righe: scala.map((y, i) => [y, perGrado[i].extra / a, 100 * perGrado[i].extra / c.senza, perGrado[i].calore / perGrado[i].con]) }] : [{ titolo: "Le quattro temperature", testa: ["Circuito", "Mandata [°C]", "Ritorno [°C]", "Salto [K]", "Portata [m³/h]"], dec: [null, 1, 1, 1, 2], righe: [["macchina (primario)", T.tp1, T.tp2, Math.abs(T.tp1 - T.tp2), gp], ["impianto (secondario)", T.ts1, T.ts2, Math.abs(T.ts1 - T.ts2), gs]], ...(mis ? { nota: "Portate ricavate dalla potenza che hai scritto." } : {}) },
          ...(d ? [{ titolo: "Da dove vengono i gradi persi", testa: ["Causa", "K"], dec: [null, 2], righe: [["portata del secondario maggiore di quella del primario", d.bilancio], ["rimescolamento interno", d.interni], ["incertezza del rimescolamento (±)", d.errInt]] }] : []),
          { titolo: "Se cambi la portata del secondario", testa: ["Secondaria / primaria", "Portata secondaria [m³/h]", "Gradi persi a pieno carico", "Elettricità in più [kWh/anno]"], dec: [2, 2, 1, 0], righe: rapporti.map((y, i) => [y, y * gp, curva[i].persi, curva[i].kwh]), nota: "Solo effetto delle portate, senza rimescolamento interno." }],
      };
    },
    metodo: ["Se il secondario (Gs) porta più acqua del primario (Gp), la mandata all'impianto è (Gp · mandata della macchina + (Gs − Gp) · ritorno) / Gs. Se ne porta meno, la mandata non cambia, ma il ritorno alla macchina si mescola con la mandata.",
      "Dalle temperature: Gs / Gp = salto del primario / salto del secondario. La mandata attesa viene dalla formula sopra. Quello che manca ancora è rimescolamento interno, se supera l'errore delle sonde.",
      "Costo: per ogni ora si confronta la macchina che fa direttamente l'acqua richiesta con quella che la fa più spinta dei gradi persi. A portate fisse i gradi persi crescono con il carico; se scrivi solo i gradi persi, restano uguali in tutte le ore. La resa segue il ciclo di Carnot tarato sul dato di targa; in riscaldamento la mandata segue il freddo esterno."],
    limiti: ["Portate costanti tutto l'anno. Riscaldamento contato da ottobre ad aprile, raffrescamento da maggio a settembre.", "Brina, carico parziale e pompe non ci sono: il conto isola il solo effetto della temperatura."],
    fonti: [["Bilancio di energia e di massa sul nodo di miscela", null]],
  };

  // ================================================================== 15. pannelli radianti d'estate
  const H_RAD = 4 * 0.9 * 5.67e-8 * 297 ** 3, H_CONV = { pavimento: 1.5, soffitto: 5.5 }, T_TARGA = 26, UR_TARGA = 60, T_BATT = 10;
  const resaPannello = (top, tw, salto, h, riv) => Math.max(0, (top - tw - salto / 2) / (1 / h + riv));                  // W/m²
  // un'ora di bilancio del vapore nell'aria del locale. s = { m: kg d'aria secca, k, g: kg/h dalle persone }, n ricambi/h, cap kg/h, xt = umidità voluta
  function oraVapore(x, xe, n, s, cap, xt, ore = 1) {
    const e = Math.exp(-n * ore / s.k), b = s.m * n / (1 - e), libera = xe + s.g / (s.m * n), fine = libera + (x - libera) * e, d = Math.max(0, Math.min(cap, (fine - xt) * b));
    return { x: fine - d / b, d };                                                                        // d in kg/h, costante nell'ora
  }
  const capDeum = (litriG, x, p) => { const b = P.xSat(T_BATT, p), r = P.xDaUR(T_TARGA, UR_TARGA, p); return litriG / 24 * Math.max(0, Math.min(1.2, (x - b) / (r - b))); };
  const inFascia = (h, da, a) => (da === a ? false : da < a ? h >= da && h < a : h >= da || h < a);
  // o = { t, ur, p, ore, top, tw, salto, margine, minima, h, riv, picco [W/m²], tProgetto, tZero, aria (s), n, nFin, da, a, deum [l/giorno] }
  function simulaRadiante(o) {
    const { t, ur, p, ore } = o, soglie = []; for (let s = 10; s <= 26; s++) soglie.push(s);
    const tab = new Float64Array(3001); for (let i = 1; i <= 3000; i++) tab[i] = P.tRugiada(i * 1e-5, p); tab[0] = tab[1];
    const rug = (x) => { const k = Math.max(1, Math.min(2999, x * 1e5)), i = Math.floor(k); return tab[i] + (tab[i + 1] - tab[i]) * (k - i); };
    const xt = P.xSat(Math.max(o.tw, o.minima) - o.margine, p), bloccoMese = new Float64Array(12), oltre = new Float64Array(soglie.length); let x = null, oreC = 0, blocco = 0, resa = 0, carico = 0, coperto = 0, acqua = 0, oreS = 0, max24 = 0, g24 = 0, giorno = -1;
    for (let i = 0; i < t.length; i++) {
      const m = ore.mese[i]; if (m < 5 || m > 9) { x = null; continue; } if (!fin(t[i]) || !(ur[i] >= 0)) continue;
      const xe = P.xDaUR(t[i], Math.min(100, ur[i]), p); if (x === null) x = xe;
      const s = oraVapore(x, xe, inFascia(ore.ora[i], o.da, o.a) ? Math.max(o.n, o.nFin) : o.n, o.aria, o.deum > 0 ? capDeum(o.deum, x, p) : 0, xt); x = s.x; acqua += s.d; oreS++;
      const g = Math.floor(i / 24); if (g !== giorno) { giorno = g; g24 = 0; } g24 += s.d; if (g24 > max24) max24 = g24;
      const q = Math.max(0, Math.min(1.5, (t[i] - o.tZero) / (o.tProgetto - o.tZero))) * o.picco; if (!(q > 0)) continue;
      const limite = rug(x) + o.margine, tw = Math.max(o.tw, o.minima, limite), r = resaPannello(o.top, tw, o.salto, o.h, o.riv);
      oreC++; if (limite > Math.max(o.tw, o.minima) + 0.05) { blocco++; bloccoMese[m - 1]++; } for (let j = 0; j < soglie.length; j++) if (limite > soglie[j]) oltre[j]++;
      resa += r; carico += q; coperto += Math.min(q, r);
    }
    return { oreC, blocco, bloccoMese, soglie, oltre, resa: oreC ? resa / oreC : 0, copre: carico ? coperto / carico : 1, acqua, oreS, max24 };
  }
  // ore di solo deumidificatore per scendere da x0 a xt, aria esterna costante xe
  function asciuga(x0, xe, n, s, litriG, xt, p) { let x = x0; for (let h = 0; h < 240; h += 0.1) { if (x <= xt) return h; x = oraVapore(x, xe, n, s, capDeum(litriG, x, p), 0, 0.1).x; } return Infinity; }
  const radiante = {
    n: 15, id: "radiante", titolo: "Pannelli radianti d'estate", clima: true,
    domanda: "A che temperatura puoi mandare l'acqua nei pannelli senza fare condensa, e quanto freddo danno davvero.",
    gruppi: [
      { titolo: "Locale", nota: "I materiali e gli arredi assorbono vapore e rallentano i cambi: 1 vuol dire solo aria, 2 o più un locale arredato. È un'ipotesi da tarare.",
        campi: [N("sup", "Superficie [m²]", 100, 5, 20000, 0), N("alt", "Altezza [m]", 2.7, 2, 12, 1), N("persone", "Persone presenti, media sulle 24 ore", 3, 0, 5000, 1), N("vapore", "Vapore di ogni persona [g/h]", 60, 20, 300, 0), N("ric", "Ricambi d'aria a finestre chiuse [volumi/h]", 0.3, 0.05, 10, 2), N("inerzia", "Effetto di arredi e materiali [volte]", 2, 1, 20, 1)] },
      { titolo: "Finestre aperte", campi: [N("da", "Dalle ore", 7, 0, 24, 0), N("a", "Alle ore", 9, 0, 24, 0), N("ric_fin", "Ricambi con le finestre aperte [volumi/h]", 3, 0.05, 30, 1)] },
      { titolo: "Pannelli", campi: [S("tipo", "Dove sono", [["pavimento", "Pavimento"], ["soffitto", "Soffitto"]], "pavimento"), N("t_int", "Temperatura nel locale [°C]", 26, 22, 30, 1), N("tw", "Mandata voluta [°C]", 18, 10, 24, 1), N("salto", "Salto d'acqua [K]", 3, 1, 8, 1), N("riv", "Resistenza di tubi e rivestimento [m²K/W]", 0.1, 0, 0.5, 2), N("margine", "Margine sulla rugiada [K]", 2, 0, 5, 1), N("minima", "Mandata più bassa della macchina [°C]", 7, 3, 20, 0)] },
      { titolo: "Calore da togliere", campi: [N("picco", "Con il caldo di progetto [W/m²]", 30, 3, 300, 0), N("t_progetto", "T esterna di progetto [°C]", 34, 24, 48, 1), N("t_zero", "Sotto questa T non serve freddo [°C]", 22, 10, 32, 1)] },
      { titolo: "Deumidificatore", nota: "Litri al giorno a 26 °C e 60 %: se la scheda li dà a 30 °C e 80 %, sono molti di più di quelli veri. Con aria più secca la resa cala.", campi: [N("deum", "Acqua tolta al giorno [litri]", 30, 0, 20000, 0)] },
    ],
    calcola(v, x) {
      if (v.t_progetto < v.t_zero + 2) return { errore: "La temperatura esterna di progetto deve superare di almeno 2 °C quella sotto cui non serve freddo." };
      if (v.t_int <= v.tw + v.salto / 2) return { errore: "L'acqua deve essere più fredda del locale: abbassa la mandata o il salto." };
      const { t, ur, p } = x.serie, aria = { m: 1.16 * v.sup * v.alt, k: v.inerzia, g: v.persone * v.vapore / 1000 }, h = H_RAD + H_CONV[v.tipo];
      const o = { t, ur, p, ore: x.ore, top: v.t_int, tw: v.tw, salto: v.salto, margine: v.margine, minima: v.minima, h, riv: v.riv, picco: v.picco, tProgetto: v.t_progetto, tZero: v.t_zero, aria, n: v.ric, nFin: v.ric_fin, da: v.da, a: v.a, deum: v.deum };
      const chiuse = { da: 0, a: 0 }, casi = [["finestre come indicato, con deumidificatore", simulaRadiante(o)], ["finestre come indicato, senza deumidificatore", simulaRadiante({ ...o, deum: 0 })], ["finestre chiuse, con deumidificatore", simulaRadiante({ ...o, ...chiuse })], ["finestre chiuse, senza deumidificatore", simulaRadiante({ ...o, ...chiuse, deum: 0 })]], b = casi[0][1], s = casi[1][1], n = x.anni;
      if (!b.oreC) return { errore: "In questo comune, con questi dati, d'estate non serve mai raffrescare." };
      const esterna = []; for (let i = 0; i < t.length; i++) if ((x.ore.mese[i] === 7 || x.ore.mese[i] === 8) && ur[i] >= 0) esterna.push(P.xDaUR(t[i], Math.min(100, ur[i]), p));
      const effettiva = Math.max(v.tw, v.minima), xt = P.xSat(effettiva - v.margine, p), prima = [["giornata normale", 0.5], ["giornata umida", 0.9]].map(([nome, f]) => { const xe = B.quantile(esterna, f); return [nome, 1000 * xe, P.tRugiada(xe, p) + v.margine, asciuga(xe, xe, v.ric, aria, v.deum, xt, p)]; }), umida = prima[1][3];
      const piena = resaPannello(v.t_int, effettiva, v.salto, h, v.riv), ms = [4, 5, 6, 7, 8], mandate = [14, 16, 18, 20, 22, 24].filter((y) => y + v.salto / 2 < v.t_int);
      return {
        frase: b.blocco ? `A ${x.comune} l'acqua a ${fmt(effettiva, 1)} °C è troppo vicina alla rugiada, o sotto, per ${fmt(b.blocco / n)} ore l'anno su ${fmt(b.oreC / n)} di raffrescamento${v.deum > 0 ? `; senza deumidificatore sarebbero ${fmt(s.blocco / n)}` : ""}.` : `${v.deum > 0 && s.blocco ? "Con il deumidificatore indicato puoi" : "Puoi"} mandare acqua a ${fmt(effettiva, 1)} °C in tutte le ${fmt(b.oreC / n)} ore di raffrescamento${!(v.deum > 0) ? "" : s.blocco ? `. Senza, non potresti per ${fmt(s.blocco / n)} ore` : ", anche senza deumidificatore"}.`,
        cifre: [{ v: b.blocco / n, u: "ore/anno", et: `senza poter mandare ${fmt(effettiva, 1)} °C` }, { v: b.resa, dec: 1, u: "W/m²", et: "resa media dei pannelli", nota: `${fmt(piena, 1)} con la mandata voluta` }, { v: 100 * b.copre, u: "%", et: "del calore da togliere coperto" }, { v: b.oreS ? b.acqua / b.oreS * 24 : 0, dec: 1, u: "litri/giorno", et: "tolti in media, maggio–settembre", nota: `al massimo ${fmt(b.max24, 1)}` }, { v: umida, dec: 1, u: "ore", et: "di solo deumidificatore dopo un'assenza, in una giornata umida" }],
        avvisi: [...(b.copre < 0.9 ? [{ testo: `I pannelli coprono solo il ${fmt(100 * b.copre)} % del calore: serve un altro terminale, oppure meno sole e meno aria calda in ingresso.`, grave: true }] : []), ...(umida === Infinity ? [{ testo: !(v.deum > 0) ? "Senza deumidificatore, dopo un'assenza in una giornata umida i pannelli non ripartono finché l'aria esterna resta così umida." : "Il deumidificatore non basta a far ripartire i pannelli in una giornata umida: serve una macchina più grande o meno aria esterna.", grave: true }] : []),
          { testo: "Non abbassare il margine per far ripartire il freddo: la condensa si forma prima sui collettori e sui tubi non coperti." }, { testo: b.blocco < casi[2][1].blocco ? `Qui aprire le finestre negli orari indicati aiuta: tenendole chiuse le ore bloccate sarebbero ${fmt(casi[2][1].blocco / n)} invece di ${fmt(b.blocco / n)}. Conta l'acqua contenuta nell'aria, non l'umidità relativa.` : "D'estate aprire le finestre di solito porta dentro vapore: conta l'acqua contenuta nell'aria, non l'umidità relativa." }],
        grafici: [{ titolo: `Ore in cui non puoi mandare ${fmt(effettiva, 1)} °C`, tipo: "barre", x: ms.map((k) => MESI[k]), serie: [{ nome: "con deumidificatore", y: ms.map((k) => b.bloccoMese[k] / n), colore: 2 }, { nome: "senza deumidificatore", y: ms.map((k) => s.bloccoMese[k] / n), colore: 1 }], assey: "ore/mese" },
          { titolo: "Ore in cui una mandata è troppo fredda", tipo: "linee", x: b.soglie, serie: [{ nome: "con deumidificatore", y: Array.from(b.oltre, (y) => y / n), colore: 2 }, { nome: "senza deumidificatore", y: Array.from(s.oltre, (y) => y / n), colore: 1, tratto: "6 4" }], assex: "mandata [°C]", assey: "ore/anno", decx: 0 }],
        tabelle: [{ titolo: "Finestre e deumidificatore", testa: ["Caso", "Ore bloccate all'anno", "Resa media [W/m²]", "Calore coperto [%]", "Acqua tolta [litri/giorno]"], dec: [null, 0, 1, 0, 1], righe: casi.map(([nome, r]) => [nome, r.blocco / n, r.resa, 100 * r.copre, r.oreS ? r.acqua / r.oreS * 24 : 0]) },
          { titolo: "Quanto costa alzare la mandata", testa: ["Mandata [°C]", "Resa [W/m²]", "Potenza [kW]", "Rugiada massima nel locale [°C]", "Umidità massima nel locale [%]"], dec: [0, 1, 1, 1, 0], righe: mandate.map((y) => { const r = resaPannello(v.t_int, y, v.salto, h, v.riv); return [y, r, r * v.sup / 1000, y - v.margine, 100 * P.psat(y - v.margine) / P.psat(v.t_int)]; }) },
          { titolo: "Rientro dopo un'assenza", testa: ["Aria esterna", "Acqua nell'aria [g/kg]", "Mandata minima al rientro [°C]", "Ore di solo deumidificatore"], dec: [null, 1, 1, 1], righe: prima, nota: "Si parte con l'aria del locale umida come quella esterna di luglio e agosto, finestre chiuse. «Mai» = più di dieci giorni." }],
      };
    },
    metodo: ["Ogni ora si fa il bilancio del vapore nel locale: entra con l'aria esterna e con le persone, esce con il ricambio e con il deumidificatore. Il deumidificatore lavora solo quanto serve a tenere la rugiada sotto la mandata voluta, meno il margine.",
      "Mandata minima = rugiada dell'aria interna + margine. Se supera quella voluta, l'ora si conta come bloccata e i pannelli lavorano con la mandata minima.",
      "Resa = (temperatura del locale − temperatura media dell'acqua) / (1/h + resistenza di tubi e rivestimento). Lo scambio h è irraggiamento (5,3 W/(m²·K), calcolato) più convezione: 1,5 a pavimento e 5,5 a soffitto, ipotesi di EuGEnio.",
      "La portata d'acqua tolta dal deumidificatore cala in proporzione quando l'aria si avvicina all'umidità della sua batteria, presa a 10 °C."],
    limiti: ["Un solo volume d'aria ben mescolata, a temperatura costante. Con le porte chiuse e senza ventilazione le stanze lontane restano più umide.", "Il calore da togliere segue la temperatura esterna: sole e inerzia delle pareti non ci sono. Si conta da maggio a settembre.", "Gli arredi che si caricano di umidità per settimane possono rilasciarla a fine stagione: il coefficiente unico non lo descrive."],
    fonti: [["Equazioni dell'aria umida: ASHRAE Handbook Fundamentals 2017, cap. 1", null], ["Bilancio di energia e di massa", null]],
  };

  // ================================================================== 16. ventilconvettori
  // batteria a fattore di passaggio, tarata su un punto di catalogo: c = { pt, ps [kW], aria [m³/h], ti, ur, tm (acqua media) }; → resa a (ti, ur, tm)
  function ventilFreddo(c, r, p = 101325) {
    const punto = (ti, ur) => { const x = P.xDaUR(ti, ur, p); return { x, m: c.aria / 3600 / P.volume(ti, x, p), cp: P.cpUmido(x) }; }, a = punto(c.ti, c.ur), q = punto(r.ti, r.ur);
    const to = c.ti - c.ps / (a.m * a.cp), xo = a.x - (c.pt - c.ps) / (a.m * 2501), retta = c.ps * (r.ti - r.tm) / (c.ti - c.tm);
    if (to <= c.tm || xo <= 0 || xo > P.xSat(to, p)) return { sens: Math.max(0, retta), lat: null };                     // dati che non stanno insieme: solo la legge in linea retta
    // temperatura della superficie: dove la retta di lavorazione incontra la saturazione; senza condensa è un'ipotesi fra acqua e aria in uscita
    const secca = c.pt - c.ps < 0.01 * c.pt, sup = secca ? null : P.adpRetta(c.ti, a.x, to, xo, p), adp = secca ? c.tm + 0.3 * (to - c.tm) : sup && sup.t;
    if (!fin(adp)) return { sens: Math.max(0, retta), lat: null };
    const eff = (c.ti - to) / (c.ti - adp), R = (adp - c.tm) / c.pt, resa = (s) => ({ sens: eff * q.m * q.cp * Math.max(0, r.ti - s), lat: eff * q.m * 2501 * Math.max(0, q.x - P.xSat(s, p)) });
    if (r.tm >= r.ti) return { sens: 0, lat: 0 };
    let u = r.ti, d = r.tm - 15; for (let i = 0; i < 60; i++) { const s = (u + d) / 2, y = resa(s); if (s - r.tm - R * (y.sens + y.lat) > 0) u = s; else d = s; }
    return resa((u + d) / 2);
  }
  const ventilCaldo = (pc, tiCat, tmCat, ti, tm) => pc * Math.max(0, (tm - ti) / (tmCat - tiCat));
  const ventil = {
    n: 16, id: "ventilconvettori", titolo: "Ventilconvettori", clima: true,
    domanda: "A quale velocità il ventilconvettore copre il locale, muove abbastanza aria e resta silenzioso.",
    gruppi: [
      { titolo: "Locale", campi: [N("sup", "Superficie [m²]", 25, 3, 5000, 0), N("alt", "Altezza [m]", 2.7, 2, 12, 1), N("sens", "Calore sensibile da togliere [W]", 800, 50, 500000, 0), N("lat", "Calore latente da togliere [W]", 120, 0, 500000, 0), N("inv", "Calore da dare d'inverno [W]", 1000, 0, 500000, 0), N("t_est", "Temperatura estiva [°C]", 26, 20, 30, 1), N("ur_est", "Umidità estiva [%]", 50, 30, 75, 0), N("t_inv", "Temperatura invernale [°C]", 20, 15, 26, 1)] },
      { titolo: "Apparecchio dal catalogo", nota: "I numeri sono un esempio: copia quelli del tuo modello. Il rumore deve essere dello stesso tipo del limite che scrivi (potenza sonora oppure livello a una certa distanza).",
        campi: [N("num", "Apparecchi uguali nel locale", 1, 1, 50, 0), R("vel", "Velocità", [{ k: "nome", et: "Velocità", tipo: "testo" }, { k: "pt", et: "Freddo totale [kW]", min: 0.05, max: 200, dec: 2 }, { k: "ps", et: "Freddo sensibile [kW]", min: 0.05, max: 200, dec: 2 }, { k: "pc", et: "Caldo [kW]", min: 0, max: 300, dec: 2 }, { k: "aria", et: "Aria [m³/h]", min: 10, max: 50000, dec: 0 }, { k: "db", et: "Rumore [dB(A)]", min: 5, max: 100, dec: 0 }, { k: "dp", et: "Perdita dell'acqua [kPa]", min: 0, max: 200, dec: 1, facoltativo: true }],
          [["minima", 0.8, 0.62, 0.95, 140, 30, 4], ["media", 1.25, 0.96, 1.5, 220, 38, 9], ["massima", 1.9, 1.48, 2.3, 350, 48, 19]], { max: 8 }),
          N("c_ti", "Catalogo, freddo: aria [°C]", 27, 20, 32, 1), N("c_ur", "Catalogo, freddo: umidità [%]", 47, 30, 75, 0), N("c_tw", "Catalogo, freddo: acqua in ingresso [°C]", 7, 3, 18, 1), N("c_dt", "Catalogo: salto d'acqua [K]", 5, 2, 15, 1), N("h_ti", "Catalogo, caldo: aria [°C]", 20, 15, 25, 1), N("h_tw", "Catalogo, caldo: acqua in ingresso [°C]", 45, 30, 80, 1)] },
      { titolo: "Acqua vera e soglia", nota: "Molti ventilconvettori non partono se l'acqua è sotto una soglia, di solito scritta nel manuale.", campi: [N("tw_est", "Acqua d'estate [°C]", 7, 4, 20, 1), N("tw_inv", "Acqua con il freddo di progetto [°C]", 42, 28, 75, 1), N("dt", "Salto d'acqua [K]", 5, 2, 15, 1), N("soglia", "Il ventilatore parte sopra [°C]", 35, 0, 60, 0), N("cop", "COP di targa a 7/35", 4.3, 1.5, 8, 2)] },
      { titolo: "Limiti e clima", campi: [N("ric_min", "Aria minima [volumi/h]", 3, 0, 20, 1), N("db_max", "Rumore massimo [dB(A)]", 40, 15, 80, 0), N("t_progetto_f", "Caldo di progetto [°C]", 34, 24, 48, 1), N("t_zero_f", "Sotto questa T non serve freddo [°C]", 22, 5, 32, 1), N("t_progetto", "Freddo di progetto [°C]", -5, -30, 10, 1), N("t_zero", "Sopra questa T non serve calore [°C]", 16, 5, 25, 1)] },
    ],
    calcola(v, x) {
      if (!v.vel.length) return { errore: "Scrivi almeno una velocità del ventilconvettore." };
      if (v.vel.some((r) => r.ps > r.pt)) return { errore: "Il freddo sensibile non può superare quello totale: controlla le colonne." };
      if (v.t_progetto_f < v.t_zero_f + 2 || v.t_progetto > v.t_zero - 2) return { errore: "Le temperature di progetto devono distare almeno 2 °C da quelle di carico nullo." };
      const tmC = v.c_tw + v.c_dt / 2, tmH = v.h_tw - v.c_dt / 2; if (tmC >= v.c_ti - 2 || tmH <= v.h_ti + 2) return { errore: "Nelle condizioni di catalogo l'acqua deve essere ben più fredda (o più calda) dell'aria: controlla le temperature." };
      const vol = v.sup * v.alt, p = x.serie.p, tmE = v.tw_est + v.dt / 2, tmI = v.tw_inv - v.dt / 2;
      const righe = v.vel.map((r, i) => { const f = ventilFreddo({ pt: r.pt, ps: r.ps, aria: r.aria, ti: v.c_ti, ur: v.c_ur, tm: tmC }, { ti: v.t_est, ur: v.ur_est, tm: tmE }, p), sens = 1000 * f.sens * v.num, lat = f.lat === null ? null : 1000 * f.lat * v.num, caldo = 1000 * v.num * ventilCaldo(r.pc, v.h_ti, tmH, v.t_inv, tmI), ric = r.aria * v.num / vol, db = B.sommaDb(new Array(Math.round(v.num)).fill(r.db));
        const no = [...(sens < v.sens ? ["sensibile"] : []), ...(lat !== null && lat < v.lat ? ["latente"] : []), ...(caldo < v.inv ? ["caldo"] : []), ...(ric < v.ric_min ? ["aria"] : []), ...(db > v.db_max ? ["rumore"] : [])];
        return { nome: r.nome || `velocità ${i + 1}`, r, sens, lat, caldo, ric, db, no, lh: 1000 * B.portata((sens + (lat || 0)) / 1000 / v.num, v.dt), lhC: 1000 * B.portata(caldo / 1000 / v.num, v.dt) }; }).sort((a, b) => a.r.aria - b.r.aria);
      const t = x.serie.t, qE = B.carico(t, x.ore, { picco: v.sens, tProgetto: v.t_progetto_f, tZero: v.t_zero_f, mesi: ESTATE }), qI = B.carico(t, x.ore, { picco: v.inv, tProgetto: v.t_progetto, tZero: v.t_zero, mesi: INVERNO }), m = B.pompa({ cop: v.cop, ts: 7, tw: 35 });
      const nv = righe.length, oreE = new Float64Array(nv + 1), oreI = new Float64Array(nv + 1); let fermo = 0, totI = 0, elSoglia = 0, elFissa = 0;
      for (let i = 0; i < t.length; i++) {
        if (qE[i] > 0) { const k = righe.findIndex((y) => y.sens >= qE[i]); oreE[k < 0 ? nv : k]++; }
        if (qI[i] > 0) { const tw = B.curvaAcqua(t[i], { mandata: v.tw_inv, tProgetto: v.t_progetto }), f = (tw - v.dt / 2 - v.t_inv) / (tmI - v.t_inv), k = tw < v.soglia ? -1 : righe.findIndex((y) => y.caldo * f >= qI[i]); totI++; if (tw < v.soglia) fermo++; else oreI[k < 0 ? nv : k]++;
          elSoglia += qI[i] / m.cop(t[i], Math.max(tw, v.soglia)); elFissa += qI[i] / m.cop(t[i], Math.max(v.tw_inv, v.soglia)); }
      }
      const buone = righe.filter((y) => !y.no.length), a = x.anni, ult = righe[nv - 1], rif = buone[0] || righe.find((y) => !y.no.includes("sensibile") && !y.no.includes("latente") && !y.no.includes("caldo")) || ult, perRumore = Math.max(...righe.filter((y) => y.db <= v.db_max).map((y) => y.sens), 0);
      const consiglio = perRumore > 0 ? Math.ceil(v.sens / (perRumore / v.num)) : null, senzaLat = righe.some((y) => y.lat === null);
      return {
        frase: buone.length ? `Va bene la velocità ${buone[0].nome}: copre il carico, muove ${fmt(buone[0].ric, 1)} volumi d'aria l'ora e fa ${fmt(buone[0].db)} dB(A).` : `Nessuna velocità rispetta tutti i limiti. Alla ${rif.nome} non va: ${rif.no.join(", ")}.`,
        cifre: [{ v: rif.sens, u: "W", et: `di freddo sensibile alla ${rif.nome}`, nota: `ne servono ${fmt(v.sens)}` }, { v: rif.caldo, u: "W", et: `di caldo alla ${rif.nome}`, nota: `ne servono ${fmt(v.inv)}` }, { v: rif.ric, dec: 1, u: "volumi/h", et: "di aria mossa" }, { v: rif.db, u: "dB(A)", et: "di rumore" }, { v: Math.max(rif.lh, rif.lhC), u: "l/h", et: "d'acqua per ogni apparecchio" }, { v: fermo / a, u: "ore/anno", et: "con il ventilatore fermo per acqua tiepida", nota: totI ? `il ${fmt(100 * fermo / totI)} % delle ore di riscaldamento` : "non serve riscaldamento" }],
        avvisi: [...(!buone.length && consiglio && consiglio > v.num && consiglio <= 50 ? [{ testo: `Restando sotto il limite di rumore di ogni apparecchio servirebbero circa ${fmt(consiglio)} apparecchi. Il rumore si somma: riprova con quel numero.`, grave: true }] : []), ...(totI && fermo > 0.05 * totI ? [{ testo: `Con la curva climatica l'acqua scende sotto ${fmt(v.soglia)} °C e il ventilatore non parte. Non farla scendere sotto la soglia, oppure abbassa la soglia se il modello lo permette. D'estate la sonda deve essere esclusa o invertita.`, grave: true }] : []),
          ...(senzaLat ? [{ testo: "I dati di catalogo di una velocità non stanno insieme: la parte latente non è calcolata. Controlla aria, umidità e potenze.", grave: true }] : []), { testo: "Scegli la minima per le camere e la media per gli altri locali: la massima serve per le punte e si sente." }],
        grafici: [{ titolo: "Ore l'anno a ogni velocità", tipo: "barre", x: [...righe.map((y) => y.nome), "non basta"], serie: [{ nome: "estate", y: Array.from(oreE, (y) => y / a), colore: 2 }, { nome: "inverno", y: Array.from(oreI, (y) => y / a), colore: 1 }], assey: "ore/anno" }],
        tabelle: [{ titolo: "Velocità per velocità, nelle tue condizioni", testa: ["Velocità", "Sensibile [W]", "Latente [W]", "Caldo [W]", "Aria [volumi/h]", "Rumore [dB(A)]", "Esito"], dec: [null, 0, 0, 0, 1, 0], righe: righe.map((y) => [y.nome, y.sens, y.lat, y.caldo, y.ric, y.db, y.no.length ? `non va: ${y.no.join(", ")}` : "va bene"]), nota: "Totale di tutti gli apparecchi." },
          { titolo: "Acqua per ogni apparecchio", testa: ["Velocità", "Estate [l/h]", "Inverno [l/h]", "Perdita di catalogo [kPa]"], dec: [null, 0, 0, 1], righe: righe.map((y) => [y.nome, y.lh, y.lhC, y.r.dp]) },
          ...(totI ? [{ titolo: "Elettricità per il caldo del locale", testa: ["Regolazione", "kWh/anno"], dec: [null, 0], righe: [[`curva climatica, mai sotto ${fmt(v.soglia)} °C`, elSoglia / a / 1000], [`acqua fissa a ${fmt(Math.max(v.tw_inv, v.soglia))} °C`, elFissa / a / 1000]], nota: "Solo la macchina, senza brina né ventilatori." }] : [])],
      };
    },
    metodo: ["Freddo: dai dati di catalogo si ricavano la temperatura della superficie della batteria e la quota d'aria che la tocca davvero. Con la tua acqua e la tua aria la superficie si sposta, e da lì escono sensibile e latente. Nelle condizioni di catalogo il conto ridà i numeri di catalogo.",
      "Caldo: la resa è proporzionale alla differenza fra acqua media e aria. Acqua = potenza / (1,163 · salto). Ricambi = aria mossa / volume del locale. Il rumore di più apparecchi uguali si somma in decibel.",
      "Ore a ogni velocità: il carico cresce in linea retta con la temperatura esterna; ogni ora si prende la velocità più bassa che basta. D'inverno l'acqua segue la curva climatica: se è sotto la soglia, il ventilatore resta fermo."],
    limiti: ["Vale se la portata d'acqua resta vicina a quella di catalogo: con molta meno acqua la resa cala di più.", "«Aria mossa» è aria del locale che gira, non aria esterna: il ricambio per le persone è un'altra cosa.", "Gli stessi decibel disturbano di più in una stanza piccola e spoglia."],
    fonti: [["Equazioni dell'aria umida: ASHRAE Handbook Fundamentals 2017, cap. 1", null], ["Bilancio di energia e di massa sulla batteria", null]],
  };

  // ================================================================== 17. gelo
  // viscosità dinamica dei glicoli [mPa·s]: ln μ = k·[1, c, c², z, c·z, c²·z, z², c·z²], z = 100/(t + 133), c % in volume (10–60). Ricavata da CoolProp 8.2, scarto massimo 5 % (etilenico) e 10 % (propilenico)
  const VISC = { etilenico: [-2.85976, -0.00617977, -0.000170161, 3.195, 0.0767842, 0.000233391, 1.55601, -0.0317414], propilenico: [-2.13613, -0.0613719, 0.000275703, 1.28665, 0.186197, -0.000461011, 2.77332, -0.0433017] };
  const viscosita = (tipo, c, t) => { const k = VISC[tipo], z = 100 / (t + 133); return Math.exp(k[0] + k[1] * c + k[2] * c * c + k[3] * z + k[4] * c * z + k[5] * c * c * z + k[6] * z * z + k[7] * c * z * z) / 1000; };
  // densità, calore e gelo dei glicoli: batterie_aria.js, se la pagina lo carica
  const batterie = () => (nodo ? require("./batterie_aria.js") : radice.EUGENIO_BATTERIE) || null;
  // effetto del glicole a pari calore e pari salto: portata, perdita di carico e potenza della pompa, rispetto all'acqua
  function effettoGlicole(tipo, c, t, m3h, di) {
    const A = batterie(); if (!A || !(c >= 10)) return null;
    const w = A.acqua(t), g = A.acqua(t, { glicole: tipo, percento: c }), kg = w.rho * w.cp / (g.rho * g.cp), a = tubo(1000 * m3h, di, 0.0015, { rho: w.rho, mu: muAcqua(t) }), b = tubo(1000 * m3h * kg, di, 0.0015, { rho: g.rho, mu: viscosita(tipo, c, t) });
    return { portata: kg, perdita: b.paM / a.paM, pompa: kg * b.paM / a.paM, tGelo: g.tGelo };
  }
  const glicoleMinimo = (tipo, t) => { const A = batterie(); if (!A) return null; for (let c = 10; c <= 60; c++) if (A.acqua(0, { glicole: tipo, percento: c }).tGelo <= t) return c; return Infinity; };
  // raffreddamento a pompa ferma di un metro di tubo: τ [h], ore fino a 0 °C, ore per gelare del tutto (93 Wh/kg)
  function tuboFermo(o) {
    const d = o.di / 1000, litri = Math.PI * d * d / 4 * 1000, r1 = o.de / 2000, r2 = r1 + o.sp / 1000, ua = 1 / (Math.log(r2 / r1) / (2 * Math.PI * o.lam) + 1 / (2 * Math.PI * r2 * o.h)), tau = 1.163 * litri / ua;
    return { litri, ua, tau, aZero: o.te < 0 && o.tw > 0 ? tau * Math.log((o.tw - o.te) / -o.te) : Infinity, pieno: o.te < 0 ? 93 * litri / (ua * -o.te) : Infinity };
  }
  // ore in cui, se la corrente manca da quell'ora per «durata» ore, l'acqua ferma arriva a 0 °C
  function oreFatali(t, tau, tw, durata) {
    const e = Math.exp(-1 / tau), quali = new Uint8Array(t.length); let n = 0, freddo = -1;                // freddo: ultima ora sotto 0 °C già trovata
    for (let i = 0; i + durata <= t.length; i++) {
      if (freddo < i) { freddo = i; while (freddo < t.length && !(t[freddo] < 0)) freddo++; }              // prossima ora sotto zero
      if (freddo >= i + durata) continue;
      let w = tw; for (let k = i; k < i + durata; k++) { const te = fin(t[k]) ? t[k] : 5; w = te + (w - te) * e; if (w <= 0) { quali[i] = 1; n++; break; } }
    }
    return { n, quali };
  }
  function periodi(t, soglia) { let ore = 0, lungo = 0, corsa = 0; for (let i = 0; i < t.length; i++) { if (t[i] < soglia) { ore++; corsa++; if (corsa > lungo) lungo = corsa; } else corsa = 0; } return { ore, lungo }; }
  const GLIC = (v) => v.glicole !== "no";
  const gelo = {
    n: 17, id: "gelo", titolo: "Gelo: valvole o glicole", clima: true,
    domanda: "Se manca la corrente in una notte gelida, in quante ore gela il tubo esterno? E quanto costano valvole antigelo, glicole o uno scambiatore?",
    gruppi: [
      { titolo: "Tubo all'esterno", campi: [N("di", "Diametro interno [mm]", 26, 6, 300, 1), N("de", "Diametro esterno [mm]", 32, 8, 330, 1), N("sp", "Spessore dell'isolante [mm]", 19, 0, 200, 0), N("lam", "Conducibilità dell'isolante [W/(m·K)]", 0.04, 0.015, 0.1, 3), N("h", "Scambio con l'aria e il vento [W/(m²·K)]", 20, 5, 60, 0), N("tw", "Acqua quando manca la corrente [°C]", 35, 5, 80, 0), N("durata", "Interruzione da reggere [ore]", 12, 1, 72, 0)] },
      { titolo: "Impianto", campi: [N("g", "Portata d'acqua [m³/h]", 1.7, 0.05, 2000, 2), N("metri", "Prevalenza della pompa [m]", 6, 0.5, 60, 1), N("rend", "Rendimento della pompa [%]", 35, 5, 85, 0), N("ore_p", "Ore di pompa all'anno", 3500, 0, 8760, 0), N("litri", "Acqua nell'impianto [litri]", 200, 5, 200000, 0), N("picco", "Potenza con il freddo di progetto [kW]", 10, 0.5, 5000, 1), N("mandata", "Acqua con il freddo di progetto [°C]", 45, 25, 75, 0), N("cop", "COP di targa a 7/35", 4.3, 1.5, 8, 2), N("t_progetto", "T esterna di progetto [°C]", -5, -30, 10, 1), N("t_zero", "Sopra questa T non serve calore [°C]", 16, 5, 25, 1)] },
      { titolo: "Glicole", campi: [S("glicole", "Tipo", [["propilenico", "Propilenico"], ["etilenico", "Etilenico (tossico)"], ["no", "Non lo considero"]], "propilenico"), N("perc", "Glicole nel volume [%]", 30, 10, 60, 0, { se: GLIC }), N("margine", "Margine sotto il minimo storico [K]", 3, 0, 15, 0, { se: GLIC }), N("cop_gl", "Resa persa dalla macchina [%], dal manuale", null, 0, 30, 1, { facoltativo: true, se: GLIC })] },
      { titolo: "Scambiatore e valvole", nota: "Con lo scambiatore il glicole sta solo fra macchina e scambiatore, ma la macchina deve fare acqua più calda. Le valvole antigelo scaricano l'acqua del tubo prima che geli.", campi: [N("salto_s", "Gradi persi nello scambiatore [K]", 3, 0, 15, 1), N("valvole", "Valvole antigelo", 2, 0, 50, 0)] },
      { titolo: "Prezzi, se li sai", campi: [euroKwh(), N("euro_l", "Glicole puro [€/litro]", null, 0, 100, 2, { facoltativo: true, se: GLIC }), N("anni_gl", "Si cambia ogni [anni]", 5, 1, 25, 0, { se: GLIC }), N("euro_v", "Ogni valvola, montata [€]", null, 0, 5000, 0, { facoltativo: true })] },
    ],
    calcola(v, x) {
      if (v.de <= v.di) return { errore: "Il diametro esterno deve superare quello interno." };
      if (v.t_zero < v.t_progetto + 2) return { errore: "La temperatura senza riscaldamento deve superare di almeno 2 °C quella di progetto." };
      const tR = x.serieReale.t, aR = tR.length / 8766, a = x.anni, tMin = tR.reduce((m, y) => (y < m ? y : m), 99), f = tuboFermo({ ...v, te: tMin }), fat = oreFatali(tR, f.tau, v.tw, Math.round(v.durata)), fMese = new Float64Array(12), oMese = new Float64Array(12);
      for (let i = 0; i < tR.length; i++) { const m = x.oreReali.mese[i] - 1; if (fat.quali[i]) fMese[m]++; if (tR[i] < 0) oMese[m]++; }
      const sotto = [0, -3, -5, -10].map((s) => [s, periodi(tR, s)]), t = x.serie.t, q = B.carico(t, x.ore, { picco: v.picco, tProgetto: v.t_progetto, tZero: v.t_zero, mesi: INVERNO }), m = B.pompa({ cop: v.cop, ts: 7, tw: 35 }); let el = 0, elS = 0;
      for (let i = 0; i < t.length; i++) if (q[i] > 0) { const tw = B.curvaAcqua(t[i], { mandata: v.mandata, tProgetto: v.t_progetto }); el += q[i] / m.cop(t[i], tw); elS += q[i] / m.cop(t[i], tw + v.salto_s); }
      el /= a; elS = elS / a - el; const pompa = B.pompaKW(v.g, v.metri, v.rend / 100) * v.ore_p, con = v.glicole !== "no", A = batterie(), G = con ? effettoGlicole(v.glicole, v.perc, 35, v.g, v.di) : null, serve = con && A ? glicoleMinimo(v.glicole, tMin - v.margine) : null;
      const elG = G ? pompa * (G.pompa - 1) + el * (1 / (1 - (v.cop_gl || 0) / 100) - 1) : null, litriG = v.litri * v.perc / 100, euro = (kwh, altro) => (fin(v.prezzo) && altro !== null ? kwh * v.prezzo + altro : null), costoG = fin(v.euro_l) ? litriG * v.euro_l / v.anni_gl : null, regge = G && G.tGelo <= tMin;
      const righe = [["niente, solo la protezione della macchina", 0, euro(0, 0), "no"], [`${fmt(v.valvole)} valvole antigelo`, 0, fin(v.euro_v) ? v.valvole * v.euro_v / 15 : null, v.valvole > 0 ? "sì, scaricando l'acqua" : "no"], ...(G ? [[`glicole al ${fmt(v.perc)} % in tutto l'impianto`, elG, euro(elG, costoG), regge ? "sì" : "no, gela prima"]] : []), ...(con ? [[`scambiatore da ${fmt(v.salto_s, 1)} K, glicole solo fuori`, elS, null, "sì, se il glicole basta"]] : [])];
      const mesi = [9, 10, 11, 0, 1, 2, 3];
      return {
        frase: tMin >= 0 ? `A ${x.comune} nella serie meteo l'aria non scende mai sotto 0 °C: il gelo non è un rischio, salvo notti eccezionali.` : `A ${x.comune}, con il freddo più forte della serie (${fmt(tMin, 1)} °C), l'acqua ferma nel tubo arriva a 0 °C in ${fmt(f.aZero, 1)} ore.`,
        cifre: [{ v: sotto[0][1].ore / aR, u: "ore/anno", et: "con aria sotto 0 °C" }, { v: sotto[0][1].lungo, u: "ore", et: "di gelo di fila, al massimo" }, { v: f.aZero, dec: 1, u: "ore", et: "senza corrente prima che l'acqua arrivi a 0 °C" }, { v: fat.n / aR, u: "ore/anno", et: `in cui un'interruzione di ${fmt(v.durata)} ore porta il tubo a 0 °C` },
          ...(G ? [{ v: elG, u: "kWh/anno", et: `in più con il glicole al ${fmt(v.perc)} %`, nota: `gela a ${fmt(G.tGelo, 1)} °C` }] : []), ...(serve !== null ? [{ v: serve, u: "%", et: "di glicole che serve qui", ...(serve === Infinity ? { nota: "non basta nemmeno il 60 %" } : {}) }] : [])],
        avvisi: [...(G && !regge ? [{ testo: `Il glicole al ${fmt(v.perc)} % comincia a gelare a ${fmt(G.tGelo, 1)} °C, ma qui si è arrivati a ${fmt(tMin, 1)} °C.`, grave: true }] : []), ...(con && !A ? [{ testo: "Le proprietà del glicole non sono disponibili: il confronto con il glicole è stato saltato.", grave: true }] : []), ...(fat.n > 0 ? [{ testo: "Il tubo non è il solo punto debole: lo scambiatore dentro la macchina ha poca acqua e può gelare prima. Il vaso d'espansione non lo protegge.", grave: true }] : []),
          { testo: "La macchina si protegge da sola solo finché ha corrente: non staccarla in inverno, nemmeno in una casa vuota o in cantiere." }, { testo: "Valvole antigelo e glicole non vanno insieme: la valvola scaricherebbe il glicole. Con lo scambiatore il glicole sta solo nel tratto esterno." }, ...(v.glicole === "etilenico" ? [{ testo: "Il glicole etilenico è tossico: mai dove può entrare in contatto con l'acqua sanitaria.", grave: true }] : [])],
        grafici: [{ titolo: "Ore a rischio, mese per mese", tipo: "barre", x: mesi.map((k) => MESI[k]), serie: [{ nome: "aria sotto 0 °C", y: mesi.map((k) => oMese[k] / aR), colore: 2 }, { nome: `interruzione di ${fmt(v.durata)} ore che porta a 0 °C`, y: mesi.map((k) => fMese[k] / aR), colore: 1 }], assey: "ore/mese" }],
        tabelle: [{ titolo: "Quanto gela", testa: ["Aria sotto", "Ore all'anno", "Ore di fila, al massimo", "Acqua a 0 °C dopo [ore]", "Tutta ghiaccio dopo altre [ore]"], dec: [null, 0, 0, 1, 1], righe: sotto.map(([s, y]) => { const c = tuboFermo({ ...v, te: s }); return [`${fmt(s)} °C`, y.ore / aR, y.lungo, s < 0 ? c.aZero : null, s < 0 ? c.pieno : null]; }), nota: "I tempi valgono se l'aria resta a quella temperatura." },
          { titolo: "Le scelte a confronto", testa: ["Scelta", "Elettricità in più [kWh/anno]", "Costo [€/anno]", "Protegge senza corrente"], dec: [null, 0, 0], righe, nota: "Costo con i prezzi che hai scritto: glicole diviso gli anni fra un cambio e l'altro, valvole su 15 anni (ipotesi di EuGEnio). Lo scambiatore e la sua pompa non sono nel costo." },
          ...(G ? [{ titolo: "Che cosa cambia con il glicole", testa: ["Glicole [%]", "Gela a [°C]", "Portata [%]", "Perdita di carico [%]", "Elettricità della pompa [kWh/anno]"], dec: [0, 1, 0, 0, 0], righe: [...new Set([20, 30, 40, 50, Math.round(v.perc)])].sort((i, j) => i - j).map((c) => { const y = effettoGlicole(v.glicole, c, 35, v.g, v.di); return [c, y.tGelo, 100 * (y.portata - 1), 100 * (y.perdita - 1), pompa * y.pompa]; }), nota: "Portata e perdita di carico in più rispetto all'acqua, a pari calore e pari salto, con fluido a 35 °C." }] : [])],
      };
    },
    metodo: ["Tubo fermo: l'acqua si raffredda in modo esponenziale verso l'aria. Ore fino a 0 °C = C / UA · ln[(Tacqua − Taria) / (0 − Taria)], con C = 1,163 · litri al metro e UA dall'isolante e dall'aria che lo lambisce. Per diventare tutta ghiaccio servono altri 93 Wh per litro.",
      "Ore a rischio: per ogni ora della serie si stacca la corrente per la durata indicata e si segue l'acqua ora per ora con la temperatura vera dell'aria.",
      "Glicole: a pari calore e pari salto la portata cresce del rapporto fra i calori volumici; la perdita di carico viene da Darcy-Weisbach con densità e viscosità della miscela. Densità, calore, viscosità e punto di gelo: formule di EuGEnio ricavate da CoolProp.",
      "Scambiatore: la macchina lavora più calda dei gradi persi, ora per ora, con la resa di Carnot tarata sul dato di targa."],
    limiti: ["Si guarda un metro di tubo diritto: valvole, curve e tratti scoperti gelano prima.", "La serie meteo è quella del comune: in fondovalle e in quota può fare più freddo.", "Le miscele commerciali hanno additivi: percentuale e punto di gelo si leggono sulla scheda del prodotto e si controllano con il rifrattometro.", "Il glicole peggiora anche lo scambio dentro la macchina: il valore va chiesto al costruttore. Senza, è contata solo la pompa."],
    fonti: [["CoolProp, proprietà dei fluidi incomprimibili", null], ["Bilancio di energia del tubo fermo ed equazione di Darcy-Weisbach", null]],
  };

  const API = { strumenti: [volano, tubi, miscela, radiante, ventil, gelo], litriNecessari, cicli, rhoAcqua, muAcqua, attrito, tubo, portataMax, diametroMin, isolante, spessoreMin, diagnosi, costoMiscela,
    resaPannello, oraVapore, capDeum, simulaRadiante, asciuga, ventilFreddo, ventilCaldo, viscosita, effettoGlicole, glicoleMinimo, tuboFermo, oreFatali, periodi };
  (radice.EUGENIO_PDC_STRUMENTI = radice.EUGENIO_PDC_STRUMENTI || []).push(...API.strumenti);
  if (typeof module !== "undefined" && module.exports) module.exports = API;
})(typeof self !== "undefined" ? self : globalThis);
