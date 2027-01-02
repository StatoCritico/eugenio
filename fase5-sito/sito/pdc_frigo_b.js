"use strict";
// Pompe di calore › Gruppi frigo, calcoli 24–28 (regole in formule_pdc/CONTRATTO.md; formule in formule_pdc/frigo_b.md).
(function (radice) {
  const nodo = typeof require === "function" && typeof document === "undefined";
  const B = nodo ? require("./pdc_base.js") : radice.EUGENIO_PDC_BASE, { N, S, C, fmt } = nodo ? require("./pdc_pagina.js") : radice.EUGENIO_PDC_PAGINA;
  const MESI = ["gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"], fin = Number.isFinite;
  const somma = (v) => v.reduce((s, x) => s + x, 0), sec = (v, q) => (v === null || v === undefined ? null : q);
  const EVAPORA = 675;                                // kWh smaltiti per m³ d'acqua evaporata (2.430 kJ/kg a circa 30 °C)
  const CP_ARIA_V = 0.34;                             // Wh/(m³·K)
  const PIATTA = 13;                                  // °C: sotto quest'aria la condensazione resta a 25 °C e l'EER non sale più (ipotesi, la stessa di pdc_frigo_a.js)
  const TW_TARGA = 7;                                 // °C: acqua fredda a cui vale l'EER di targa, come in pdc_frigo_a.js
  // macchina tarata alla targa (acqua fredda a 7 °C) e usata con la mandata tw
  const daTarga = (eer, ts, fonte, tw) => { const m = B.frigo({ eer, tw: TW_TARGA, ts, fonte }); return { eta: m.eta, eer: (t, w) => m.eer(t, fin(w) ? w : tw) }; };
  const GIORNI = [["tutti", "tutti i giorni"], ["feriali", "da lunedì a venerdì"]];
  const inOrario = (h, da, a) => (da < a ? h >= da && h < a : da > a ? h >= da || h < a : true);
  const neiMesi = (m, da, a) => (da <= a ? m >= da && m <= a : m >= da || m <= a);
  const voceMesi = MESI.map((m, i) => [String(i + 1), ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre"][i]]);

  // carico di freddo che cresce con il caldo, uguale in quattro calcoli
  const gruppoCarico = (picco, base, zero, da, a, max = 20000) => ({ titolo: "Freddo da dare", nota: "Il freddo cresce in linea retta fra le due temperature, nelle ore indicate. La parte costante c'è sempre, giorno e notte. Con la stessa ora di inizio e fine il conto vale per tutto il giorno.", campi: [
    N("picco", "Freddo con il caldo di progetto [kW]", picco, 1, max, 1), N("t_progetto", "T esterna di progetto [°C]", 34, 22, 45, 1), N("t_zero", "Sotto questa T non serve freddo [°C]", zero, 5, 30, 1),
    N("base", "Parte costante, sempre presente [kW]", base, 0, max, 1), N("ora_da", "Dalle ore", da, 0, 23, 0), N("ora_a", "Alle ore", a, 0, 24, 0), S("giorni", "Giorni", GIORNI, "tutti")] });
  const erroreCarico = (v) => (v.t_zero > v.t_progetto - 2 ? "La temperatura sotto cui non serve freddo deve stare almeno 2 °C sotto quella di progetto." : v.base > v.picco ? "La parte costante non può superare il freddo di progetto." : null);
  const caricoDi = (v, t, ore) => B.carico(t, ore, { picco: v.picco, tProgetto: v.t_progetto, tZero: v.t_zero, base: v.base, oraDa: v.ora_da, oraA: v.ora_a, giorni: v.giorni });

  // ================================================================== 24. ondate di caldo
  // aria che torna indietro: r = quota dell'aria aspirata che è già passata dalla macchina; T = Te + r/(1 − r)·ΔT
  const rialzo = (r, dT) => r / (1 - r) * dT;
  const saltoAria = (kw, eer, m3h) => 1000 * kw * (1 + 1 / eer) / (CP_ARIA_V * m3h);
  // m = { kw35, calo [1/K], taglio, arresto, resto (quota della potenza a 35 °C al limite) }: retta, poi rampa dal taglio all'arresto, poi zero
  function potenzaCaldo(ta, m) {
    const retta = (x) => m.kw35 * Math.max(0, 1 - m.calo * (x - 35));
    if (ta > m.arresto) return 0;
    if (ta <= m.taglio || m.arresto <= m.taglio) return retta(ta);
    const a = retta(m.taglio), b = Math.min(a, retta(ta), m.kw35 * m.resto); return Math.min(retta(ta), a + (b - a) * (ta - m.taglio) / (m.arresto - m.taglio));
  }
  // un giro sulla serie: ore e kWh scoperti, per anno di calendario; quota = parte dell'ora in cui la macchina fa freddo
  function scoperto(t, q, anno, m, su, quota = 1) {
    const per = new Map(); let ore = 0, kwh = 0, ferma = 0, tot = 0, fila = 0, filaMax = 0, peggio = 0;
    for (let i = 0; i < t.length; i++) {
      if (!fin(t[i])) continue;
      let y = per.get(anno[i]); if (!y) per.set(anno[i], y = { n: 0, max: -99, o35: 0, o38: 0, o40: 0, ore: 0, kwh: 0, ferma: 0 });
      const te = t[i]; y.n++; if (te > y.max) y.max = te; if (te > 35) y.o35++; if (te > 38) y.o38++; if (te > 40) y.o40++;
      if (!(q[i] > 0)) { fila = 0; continue; }
      const p = potenzaCaldo(te + su, m) * quota, manca = q[i] - p; tot += q[i];
      if (te + su > m.arresto) { ferma++; y.ferma++; }
      if (manca > 1e-6 * q[i]) { ore++; kwh += manca; y.ore++; y.kwh += manca; fila++; if (fila > filaMax) filaMax = fila; if (manca > peggio) peggio = manca; } else fila = 0;
    }
    return { ore, kwh, ferma, tot, filaMax, peggio, per };
  }
  // potenza a 35 °C che copre la quota f delle ore con carico (Infinity se la macchina in quelle ore è ferma)
  function tagliaPer(t, q, m, su, f, quota = 1) {
    const v = []; for (let i = 0; i < t.length; i++) if (q[i] > 0 && fin(t[i])) { const p = potenzaCaldo(t[i] + su, m) * quota; v.push(p > 0 ? q[i] / p * m.kw35 : Infinity); }
    if (!v.length) return 0; const a = Float64Array.from(v).sort(); return a[Math.min(a.length - 1, Math.ceil(f * a.length) - 1)];
  }
  // elettricità per il freddo davvero dato [kWh]: il minore fra richiesta e potenza, diviso l'EER alla temperatura dell'aria aspirata
  function elettricaFreddo(t, q, m, su, quota, eer) {
    let e = 0; for (let i = 0; i < t.length; i++) if (q[i] > 0 && fin(t[i])) e += Math.min(q[i], potenzaCaldo(t[i] + su, m) * quota) / eer(Math.max(PIATTA, t[i] + su)); return e;
  }
  // taglia in caldo (7/35) che soddisfa le due stagioni: la maggiore fra quella d'inverno e quella che d'estate dà «estate» kW in freddo
  const dueStagioni = (inverno, estate, quotaFreddo) => Math.max(inverno, estate / quotaFreddo);
  const ondate = {
    n: 24, id: "ondate", titolo: "Ondate di caldo", clima: true,
    domanda: "Quanta potenza di freddo resta alla macchina a 38, 42 e 45 °C, e in quante ore degli anni veri non basta.",
    gruppi: [
      { titolo: "Macchina", nota: "La potenza di nome di una pompa di calore è quella in caldo. In freddo, a 35 °C fuori e acqua a 7 °C, spesso è più bassa: il 70 % è un'ipotesi, il dato vero è sul catalogo.", campi: [
        S("tipo", "Che macchina è", [["frigo", "gruppo frigo"], ["pdc", "pompa di calore scelta per l'inverno"]], "frigo"),
        N("kw35", "Potenza in freddo con aria a 35 °C [kW]", 100, 0.5, 20000, 1, { se: (v) => v.tipo !== "pdc" }),
        N("kw_caldo", "Potenza in caldo a 7/35 [kW]", 12, 0.5, 5000, 1, { se: (v) => v.tipo === "pdc" }), N("quota_freddo", "Freddo rispetto al caldo [%]", 70, 30, 130, 0, { se: (v) => v.tipo === "pdc" }),
        N("ore_acs", "Ore al giorno passate a fare acqua calda", 0, 0, 12, 1, { se: (v) => v.tipo === "pdc" }),
        N("kw_inverno", "Potenza che serve d'inverno, a 7/35 [kW]", null, 0.5, 5000, 1, { facoltativo: true, se: (v) => v.tipo === "pdc" }), N("insieme", "Stanze raffrescate insieme [% del freddo]", 100, 10, 100, 0, { se: (v) => v.tipo === "pdc" }), N("eer", "EER con aria a 35 °C", 3, 1, 7, 2)] },
      { titolo: "Oltre i 35 °C", nota: "Temperature e potenze sono sul manuale, nella tabella dei limiti di funzionamento. I valori di partenza sono un esempio. Se scrivi il secondo punto di catalogo, il calo per grado si ricava da lì.", campi: [
        N("t2", "Seconda T di catalogo [°C]", null, 36, 55, 1, { facoltativo: true }), N("kw2", "Potenza in freddo a quella T [kW]", null, 0.1, 20000, 1, { facoltativo: true }),
        N("calo", "Altrimenti: potenza persa per grado [%]", 1, 0, 5, 1), N("t_taglio", "Aria a cui comincia a ridursi [°C]", 43, 35, 60, 1), N("t_arresto", "Aria a cui si ferma [°C]", 46, 36, 65, 1), N("resto", "Potenza rimasta al limite [%]", 50, 0, 100, 0)] },
      { titolo: "Aria che torna indietro", nota: "Succede in cortili, nicchie e terrazzi chiusi: la macchina riaspira l'aria che ha già scaldato. Prova 0, 10 e 20 %. La temperatura dell'aria in ingresso si misura con un termometro sulla batteria.", campi: [
        N("ricircolo", "Aria riaspirata [%]", 10, 0, 40, 0), N("portata_aria", "Portata d'aria della macchina [m³/h]", null, 100, 5000000, 0, { facoltativo: true }), N("salto_aria", "Senza portata: aria più calda di [°C]", 10, 3, 25, 1), N("sole", "Gradi in più del posto (tetto, sole) [°C]", 0, 0, 10, 1)] },
      gruppoCarico(85, 0, 20, 8, 20),
    ],
    calcola(v0, x) {
      const parte = v0.tipo === "pdc" ? v0.insieme / 100 : 1, v = { ...v0, picco: v0.picco * parte, base: v0.base * parte }, e = erroreCarico(v); if (e) return { errore: e };
      if (v.t_arresto <= v.t_taglio) return { errore: "La temperatura a cui la macchina si ferma deve superare quella a cui comincia a ridursi." };
      if ((v.t2 === null) !== (v.kw2 === null)) return { errore: "Per il secondo punto di catalogo servono sia la temperatura sia la potenza." };
      const pdc = v.tipo === "pdc", kw35 = pdc ? v.kw_caldo * v.quota_freddo / 100 : v.kw35;
      if (v.kw2 !== null && v.kw2 > kw35) return { errore: "La potenza alla seconda temperatura deve essere più bassa di quella a 35 °C." };
      const calo = v.kw2 !== null ? (1 - v.kw2 / kw35) / (v.t2 - 35) : v.calo / 100, m = { kw35, calo, taglio: v.t_taglio, arresto: v.t_arresto, resto: v.resto / 100 }, quota = pdc ? 1 - v.ore_acs / 24 : 1;
      const dT = v.portata_aria ? saltoAria(kw35, v.eer, v.portata_aria) : v.salto_aria, su = v.sole + rialzo(v.ricircolo / 100, dT);
      if (dT > 60) return { errore: "Con questa portata l'aria si scalderebbe di oltre 60 °C: controlla la portata d'aria della macchina." };
      const s = x.serieReale, t = s.t, o = x.oreReali, q = caricoDi(v, t, o), A = Math.max(0.1, t.length / 8766);
      const r = scoperto(t, q, o.anno, m, su, quota); if (!(r.tot > 0)) return { errore: "In questo comune, con questi dati, non serve mai freddo." };
      const casi = [...new Set([0, 10, 20, v.ricircolo])].sort((a, b) => a - b).map((c) => { const u = v.sole + rialzo(c / 100, dT); return { c, u, r: c === v.ricircolo ? r : scoperto(t, q, o.anno, m, u, quota) }; });
      const f = B.frigo({ eer: v.eer, tw: 7, ts: 35, fonte: "aria" }), anni = [...r.per].filter(([, y]) => y.n >= 24 * 30).sort((a, b) => a[0] - b[0]), nome = ([a, y]) => (y.n < 8700 ? `${a} (in parte)` : String(a));
      const taglia = tagliaPer(t, q, m, su, 0.99, quota), el = elettricaFreddo(t, q, m, su, quota, f.eer) / A, chiesti = q.filter((z) => z > 0), piccoVero = chiesti.reduce((z, y) => Math.max(z, y), 0), q99 = B.quantile(chiesti, 0.99), due = pdc && fin(taglia) ? dueStagioni(v.kw_inverno || 0, taglia, v.quota_freddo / 100) : null, T = [35, 38, 40, 42, 45], max = anni.reduce((z, [, y]) => Math.max(z, y.max), -99), righe = [...new Set([...T, Math.round(max * 10) / 10])].sort((a, b) => a - b);
      const ta = Array.from({ length: 29 }, (_, i) => 22 + i), ca = (te) => v.base + Math.max(0, Math.min(1.5, (te - v.t_zero) / (v.t_progetto - v.t_zero))) * (v.picco - v.base), perc = (te) => 100 * potenzaCaldo(te + su, m) / kw35;
      const basta = r.ore / A < 1;
      return {
        frase: `Con 42 °C fuori alla macchina resta il ${fmt(perc(42))} % della potenza che ha a 35 °C. A ${x.comune} ${basta ? "basta praticamente sempre" : `non basta per circa ${fmt(r.ore / A)} ore l'anno`}, nel posto descritto.`,
        cifre: [{ v: potenzaCaldo(42 + su, m), dec: 1, u: "kW", et: "di freddo con 42 °C fuori", nota: `a 35 °C di catalogo: ${fmt(kw35, 1)} kW` }, { v: su, dec: 1, u: "°C", et: "in più all'aria aspirata" }, { v: r.ore / A, u: "ore/anno", et: "in cui la potenza non basta", nota: `mancano ${fmt(r.kwh / A)} kWh l'anno; fila più lunga ${fmt(r.filaMax)} ore` }, fin(taglia) ? { v: taglia, dec: 1, u: "kW", et: "a 35 °C per coprire il 99 % delle ore", nota: `richiesta più alta ${fmt(piccoVero, 1)} kW; superati nell'1 % delle ore ${fmt(q99, 1)} kW` } : { v: "nessuna", et: "taglia che copre il 99 % delle ore", nota: "in quelle ore la macchina è ferma" }, { v: el, u: "kWh/anno", et: "di elettricità per il freddo" }, ...(due !== null ? [{ v: due, dec: 1, u: "kW", et: v.kw_inverno === null ? "di taglia in caldo (7/35) per l'estate" : "di taglia in caldo (7/35) per le due stagioni", nota: v.kw_inverno === null ? undefined : `d'inverno ne servono ${fmt(v.kw_inverno, 1)}` }] : [])],
        avvisi: [...(r.ferma ? [{ testo: `Nella serie ci sono ${fmt(r.ferma)} ore di richiesta con l'aria aspirata oltre il limite: la macchina si fermerebbe proprio nel momento peggiore.`, grave: true }] : []),
          ...(pdc ? [{ testo: basta ? "La pompa di calore scelta per l'inverno basta anche per il freddo indicato." : "La pompa di calore scelta per l'inverno non copre tutto il freddo indicato: riduci il carico con schermature, oppure aggiungi una macchina per l'estate.", grave: !basta }, { testo: "Se il freddo passa da un pavimento radiante, l'acqua fredda non toglie umidità all'aria: serve un deumidificatore, e la potenza in freddo ad acqua tiepida va letta a parte sul catalogo." }] : []),
          ...(due !== null && v.kw_inverno !== null && due > 1.3 * v.kw_inverno ? [{ testo: `Per coprire l'estate serve una taglia ${fmt(due / v.kw_inverno, 1)} volte quella dell'inverno: in mezza stagione la macchina sarebbe troppo grande e si accenderebbe e spegnerebbe spesso. Riduci il carico estivo o raffresca meno stanze insieme.`, grave: true }] : []),
          ...(v.ricircolo >= 10 ? [{ testo: "Prima di comprare una macchina più grande, prova a togliere l'aria che torna indietro: distanza dai muri, griglie libere, convogliatore sull'uscita." }] : []),
          { testo: "I dati meteo sono medie su una griglia di qualche chilometro: in città, su un tetto scuro o in un cortile l'aria può essere più calda. Metti i gradi in più nel campo apposito." }],
        grafici: [{ titolo: "Potenza che resta e freddo richiesto", tipo: "linee", x: ta, serie: [{ nome: "nel posto descritto", y: ta.map((z) => potenzaCaldo(z + su, m) * quota), colore: 1 }, { nome: "con aria libera", y: ta.map((z) => potenzaCaldo(z, m) * quota), colore: 2, tratto: "6 4" }, { nome: "freddo richiesto", y: ta.map(ca), colore: 3 }], assex: "aria esterna [°C]", assey: "kW", decx: 0 },
          { titolo: "Ore in cui la potenza non basta, anno per anno", tipo: "barre", x: anni.map(([a]) => String(a)), serie: [{ nome: "ore scoperte", y: anni.map(([, y]) => y.ore), colore: 1 }], assey: "ore/anno", nota: anni.some(([, y]) => y.n < 8700) ? "Il primo e l'ultimo anno possono essere incompleti." : undefined }],
        tabelle: [{ titolo: "Potenza alle alte temperature", testa: ["Aria esterna [°C]", "Aria alla macchina [°C]", "Potenza [kW]", "Rispetto a 35 °C [%]", "Con aria libera [kW]", "EER", "Freddo richiesto [kW]"], dec: [1, 1, 1, 0, 1, 2, 1], nota: pdc && v.ore_acs > 0 ? `Nel grafico e nelle ore scoperte la potenza è ridotta anche delle ${fmt(v.ore_acs, 1)} ore al giorno passate a fare acqua calda.` : undefined,
            righe: righe.map((z) => { const p = potenzaCaldo(z + su, m); return [z, z + su, p, perc(z), potenzaCaldo(z, m), p > 0 ? f.eer(z + su) : null, ca(z)]; }) },
          { titolo: "Anni veri", testa: ["Anno", "T massima [°C]", "Ore sopra 35 °C", "Ore sopra 38 °C", "Ore sopra 40 °C", "Ore scoperte", "Freddo che manca [kWh]"], dec: [null, 1, 0, 0, 0, 0, 0], righe: anni.map((y) => [nome(y), y[1].max, y[1].o35, y[1].o38, y[1].o40, y[1].ore, y[1].kwh]) },
          { titolo: "Quanto conta l'aria che torna indietro", testa: ["Aria riaspirata [%]", "Aria in più [°C]", "Ore scoperte all'anno", "Ore ferma all'anno", "Freddo che manca [kWh/anno]"], dec: [0, 1, 0, 1, 0], righe: casi.map((c) => [c.c, c.u, c.r.ore / A, c.r.ferma / A, c.r.kwh / A]) }],
      };
    },
    metodo: ["Aria alla macchina = aria esterna + gradi del posto + r / (1 − r) · ΔT, dove r è la quota riaspirata e ΔT il riscaldamento dell'aria che attraversa la macchina. Con la portata: ΔT = 1.000 · kW · (1 + 1/EER) / (0,34 · m³/h).",
      "Potenza: retta fra 35 °C e il secondo punto di catalogo (o con il calo per grado). Dalla temperatura di taglio scende in linea retta fino alla potenza rimasta al limite; oltre, la macchina è ferma.",
      "Per ogni ora degli anni veri si confronta la potenza con il freddo richiesto. Le medie per anno dividono per la durata della serie. L'EER segue il ciclo di Carnot tarato sul dato a 35 °C.",
      "Pompa di calore: il freddo richiesto è ridotto alla quota di stanze raffrescate insieme. Taglia per le due stagioni = la maggiore fra quella d'inverno e quella che d'estate copre il 99 % delle ore, riportata in caldo con il rapporto fra freddo e caldo."],
    limiti: ["Il freddo richiesto è trattato come solo calore sensibile e cresce con la temperatura esterna, fino a una volta e mezza quello di progetto. Se devi anche togliere umidità, la richiesta vera è più alta: aggiungila al freddo di progetto.", "Le protezioni vere dipendono da gas, ventilatori e sporco della batteria: conta il manuale.", "Le ore passate a fare acqua calda sono spalmate sulla giornata."],
    fonti: [["Bilancio di energia e miscela di due correnti d'aria", null]],
  };

  // ================================================================== 25. aria, torre o dry cooler
  const scaldaCondensatore = (q, eer) => q * (1 + 1 / eer);
  const evaporata = (kWh) => kWh / EVAPORA;                                     // m³
  const reintegro = (m3, cicli) => m3 * cicli / (cicli - 1);                     // evaporata + spurgo = evaporata/(C − 1)
  const aPerdere = (q, eer, dT) => scaldaCondensatore(q, eer) / (B.CW * dT);     // m³ (q in kWh) o m³/h (q in kW)
  // quota di freddo gratis con acqua a tfc: tutto sotto la mandata, niente sopra il ritorno
  const quotaGratis = (tfc, tw, tr) => Math.max(0, Math.min(1, (tr - tfc) / (tr - tw)));
  const ausiliari = (nom, q, picco, modo) => (modo === "fissa" ? nom : nom * Math.max(0.3, Math.min(1, q / picco)));
  const SOLUZIONI = [["aria", "Aria"], ["torre", "Torre"], ["dry", "Dry cooler"], ["adia", "Dry cooler adiabatico"], ["perdere", "Acqua a perdere"]];
  // o = { t, ur, p, q, mese, tw, tr, eerAria, eerAcqua, tCond, minCond, saltoCond, avvTorre, avvDry, auxTorre, auxDry (kW), modo, cicli, soglia, efficacia, ariaDry, gratis, scambiatore, perdere: { t, dT } }
  function condensazione(o) {
    const fa = daTarga(o.eerAria, 35, "aria", o.tw), fw = daTarga(o.eerAcqua, o.tCond, "acqua", o.tw);
    const r = Object.fromEntries(SOLUZIONI.map(([k]) => [k, { el: 0, comp: 0, aux: 0, m3: 0, oreTot: 0, orePar: 0, gratis: 0, mesi: new Array(12).fill(0) }])); let tot = 0, ore = 0, picco = 0, oreBagnate = 0;
    for (let i = 0; i < o.q.length; i++) if (o.q[i] > picco) picco = o.q[i];
    const metti = (s, k, q, comp, aux, m3, g) => { s.comp += comp; s.aux += aux; s.el += comp + aux; s.m3 += m3; s.mesi[k] += comp + aux; if (g >= 1) s.oreTot++; else if (g > 0) s.orePar++; s.gratis += g * q; };
    const acqua = (s, k, q, tSorg, nom, acquaPer) => {
      const g = o.gratis ? quotaGratis(tSorg + o.scambiatore, o.tw, o.tr) : 0, e = fw.eer(Math.max(o.minCond, tSorg)), comp = q * (1 - g) / e, caldo = q + comp;
      metti(s, k, q, comp, ausiliari(nom, q, picco, o.modo), acquaPer(caldo), g); };
    for (let i = 0; i < o.q.length; i++) {
      const q = o.q[i], te = o.t[i]; if (!(q > 0) || !fin(te) || !(o.ur[i] >= 0)) continue;
      const k = o.mese[i] - 1, tbu = Math.min(te, B.bulboUmido(te, o.ur[i], o.p)); tot += q; ore++;
      metti(r.aria, k, q, q / fa.eer(Math.max(PIATTA, te)), 0, 0, 0);
      acqua(r.torre, k, q, tbu + o.avvTorre, o.auxTorre, (c) => reintegro(evaporata(c), o.cicli));
      acqua(r.dry, k, q, te + o.avvDry, o.auxDry, () => 0);
      const giu = te > o.soglia ? o.efficacia * (te - tbu) : 0; if (giu > 0) oreBagnate++;
      acqua(r.adia, k, q, te - giu + o.avvDry, o.auxDry, (c) => (giu > 0 ? reintegro(evaporata(c * giu / o.ariaDry), o.cicli) : 0));   // l'aria scambia c e si scalda di ariaDry: bagnarla di «giu» gradi costa c·giu/ariaDry
      if (o.perdere) { const e = fw.eer(Math.max(o.minCond, o.perdere.t + o.perdere.dT - o.saltoCond)); metti(r.perdere, k, q, q / e, 0, aPerdere(q, e, o.perdere.dT), 0); }
    }
    return { r, tot, ore, picco, oreBagnate, fa, fw };
  }
  // dry cooler usato d'inverno per prendere calore: ore in cui la superficie gela e si copre di brina, e fila più lunga
  function geloDry(t, ur, p, mese, scarto) {
    let ore = 0, fila = 0, max = 0;
    for (let i = 0; i < t.length; i++) { const g = neiMesi(mese[i], 10, 4) && B.brina(t[i], ur[i], { dT: scarto, p }).kgPerKwh > 0; if (g) { ore++; fila++; if (fila > max) max = fila; } else fila = 0; }
    return { ore, max };
  }
  const condensa = {
    n: 25, id: "condensa", titolo: "Aria, torre o dry cooler", clima: true,
    domanda: "Dove conviene buttare il calore del gruppo frigo: nell'aria, in una torre o in un dry cooler, contando anche l'acqua.",
    gruppi: [
      gruppoCarico(500, 50, 18, 7, 21),
      { titolo: "Macchine", nota: "L'EER ad aria comprende i ventilatori; quello ad acqua è del solo gruppo, con l'acqua che entra al condensatore alla temperatura indicata e si scalda di 5 °C. Tutti e due sono di targa, con acqua fredda a 7 °C: il conto li porta alla mandata scritta. I valori di partenza sono esempi.", campi: [
        N("mandata", "Acqua fredda in mandata [°C]", 7, 4, 20, 1), N("ritorno", "Acqua fredda di ritorno [°C]", 12, 6, 28, 1), N("eer_aria", "EER ad aria con 35 °C fuori", 3.2, 1.5, 7, 2), N("eer_acqua", "EER ad acqua, solo gruppo", 5.5, 2, 12, 2), N("t_cond", "con acqua al condensatore a [°C]", 30, 15, 40, 1), N("min_cond", "Acqua al condensatore, minimo [°C]", 20, 8, 30, 1)] },
      { titolo: "Torre e dry cooler", nota: "L'acqua di torre si ferma qualche grado sopra il bulbo umido dell'aria, quella del dry cooler qualche grado sopra l'aria. Le differenze di partenza sono ipotesi. Cicli = quante volte i sali si concentrano prima dello spurgo: dipende dalla durezza dell'acqua.", campi: [
        N("avv_torre", "Torre: gradi sopra il bulbo umido", 4.5, 2, 12, 1), N("avv_dry", "Dry cooler: gradi sopra l'aria", 7, 3, 15, 1), N("aux_torre", "Torre: pompe e ventilatori [kW per 100 kW di freddo]", 2, 0, 10, 1), N("aux_dry", "Dry cooler: pompe e ventilatori [kW per 100 kW di freddo]", 3, 0, 10, 1),
        S("modo", "Pompe e ventilatori", [["carico", "seguono il carico (inverter)"], ["fissa", "sempre a piena potenza"]], "carico"), N("cicli", "Cicli di concentrazione", 4, 1.5, 12, 1), N("soglia", "Adiabatico: bagna l'aria sopra [°C]", 25, 10, 40, 1), N("efficacia", "Adiabatico: efficacia [%]", 70, 20, 95, 0), N("aria_dry", "Dry cooler: aria che si scalda di [°C]", 8, 3, 20, 1)] },
      { titolo: "Altre possibilità", campi: [C("gratis", "Usa torre o dry cooler per il freddo gratis, con uno scambiatore", true), N("scambiatore", "Scambiatore del freddo gratis [°C]", 2, 0.5, 6, 1, { se: (v) => v.gratis }), C("perdere", "Confronta anche l'acqua a perdere", false),
        N("t_acqua", "Acqua a perdere, in ingresso [°C]", 15, 5, 25, 1, { se: (v) => v.perdere }), N("dt_acqua", "Acqua a perdere, si scalda di [°C]", 15, 3, 35, 1, { se: (v) => v.perdere }), N("kwh_m3", "Energia dell'acquedotto [kWh/m³]", null, 0, 5, 2, { facoltativo: true, se: (v) => v.perdere }),
        C("inverno", "Il dry cooler deve anche prendere calore d'inverno", false), N("scarto", "Aria − superficie, d'inverno [°C]", 8, 2, 15, 1, { se: (v) => v.inverno })] },
      { titolo: "Prezzi (facoltativi)", campi: [N("prezzo_el", "Elettricità [€/kWh]", null, 0.01, 2, 3, { facoltativo: true }), N("prezzo_acqua", "Acqua, fognatura e depurazione [€/m³]", null, 0, 30, 2, { facoltativo: true }), N("tratta", "Torre: trattamento e manutenzione [€/anno]", null, 0, 500000, 0, { facoltativo: true })] },
    ],
    calcola(v, x) {
      const e = erroreCarico(v); if (e) return { errore: e };
      if (v.ritorno < v.mandata + 2) return { errore: "L'acqua di ritorno deve essere almeno 2 °C più calda della mandata." };
      const S0 = 5; if (v.aria_dry >= v.avv_dry + S0) return { errore: `L'aria del dry cooler non può uscire più calda dell'acqua che entra: il riscaldamento dell'aria deve stare sotto ${fmt(v.avv_dry + S0, 1)} °C.` };
      const s = x.serie, a = x.anni, o = { t: s.t, ur: s.ur, p: s.p, q: caricoDi(v, s.t, x.ore), mese: x.ore.mese, tw: v.mandata, tr: v.ritorno, eerAria: v.eer_aria, eerAcqua: v.eer_acqua, tCond: v.t_cond, minCond: v.min_cond, saltoCond: S0, avvTorre: v.avv_torre, avvDry: v.avv_dry, auxTorre: v.aux_torre * v.picco / 100, auxDry: v.aux_dry * v.picco / 100, modo: v.modo,
        cicli: v.cicli, soglia: v.soglia, efficacia: v.efficacia / 100, ariaDry: v.aria_dry, gratis: v.gratis, scambiatore: v.scambiatore, perdere: v.perdere ? { t: v.t_acqua, dT: v.dt_acqua } : null };
      const c = condensazione(o); if (!(c.tot > 0)) return { errore: "In questo comune, con questi dati, non serve mai freddo." };
      const voci = SOLUZIONI.filter(([k]) => k !== "perdere" || v.perdere), costo = (k) => sec(v.prezzo_el, c.r[k].el / a * v.prezzo_el + c.r[k].m3 / a * (v.prezzo_acqua || 0) + (k === "torre" ? v.tratta || 0 : 0));
      const R = c.r, risp = (k) => (R.aria.el - R[k].el) / a, primo = voci.filter(([k]) => k !== "perdere").reduce((m, y) => (R[y[0]].el < R[m[0]].el ? y : m)), perKwh = risp("torre") > 0 ? R.torre.m3 / a / (risp("torre") / 1000) : null;
      const nomeCosto = v.prezzo_el ? voci.filter(([k]) => k !== "perdere").reduce((m, y) => (costo(y[0]) < costo(m[0]) ? y : m)) : null, w = v.inverno ? geloDry(s.t, s.ur, s.p, x.ore.mese, v.scarto) : null;
      // ore peggiori sugli anni veri: temperatura superata nello 0,4 % delle ore
      const sr = x.serieReale, tu = Float64Array.from(sr.t, (z, i) => (z > 15 && sr.ur[i] >= 0 ? B.bulboUmido(z, sr.ur[i], sr.p) : NaN)), teP = B.quantile(sr.t, 0.996), nT = sr.t.reduce((n, z) => n + (fin(z) ? 1 : 0), 0), nU = tu.reduce((n, z) => n + (fin(z) ? 1 : 0), 0), tuP = nU ? B.quantile(tu, Math.max(0, 1 - 0.004 * nT / nU)) : teP;
      const esito = primo[0] === "aria" ? "la macchina ad aria consuma meno delle altre" : `${primo[0] === "torre" ? "la torre" : `il ${primo[1].toLowerCase()}`} consuma meno: ${fmt(risp(primo[0]))} kWh l'anno in meno dell'aria`, acquaP = R[primo[0]].m3 / a;
      return {
        frase: `A ${x.comune} ${esito}${acquaP > 0.5 ? `, ma usa ${fmt(acquaP)} m³ d'acqua` : ""}.${nomeCosto ? ` Con i tuoi prezzi la spesa più bassa è con: ${nomeCosto[1].toLowerCase()}.` : ""}`,
        cifre: [{ v: c.tot / a / 1000, dec: 1, u: "MWh/anno", et: "di freddo da produrre" }, { v: risp("torre"), u: "kWh/anno", et: "risparmiati con la torre rispetto all'aria" }, { v: R.torre.m3 / a, u: "m³/anno", et: "d'acqua per la torre" }, { v: perKwh, dec: 1, u: "m³/MWh", et: "d'acqua per ogni MWh elettrico risparmiato con la torre" }, { v: risp("dry"), u: "kWh/anno", et: "risparmiati con il dry cooler rispetto all'aria" }, ...(v.gratis ? [{ v: R.dry.oreTot / a, u: "ore/anno", et: "di freddo tutto gratis con il dry cooler", nota: `con la torre ${fmt(R.torre.oreTot / a)}` }] : [])],
        avvisi: [{ testo: "Torri e sistemi che bagnano l'aria vanno progettati e gestiti seguendo le linee guida nazionali per la prevenzione e il controllo della legionellosi. Metti nel conto trattamento dell'acqua, controlli e manutenzione.", grave: true },
          ...(v.perdere ? [{ testo: `L'acqua a perdere è mostrata solo per confronto: consuma ${fmt(R.perdere.m3 / a)} m³ l'anno. È uno spreco d'acqua, può essere vietata dal Comune o dal gestore e lo scarico va autorizzato.`, grave: true }] : []),
          ...(v.prezzo_el && v.prezzo_acqua === null ? [{ testo: "Manca il prezzo dell'acqua: la spesa di torre, adiabatico e acqua a perdere è sottostimata." }] : []),
          ...(v.prezzo_el && v.tratta === null ? [{ testo: "Manca la spesa per trattamento e manutenzione della torre." }] : []),
          ...(v.inverno ? [{ testo: `Da ottobre ad aprile la superficie del dry cooler si coprirebbe di brina per ${fmt(w.ore / a)} ore l'anno, fino a ${fmt(w.max)} ore di fila. Una macchina ad acqua con dry cooler di solito non sa sbrinarlo: chiedi al costruttore come si fa.`, grave: w.ore / a > 50 }] : []),
          ...(v.gratis && R.torre.oreTot + R.dry.oreTot > 0 ? [{ testo: "Il freddo gratis serve solo se d'inverno c'è davvero un carico di freddo: qui è la parte costante che hai scritto. Sotto zero l'acqua della torre e del dry cooler va protetta dal gelo." }] : [])],
        grafici: [{ titolo: "Consumo elettrico mese per mese", tipo: "barre", x: MESI, serie: voci.slice(0, 3).map(([k, n], i) => ({ nome: n.toLowerCase(), y: R[k].mesi.map((y) => y / a), colore: [1, 2, 5][i] })), assey: "kWh/mese" }],
        tabelle: [{ titolo: "Confronto in un anno", testa: ["Soluzione", "Gruppo [kWh]", "Pompe e ventilatori [kWh]", "Totale [kWh]", "EER di impianto", "Acqua [m³]", ...(v.prezzo_el ? ["Spesa [€]"] : [])], dec: [null, 0, 0, 0, 2, 0, 0], nota: "L'EER di impianto divide il freddo per tutta l'elettricità: è l'unico numero da confrontare. Le pompe dell'acqua refrigerata sono uguali per tutti e non ci sono.",
            righe: voci.map(([k, n]) => [n, R[k].comp / a, R[k].aux / a, R[k].el / a, c.tot / R[k].el, R[k].m3 / a, ...(v.prezzo_el ? [costo(k)] : [])]) },
          ...(v.gratis ? [{ titolo: "Freddo gratis", testa: ["Con", "Ore all'anno, tutto", "Ore all'anno, in parte", "Freddo gratis [kWh/anno]", "Del totale [%]"], dec: [null, 0, 0, 0, 1], righe: [["Torre", "torre"], ["Dry cooler", "dry"]].map(([n, k]) => [n, R[k].oreTot / a, R[k].orePar / a, R[k].gratis / a, 100 * R[k].gratis / c.tot]) }] : []),
          { titolo: "Nelle ore più calde degli anni veri", testa: ["Soluzione", "Aria o acqua al condensatore [°C]", "EER del gruppo"], dec: [null, 1, 2], nota: `Aria a ${fmt(teP, 1)} °C e bulbo umido a ${fmt(tuP, 1)} °C, superati ciascuno nello 0,4 % delle ore.`, righe: [["Aria", teP, c.fa.eer(teP)], ["Torre", Math.max(v.min_cond, tuP + v.avv_torre), c.fw.eer(Math.max(v.min_cond, tuP + v.avv_torre))], ["Dry cooler", Math.max(v.min_cond, teP + v.avv_dry), c.fw.eer(Math.max(v.min_cond, teP + v.avv_dry))]] },
          ...(v.perdere ? [{ titolo: "Acqua a perdere", testa: ["Voce", "Valore"], dec: [null, 2], righe: [["Portata al carico massimo [m³/h]", aPerdere(c.picco, c.fw.eer(Math.max(v.min_cond, v.t_acqua + v.dt_acqua - S0)), v.dt_acqua)], ["Elettricità risparmiata rispetto all'aria [kWh/anno]", risp("perdere")], ["tolta l'energia dell'acquedotto [kWh/anno]", v.kwh_m3 === null ? null : risp("perdere") - v.kwh_m3 * R.perdere.m3 / a], ["Litri per kWh risparmiato", risp("perdere") > 0 ? 1000 * R.perdere.m3 / a / risp("perdere") : null]] }] : [])],
      };
    },
    metodo: ["Per ogni ora con carico: acqua al condensatore = bulbo umido + avvicinamento (torre) oppure aria + avvicinamento (dry cooler), mai sotto il minimo. L'EER segue il ciclo di Carnot tarato sul dato scritto, con un salto fisso agli scambiatori.",
      "Calore da smaltire = freddo + elettricità del gruppo. Acqua evaporata [m³] = calore [kWh] / 675; spurgo = evaporata / (cicli − 1). È un massimo: una parte del calore, soprattutto d'inverno, va via senza evaporare.",
      "Adiabatico: sopra la soglia l'aria si raffredda di efficacia · (aria − bulbo umido). L'acqua serve solo a raffreddare l'aria che passa: calore smaltito · gradi tolti / (riscaldamento dell'aria · 675).",
      "Freddo gratis: se l'acqua di torre o dry cooler, più lo scambiatore, è sotto la mandata, il gruppo è spento. Fra mandata e ritorno la quota è (ritorno − acqua) / (ritorno − mandata).",
      "Acqua a perdere [m³] = calore [kWh] / (1,163 · gradi di cui si scalda). Sotto 13 °C fuori la macchina ad aria tiene la condensazione costante (ipotesi di EuGEnio)."],
    limiti: ["Non contano la resa a carico parziale, il glicole e lo sporco, che cambiano anche il confronto.", "L'avvicinamento è tenuto costante: quello vero della torre cresce quando l'aria è fredda, quindi il freddo gratis con la torre è un po' ottimista.", "L'acqua spruzzata e non evaporata dell'adiabatico può essere di più: dipende dalla macchina.", "La macchina ad aria è senza batteria di freddo gratis."],
    fonti: [["U.S. Department of Energy, gestione delle torri: evaporazione, spurgo e cicli di concentrazione (in inglese)", "https://www.energy.gov/node/849241"], ["Istituto Superiore di Sanità, EpiCentro: linee guida nazionali sulla legionellosi (7 maggio 2015)", "https://www.epicentro.iss.it/legionellosi/documentazione-italia"]],
  };

  // ================================================================== 26. pompe che girano per niente
  // potenza elettrica della pompa a portata g: H = Hfissa + (Hn − Hfissa)·(g/gn)²; fisse = quota della potenza di targa persa in motore e inverter
  function pompaA(g, o) { if (!(g > 0)) return 0; const k = g / o.gn, h = o.h * (o.hFissa + (1 - o.hFissa) * k * k), n = B.pompaKW(o.gn, o.h, o.rend); return o.fisse * n + (1 - o.fisse) * B.pompaKW(g, h, o.rend); }
  // o = { q, accesa: i → bool, picco, dt, gn (portata di oggi), gmin, h, rend, hFissa, fisse }
  function pompaggio(o) {
    const gp = B.portata(1, o.dt), nomi = ["oggi", "costante", "scende", "spenta"], r = Object.fromEntries(nomi.map((k) => [k, { kwh: 0, m3: 0, ore: 0 }])), cl = [1, 2, 3, 4, 5], fasce = new Array(6).fill(0); let tot = 0, vuote = 0, kwhVuote = 0, freddoTot = 0;
    const P = { gn: o.gn, h: o.h, rend: o.rend, hFissa: 0, fisse: 0 }, piena = B.pompaKW(o.gn, o.h, o.rend), pc = { ...P, hFissa: o.hFissa, fisse: o.fisse }, ps = { ...P, hFissa: 0, fisse: o.fisse };
    const metti = (k, p, g) => { r[k].kwh += p; r[k].m3 += g; r[k].ore++; };
    for (let i = 0; i < o.q.length; i++) {
      const q = o.q[i]; freddoTot += q; if (!o.accesa(i) && !(q > 0)) continue; tot += q;
      const g = Math.min(o.gn, Math.max(o.gmin, q * gp)); metti("oggi", piena, o.gn); metti("costante", pompaA(g, pc), g); metti("scende", pompaA(g, ps), g);
      if (q > 0) { metti("spenta", pompaA(g, ps), g); const d = B.potenza(o.gn, 1); let k = cl.findIndex((c) => q / d < c); if (k < 0) k = 5; fasce[k]++; } else { vuote++; kwhVuote += piena; }
    }
    return { r, piena, tot, vuote, kwhVuote, fasce, dtMedio: (k) => (r[k].m3 > 0 ? tot / (B.CW * r[k].m3) : null) };
  }
  const pompe = {
    n: 26, id: "pompe", titolo: "Pompe che girano per niente", clima: true,
    domanda: "Quanta elettricità prendono le pompe dell'acqua fredda quando il salto di temperatura è basso, e quanta se ne può togliere.",
    gruppi: [
      gruppoCarico(400, 0, 18, 7, 21),
      { titolo: "Pompe di oggi", nota: "Oggi le pompe girano a portata fissa. Portata di progetto [m³/h] = kW / (1,163 · salto). Se conosci la portata vera scrivila. Oppure ricavala da una misura: salto fra ritorno e mandata, e potenza resa in quel momento.", campi: [
        N("dt_prog", "Salto di progetto fra ritorno e mandata [°C]", 5, 2, 15, 1), N("portata", "Portata di oggi [m³/h]", null, 0.1, 10000, 1, { facoltativo: true }), N("dt_mis", "Oppure: salto misurato [°C]", null, 0.3, 20, 1, { facoltativo: true, se: (v) => v.portata === null }), N("kw_mis", "con potenza resa di [kW]", null, 0.1, 20000, 1, { facoltativo: true, se: (v) => v.portata === null }),
        N("prevalenza", "Prevalenza [m]", 25, 1, 100, 1), N("rend", "Rendimento di pompa e motore [%]", 60, 10, 90, 0), S("giro", "Le pompe girano", [["stagione", "sempre, nei mesi indicati"], ["carico", "solo quando serve freddo"], ["anno", "sempre, tutto l'anno"]], "stagione"), S("mese_da", "Dal mese di", voceMesi, "5", { se: (v) => v.giro === "stagione" }), S("mese_a", "al mese di", voceMesi, "9", { se: (v) => v.giro === "stagione" })] },
      { titolo: "Pompe a portata variabile", nota: "Servono valvole a due vie: con quelle a tre vie la portata non scende. La portata minima del gruppo frigo è sul manuale.", campi: [
        N("g_min", "Portata minima [% di oggi]", 50, 10, 100, 0), N("h_fissa", "Prevalenza tenuta fissa [%]", 50, 0, 100, 0), N("fisse", "Perdite fisse di motore e inverter [%]", 5, 0, 30, 0)] },
      { titolo: "Gruppo frigo e prezzo", campi: [N("eer", "EER con 35 °C fuori", 3.2, 1.5, 9, 2), N("macchine", "Macchine uguali in parallelo", 2, 1, 8, 0), N("prezzo_el", "Elettricità [€/kWh]", null, 0.01, 2, 3, { facoltativo: true })] },
    ],
    calcola(v, x) {
      const e = erroreCarico(v); if (e) return { errore: e };
      if (v.portata === null && (v.dt_mis === null) !== (v.kw_mis === null)) return { errore: "Per ricavare la portata servono sia il salto misurato sia la potenza resa in quel momento." };
      const gp = B.portata(v.picco, v.dt_prog), gn = v.portata !== null ? v.portata : v.dt_mis !== null ? B.portata(v.kw_mis, v.dt_mis) : gp, { t } = x.serie, q = caricoDi(v, t, x.ore), a = x.anni, da = +v.mese_da, al = +v.mese_a;
      if (gn < 0.3 * gp) return { errore: `Con ${fmt(gn, 1)} m³/h il salto al carico di progetto supererebbe ${fmt(v.picco / (B.CW * gn))} °C: controlla portata, salto e potenza.` };
      const accesa = v.giro === "carico" ? (i) => q[i] > 0 : v.giro === "anno" ? () => true : (i) => neiMesi(x.ore.mese[i], da, al);
      const r = pompaggio({ q, accesa, dt: v.dt_prog, gn, gmin: gn * v.g_min / 100, h: v.prevalenza, rend: v.rend / 100, hFissa: v.h_fissa / 100, fisse: v.fisse / 100 }); if (!(r.tot > 0)) return { errore: "In questo comune, con questi dati, non serve mai freddo." };
      const f = B.frigo({ eer: v.eer, tw: 7, ts: 35, fonte: "aria" }), n = Math.round(v.macchine), kM = Math.ceil(gn / (gp / n) - 1e-9); let el = 0, orePiu = 0, oreC = 0, su = 0;
      for (let i = 0; i < t.length; i++) if (q[i] > 0) { const c = 1 / f.eer(Math.max(PIATTA, t[i])); el += q[i] * c; su += c; oreC++; if (Math.min(n, kM) > Math.ceil(q[i] / (v.picco / n) - 1e-9)) orePiu++; }
      const inv = su / oreC, R = r.r, voci = [["oggi", "Oggi, fissa"], ["costante", "Variabile A"], ["scende", "Variabile B"], ["spenta", "B, mai a vuoto"]], tutto = (k) => R[k].kwh * (1 + inv), risp = (tutto("oggi") - tutto("spenta")) / a, rc = (tutto("oggi") - tutto("costante")) / a, basse = r.fasce[0] + r.fasce[1], nF = ["<1", "1–2", "2–3", "3–4", "4–5", "≥5"];
      return {
        frase: `Le pompe consumano ${fmt(R.oggi.kwh / a)} kWh l'anno, il ${fmt(100 * R.oggi.kwh / el)} % di quanto consuma il gruppo frigo. Con la portata variabile e le pompe spente quando non serve freddo scendono a ${fmt(R.spenta.kwh / a)}. In più il gruppo frigo risparmia ${fmt(risp - (R.oggi.kwh - R.spenta.kwh) / a)} kWh, perché le pompe scaldano meno l'acqua.`,
        cifre: [{ v: r.piena, dec: 1, u: "kW", et: "assorbiti dalle pompe oggi", nota: `${fmt(gn, 1)} m³/h; di progetto ${fmt(gp, 1)}` }, { v: r.dtMedio("oggi"), dec: 1, u: "°C", et: "salto medio dell'acqua oggi" }, { v: r.vuote / a, u: "ore/anno", et: "con le pompe accese senza richiesta", nota: `${fmt(r.kwhVuote / a)} kWh` }, { v: basse / a, u: "ore/anno", et: "con salto sotto 2 °C e richiesta di freddo" }, { v: risp, u: "kWh/anno", et: "risparmiabili fra pompe e gruppo frigo" }, ...(v.prezzo_el ? [{ v: risp * v.prezzo_el, u: "€/anno", et: "risparmiati con il tuo prezzo" }] : [])],
        avvisi: [...(gn > 1.15 * gp ? [{ testo: `La portata di oggi è ${fmt(gn / gp, 1)} volte quella di progetto: prima di cambiare pompe, riporta la portata al valore giusto.`, grave: true }] : []), ...(R.oggi.kwh / a < 3000 ? [{ testo: "Le pompe sono piccole: il risparmio possibile è poco in assoluto." }] : []),
          ...(n > 1 && orePiu ? [{ testo: `Con la portata fissa di oggi servono ${fmt(Math.min(n, kM))} macchine aperte all'acqua, mentre per ${fmt(orePiu / a)} ore l'anno ne basterebbero meno per il carico: l'acqua che passa in una macchina spenta torna in mandata calda.` }] : []),
          { testo: "Non scendere mai sotto la portata minima dell'evaporatore: rischia di gelare. Se regoli le pompe sul salto di temperatura, controlla che il terminale più lontano riceva acqua." }],
        grafici: [{ titolo: "Elettricità delle pompe", tipo: "barre", x: ["oggi", "A", "B", "B spente"], serie: [{ nome: "pompe", y: voci.map(([k]) => R[k].kwh / a), colore: 2 }], assey: "kWh/anno", nota: "Portata variabile. A: una parte della prevalenza resta fissa. B: tutta la prevalenza scende con la portata. L'ultima barra è la B con le pompe spente quando non serve freddo." },
          { titolo: "Salto dell'acqua oggi, nelle ore con richiesta", tipo: "barre", x: nF, serie: [{ nome: "ore", y: r.fasce.map((y) => y / a), colore: 1 }], assex: "ritorno − mandata [°C]", assey: "ore/anno" }],
        tabelle: [{ titolo: "Confronto in un anno", testa: ["Pompe", "Ore accese", "Salto medio [°C]", "Pompe [kWh]", "Gruppo frigo in più per il calore delle pompe [kWh]", "EER con le pompe", ...(v.prezzo_el ? ["Spesa [€]"] : [])], dec: [null, 0, 1, 0, 0, 2, 0], nota: rc < 0 ? "Con questi dati la sola portata variabile non fa risparmiare: controlla portata minima e prevalenza fissa." : undefined,
          righe: voci.map(([k, nome]) => [nome, R[k].ore / a, r.dtMedio(k), R[k].kwh / a, R[k].kwh * inv / a, r.tot / (el + tutto(k)), ...(v.prezzo_el ? [tutto(k) / a * v.prezzo_el] : [])]) }],
      };
    },
    metodo: ["Portata [m³/h] = kW / (1,163 · salto). Pompa [kW] = portata · prevalenza / (367 · rendimento), con la prevalenza in metri.",
      "A portata variabile: prevalenza = parte fissa + parte che cala con il quadrato della portata; la portata segue il carico con il salto di progetto, fra il minimo e quella di oggi. Le perdite fisse di motore e inverter non scendono mai.",
      "Tutta l'elettricità delle pompe è contata come calore che finisce nell'acqua: il gruppo frigo la deve togliere, con il suo EER medio."],
    limiti: ["Il rendimento della pompa è costante: ai bassi regimi quello vero cala, e il risparmio è un po' più piccolo.", "Con valvole a tre vie la portata non scende anche se cambi le pompe.", "Una parte del calore del motore resta nel locale e non nell'acqua."],
    fonti: [["Bilancio di energia e potenza idraulica di una pompa", null]],
  };

  // ================================================================== 27. piccolo freddo fuori stagione
  // banchi frigo e apparecchi: calore netto dato al locale [kW]. merce in kg/h, cp in kJ/(kg·K); elettricità misurata = tutta quella del banco
  const calorMerce = (kgh, dT, cp) => kgh * cp * dT / 3600;
  const caricoBanchi = (el, eer, merce, dentro) => (dentro ? el + merce : merce - el * eer);
  // o = { t, attiva: i → bool, mese, L, kwC, eerC, minC, pompeC, kwP, eerP, auxP, tw, tr, avv, auxF, cd }
  function fuoriStagione(o) {
    const fc = daTarga(o.eerC, 35, "aria", o.tw), fp = daTarga(o.eerP, 35, "aria", o.tw);
    const kC = (L) => B.caricoParziale(L / o.kwC, { phiMin: o.minC, cd: o.cd }), r = { centrale: 0, piccolo: 0, gratis: 0 }, mesi = { centrale: new Array(12).fill(0), piccolo: new Array(12).fill(0), gratis: new Array(12).fill(0) }; let ore = 0, sC = 0, sP = 0, oreTot = 0, orePar = 0;
    for (let i = 0; i < o.t.length; i++) {
      const te = o.t[i]; if (!fin(te) || !o.attiva(i)) continue;
      const k = o.mese[i] - 1, ta = Math.max(PIATTA, te), c = 1 / fc.eer(ta), p = 1 / fp.eer(ta), g = quotaGratis(te + o.avv, o.tw, o.tr), ec = o.L * c / kC(o.L) + o.pompeC, ep = o.L * p + o.auxP, eg = o.L * (1 - g) * p + (g < 1 ? o.auxP : 0) + (g > 0 ? o.auxF : 0);
      const usa = Math.min(eg, ep); ore++; sC += c; sP += p; r.centrale += ec; r.piccolo += ep; r.gratis += usa; mesi.centrale[k] += ec; mesi.piccolo[k] += ep; mesi.gratis[k] += usa; if (eg < ep) { if (g >= 1) oreTot++; else orePar++; }
    }
    // carico oltre il quale la centrale consuma meno di un piccolo gruppo fatto per quel carico (stesso EER, ausiliari in proporzione)
    const diff = (L) => L * sC / kC(L) + o.pompeC * ore - L * sP - o.auxP * ore * L / o.L; let soglia = Infinity;
    if (ore > 0 && diff(o.kwC) < 0) { let a = 0, b = o.kwC; for (let j = 0; j < 50; j++) { const m = (a + b) / 2; if (diff(m) > 0) a = m; else b = m; } soglia = b; }
    return { ...r, mesi, ore, oreTot, orePar, soglia, eerC: ore ? o.L * ore / r.centrale : null, eerP: ore ? o.L * ore / r.piccolo : null, eerG: ore ? o.L * ore / r.gratis : null };
  }
  const piccolo = {
    n: 27, id: "fuori-stagione", titolo: "Piccolo freddo fuori stagione", clima: true,
    domanda: "Per pochi kW di freddo d'inverno conviene tenere acceso il gruppo grande, mettere un piccolo gruppo dedicato o usare il freddo di fuori.",
    gruppi: [
      { titolo: "Freddo che serve sempre", nota: "Per esempio un locale server, un'apparecchiatura medica, un laboratorio o un negozio con banchi frigo. Il condensatore nel locale scalda; quello fuori raffresca il locale, tranne il calore che arriva con la merce.", campi: [
        S("origine", "Il carico", [["scrivo", "lo scrivo io"], ["stimo", "lo stimo da apparecchi e banchi frigo"]], "scrivo"), N("kw", "Freddo che serve [kW]", 20, 0.5, 2000, 1, { se: (v) => v.origine !== "stimo" }),
        N("apparecchi", "Apparecchi accesi nel locale [kW elettrici]", 15, 0, 2000, 1, { se: (v) => v.origine === "stimo" }), N("banchi", "Banchi frigo [kW elettrici medi]", 2, 0, 500, 1, { se: (v) => v.origine === "stimo" }), S("condensatore", "Condensatore dei banchi", [["dentro", "nel locale"], ["fuori", "all'esterno"]], "dentro", { se: (v) => v.origine === "stimo" }), N("eer_banchi", "EER dei banchi", 2.5, 0.8, 6, 1, { se: (v) => v.origine === "stimo" && v.condensatore === "fuori" }),
        N("merce", "Merce messa nei banchi [kg/h]", 0, 0, 20000, 0, { se: (v) => v.origine === "stimo" }), N("dt_merce", "La merce si raffredda di [°C]", 15, 0, 60, 0, { se: (v) => v.origine === "stimo" }), N("cp_merce", "Calore specifico della merce [kJ/(kg·°C)]", 3.5, 1, 4.2, 1, { se: (v) => v.origine === "stimo" }),
        N("ora_da", "Dalle ore", 0, 0, 23, 0), N("ora_a", "Alle ore", 24, 0, 24, 0), S("giorni", "Giorni", GIORNI, "tutti"), S("mese_da", "La centrale è già accesa per l'edificio da", voceMesi, "5"), S("mese_a", "fino a", voceMesi, "9")] },
      { titolo: "Centrale di oggi", campi: [N("kw_grande", "Potenza della macchina accesa [kW]", 400, 2, 20000, 0), N("eer_grande", "EER con 35 °C fuori", 3, 1.5, 7, 2, { aiuto: "Di targa, con acqua fredda a 7 °C: il conto lo porta alla mandata scritta sotto." }), N("min_grande", "Potenza minima [%]", 25, 3, 100, 0), N("cd", "Resa persa con gli accendi e spegni [%]", 15, 0, 50, 0), N("pompe_grande", "Pompe della centrale accese [kW elettrici]", 8, 0, 500, 1)] },
      { titolo: "Piccolo gruppo o split dedicato", campi: [N("eer_piccolo", "EER con 35 °C fuori", 3.2, 1.5, 7, 2, { aiuto: "Di targa, con acqua fredda a 7 °C. Per uno split togli circa il 3 % per ogni grado di mandata sopra 7 °C: la sua targa non dipende dall'acqua." }), N("aux_piccolo", "Pompa e ventilatori [kW elettrici]", 0.4, 0, 100, 2)] },
      { titolo: "Freddo gratis", nota: "Un dry cooler raffredda l'acqua con l'aria di fuori; il piccolo gruppo fa il resto. I gradi sono la somma di dry cooler e scambiatore.", campi: [N("mandata", "Acqua che basta ai terminali [°C]", 12, 5, 24, 1), N("ritorno", "Acqua di ritorno [°C]", 17, 7, 32, 1), N("avv", "Acqua più calda dell'aria di [°C]", 8, 2, 20, 1), N("aux_dry", "Pompe e ventilatori del dry cooler [kW elettrici]", 1, 0, 100, 2)] },
      { titolo: "Prezzi (facoltativi)", campi: [N("prezzo_el", "Elettricità [€/kWh]", null, 0.01, 2, 3, { facoltativo: true }), N("costo_piccolo", "Costo del piccolo gruppo [€]", null, 0, 1000000, 0, { facoltativo: true }), N("costo_dry", "Costo in più per il freddo gratis [€]", null, 0, 1000000, 0, { facoltativo: true })] },
    ],
    calcola(v, x) {
      const merce = calorMerce(v.merce, v.dt_merce, v.cp_merce), banchi = caricoBanchi(v.banchi, v.eer_banchi, merce, v.condensatore === "dentro"), L = v.origine === "stimo" ? v.apparecchi + banchi : v.kw;
      if (!(L > 0.05)) return { errore: "Con questi apparecchi il locale non ha bisogno di freddo: i banchi con il condensatore fuori lo raffrescano già." };
      if (L > v.kw_grande) return { errore: "Il freddo che serve supera la potenza della macchina della centrale: controlla i due valori." };
      if (v.ritorno < v.mandata + 2) return { errore: "L'acqua di ritorno deve essere almeno 2 °C più calda della mandata." };
      const o = x.ore, da = +v.mese_da, al = +v.mese_a, a = x.anni, attiva = (i) => !neiMesi(o.mese[i], da, al) && inOrario(o.ora[i], v.ora_da, v.ora_a) && !(v.giorni === "feriali" && o.dow[i] > 4);
      const r = fuoriStagione({ t: x.serie.t, attiva, mese: o.mese, L, kwC: v.kw_grande, eerC: v.eer_grande, minC: v.min_grande / 100, cd: v.cd / 100, pompeC: v.pompe_grande, eerP: v.eer_piccolo, auxP: v.aux_piccolo, tw: v.mandata, tr: v.ritorno, avv: v.avv, auxF: v.aux_dry });
      if (!r.ore) return { errore: "La centrale risulta accesa per l'edificio in tutti i mesi: non resta nessuna ora fuori stagione." };
      const voci = [["centrale", "Gruppo grande", r.eerC], ["piccolo", "Piccolo gruppo dedicato", r.eerP], ["gratis", "Freddo gratis e piccolo gruppo", r.eerG]], risp = (r.centrale - r.piccolo) / a, rispG = (r.piccolo - r.gratis) / a, E = v.prezzo_el, rientro = (costo, kwh) => (kwh > 0 ? costo / (kwh * E) : Infinity), ordine = [8, 9, 10, 11, 0, 1, 2, 3, 4, 5, 6, 7].filter((k) => !neiMesi(k + 1, da, al));
      return {
        frase: risp > 0 ? `Per ${fmt(L, 1)} kW di freddo fuori stagione il gruppo grande consuma ${fmt(r.centrale / a)} kWh l'anno, un piccolo gruppo dedicato ${fmt(r.piccolo / a)}: ${fmt(risp)} in meno.${rispG > 1 ? ` Con il freddo gratis ne togli altri ${fmt(rispG)}.` : ""}` : `Con questi dati il gruppo grande consuma ${fmt(r.centrale / a)} kWh l'anno, non più del piccolo gruppo dedicato (${fmt(r.piccolo / a)}).`,
        cifre: [{ v: r.ore / a, u: "ore/anno", et: "di freddo fuori stagione" }, { v: 100 * L / v.kw_grande, dec: 1, u: "%", et: "della potenza del gruppo grande", nota: `il suo minimo è ${fmt(v.min_grande)} %` }, { v: risp, u: "kWh/anno", et: "risparmiati con il piccolo gruppo" }, { v: rispG, u: "kWh/anno", et: "in più con il freddo gratis", nota: `tutto gratis per ${fmt(r.oreTot / a)} ore, in parte per ${fmt(r.orePar / a)}` }, fin(r.soglia) ? { v: r.soglia, dec: 0, u: "kW", et: "di carico oltre cui conviene la centrale" } : { v: "mai", et: "la centrale consuma meno di un gruppo dedicato", nota: "a nessun carico fino alla sua potenza" },
          ...(E && v.costo_piccolo !== null ? [{ v: rientro(v.costo_piccolo, risp), dec: 1, u: "anni", et: "per ripagare il piccolo gruppo" }] : []), ...(E && v.costo_dry !== null ? [{ v: rientro(v.costo_dry, rispG), dec: 1, u: "anni", et: "per ripagare il freddo gratis" }] : [])],
        avvisi: [...(L < v.kw_grande * v.min_grande / 100 ? [{ testo: "Il carico è sotto la potenza minima del gruppo grande: la macchina si accende e si spegne di continuo, con più usura e acqua a temperatura variabile.", grave: true }] : []),
          ...(v.origine === "stimo" && v.condensatore === "fuori" ? [{ testo: "Non contare sul fresco regalato dai banchi quando scegli la macchina estiva: se si fermano o si svuotano, il carico sale." }] : []),
          { testo: "Un freddo che non può mancare vuole una riserva: conta due macchine piccole, oppure tieni la centrale pronta come scorta." }, { testo: "Il dry cooler all'aperto vuole acqua con antigelo, che toglie un po' di resa." }],
        grafici: [{ titolo: "Consumo fuori stagione, mese per mese", tipo: "barre", x: ordine.map((k) => MESI[k]), serie: voci.map(([k, n], i) => ({ nome: n.toLowerCase(), y: ordine.map((j) => r.mesi[k][j] / a), colore: [1, 2, 5][i] })), assey: "kWh/mese" }],
        tabelle: [{ titolo: "Confronto in un anno, solo fuori stagione", testa: ["Soluzione", "Elettricità [kWh]", "EER con pompe e ventilatori", ...(E ? ["Spesa [€]"] : [])], dec: [null, 0, 2, 0], righe: voci.map(([k, n, e]) => [n, r[k] / a, e, ...(E ? [r[k] / a * E] : [])]) },
          ...(v.origine === "stimo" ? [{ titolo: "Da dove viene il carico", testa: ["Voce", "kW"], dec: [null, 2], righe: [["Apparecchi", v.apparecchi], ["Banchi frigo, merce compresa", banchi], ["di cui calore tolto alla merce", merce], ["Totale", L]], nota: "L'elettricità dei banchi è quella misurata al contatore, che comprende già il lavoro per raffreddare la merce." }] : [])],
      };
    },
    metodo: ["Si contano solo i mesi in cui la centrale non è già accesa per l'edificio. Gruppo grande: freddo / (EER · perdita per accendi e spegni) + pompe della centrale, sempre accese. Piccolo gruppo: freddo / EER + i suoi ausiliari.",
      "L'EER segue il ciclo di Carnot tarato sul dato a 35 °C; sotto 13 °C fuori resta costante, perché la macchina tiene alta la condensazione (ipotesi di EuGEnio).",
      "Freddo gratis: acqua = aria + gradi indicati. Sotto la mandata basta da sola; fra mandata e ritorno copre la quota (ritorno − acqua) / (ritorno − mandata). Si usa solo nelle ore in cui consuma meno del piccolo gruppo.",
      "Banchi con condensatore nel locale: calore = elettricità + calore tolto alla merce. Con condensatore fuori: calore = calore tolto alla merce − elettricità · EER. Calore della merce [kW] = kg/h · calore specifico · gradi / 3.600."],
    limiti: ["Le macchine devono poter lavorare in freddo con aria sotto zero: chiedi il limite al costruttore.", "La potenza del gruppo grande è tenuta uguale a quella di targa: con aria fresca è più alta, quindi lavora ancora più lontano dal suo minimo.", "Luci e ventilatori dentro i banchi con condensatore fuori sono trascurati.", "Non è contato il congelamento della merce.", "Un carico variabile va provato più volte con valori diversi."],
    fonti: [["Bilancio di energia e di massa", null]],
  };

  // ================================================================== 28. accumulo notturno e fasce
  // lunedì di Pasqua del calendario gregoriano → mese·100 + giorno
  function pasquetta(a) {
    const g = a % 19, c = Math.floor(a / 100), d = a % 100, e = (19 * g + c - Math.floor(c / 4) - Math.floor((c - Math.floor((c + 8) / 25) + 1) / 3) + 15) % 30, l = (32 + 2 * (c % 4) + 2 * Math.floor(d / 4) - e - d % 4) % 7, m = Math.floor((g + 11 * e + 22 * l) / 451), k = e + l - 7 * m + 114;
    const mese = Math.floor(k / 31), giorno = k % 31 + 1; return giorno === 31 && mese === 3 ? 401 : mese * 100 + giorno + 1;
  }
  // 4 ottobre: festa nazionale dal 2026 (legge 151/2025)
  const FESTE = new Set([101, 106, 425, 501, 602, 815, 1101, 1208, 1225, 1226]), memoPasqua = new Map();
  function fascia(anno, mmgg, dow, ora) {             // 1, 2 o 3 (deliberazione 181/06)
    if (!memoPasqua.has(anno)) memoPasqua.set(anno, pasquetta(anno));
    if (dow === 6 || FESTE.has(mmgg) || (mmgg === 1004 && anno >= 2026) || memoPasqua.get(anno) === mmgg) return 3;
    if (dow === 5) return ora >= 7 && ora < 23 ? 2 : 3;
    return ora >= 8 && ora < 19 ? 1 : ora >= 7 && ora < 23 ? 2 : 3;
  }
  // giorni di accumulo: dall'ora di inizio della carica alla stessa ora del giorno dopo → [inizio, fine carica, fine]
  function cicli(ora, da, a) {
    const inizi = []; for (let i = 0; i < ora.length; i++) if (ora[i] === da && (!inizi.length || i - inizi[inizi.length - 1] > 12)) inizi.push(i);
    return inizi.map((i, j) => { const f = j + 1 < inizi.length ? inizi[j + 1] : Math.min(ora.length, i + 24); let c = i; while (c < f && inOrario(ora[c], da, a)) c++; return [i, c, f]; });
  }
  // o = { q, giorni (cicli), costo0 [per kWh di freddo diretto], costoC [per kWh di freddo caricato], libera [kW caricabili], capacita [kWh], tiene }
  // scambia prima le ore di carica più economiche con quelle di scarica più care, finché conviene; → freddo caricato e tolto per ora
  function gestisci(o) {
    const carica = new Float64Array(o.q.length), scarica = new Float64Array(o.q.length); let guadagno = 0, usati = 0;
    for (const [i0, c0, f0] of o.giorni) {
      const C1 = [], D = []; for (let i = i0; i < c0; i++) if (o.libera[i] > 0) C1.push(i); for (let i = c0; i < f0; i++) if (o.q[i] > 0) D.push(i);
      if (!C1.length || !D.length) continue; C1.sort((a, b) => o.costoC[a] - o.costoC[b]); D.sort((a, b) => o.costo0[b] - o.costo0[a]);
      let j = 0, k = 0, posto = o.capacita, l = o.libera[C1[0]], d = o.q[D[0]], qui = 0;          // posto = freddo utile ancora ospitabile
      while (j < C1.length && k < D.length && posto > 1e-9) {
        const u = o.costo0[D[k]] - o.costoC[C1[j]] / o.tiene; if (u <= 1e-12) break;
        const e = Math.min(posto, d, l * o.tiene); scarica[D[k]] += e; carica[C1[j]] += e / o.tiene; posto -= e; d -= e; l -= e / o.tiene; guadagno += e * u; qui += e;
        if (d <= 1e-9 && ++k < D.length) d = o.q[D[k]]; if (l <= 1e-9 && ++j < C1.length) l = o.libera[C1[j]];
      }
      if (qui > 0) usati++;
    }
    return { carica, scarica, guadagno, usati };
  }
  const accumulo = {
    n: 28, id: "accumulo", titolo: "Freddo di notte e accumulo", clima: true,
    domanda: "Se fare freddo di notte e tenerlo in un serbatoio fa risparmiare energia o soldi, con i prezzi della tua bolletta.",
    gruppi: [
      gruppoCarico(300, 0, 20, 8, 20),
      { titolo: "Gruppo frigo", campi: [N("kw35", "Potenza con aria a 35 °C [kW]", 330, 1, 20000, 1, { aiuto: "Di targa, con acqua fredda a 7 °C." }), N("eer", "EER con aria a 35 °C", 3.1, 1.5, 7, 2, { aiuto: "Di targa, con acqua fredda a 7 °C." }), N("mandata", "Acqua fredda in mandata [°C]", 7, 4, 18, 1)] },
      { titolo: "Serbatoio", nota: "Acqua: freddo utile = 1,163 · m³ · gradi · parte utile. Ghiaccio: il gruppo deve lavorare con acqua glicolata sotto zero, e non tutti i gruppi possono. I valori di partenza sono ipotesi.", campi: [
        S("mezzo", "Accumulo", [["acqua", "acqua fredda"], ["ghiaccio", "ghiaccio"]], "acqua"), N("volume", "Volume [m³]", 60, 0.5, 20000, 1), N("banda", "Gradi fra serbatoio pieno e vuoto [°C]", 7, 2, 15, 1, { se: (v) => v.mezzo !== "ghiaccio" }), N("utile", "Parte utile del volume [%]", 90, 40, 100, 0, { se: (v) => v.mezzo !== "ghiaccio" }), N("kwh_m3", "Freddo utile del ghiaccio [kWh/m³]", 45, 20, 85, 0, { se: (v) => v.mezzo === "ghiaccio" }),
        N("t_carica", "Acqua durante la carica [°C]", 5, 3, 18, 1, { se: (v) => v.mezzo !== "ghiaccio" }), N("t_ghiaccio", "Glicole durante la carica [°C]", -4, -12, -1, 1, { se: (v) => v.mezzo === "ghiaccio" }), N("perdita", "Freddo perso fino all'uso [%]", 5, 0, 50, 0), N("aux", "Pompe della carica [% del freddo caricato]", 2, 0, 15, 1), N("carica_da", "Si carica dalle ore", 22, 0, 23, 0), N("carica_a", "alle ore", 7, 0, 23, 0)] },
      { titolo: "Prezzi della tua bolletta (facoltativi)", nota: "Scrivi tutto quello che cambia con i kWh: energia, rete, oneri e imposte. F1 = lunedì–venerdì 8–19; F2 = lunedì–venerdì 7–8 e 19–23, sabato 7–23; F3 = il resto, domeniche e feste. Senza prezzi si cerca solo il minor consumo.", campi: [
        N("f1", "F1 [€/kWh]", null, 0.01, 2, 4, { facoltativo: true }), N("f2", "F2 [€/kWh]", null, 0.01, 2, 4, { facoltativo: true }), N("f3", "F3 [€/kWh]", null, 0.01, 2, 4, { facoltativo: true }), N("costo", "Costo dell'accumulo [€]", null, 0, 10000000, 0, { facoltativo: true })] },
    ],
    calcola(v, x) {
      const e = erroreCarico(v); if (e) return { errore: e };
      const dati = [v.f1, v.f2, v.f3].filter((y) => y !== null).length; if (dati && dati < 3) return { errore: "Scrivi il prezzo di tutte e tre le fasce, o lasciale tutte vuote. Con un prezzo unico ripeti lo stesso numero." };
      if (v.carica_da === v.carica_a) return { errore: "L'ora di inizio e quella di fine della carica devono essere diverse." };
      const gh = v.mezzo === "ghiaccio", twc = gh ? v.t_ghiaccio : v.t_carica; if (twc > v.mandata) return { errore: "Durante la carica l'acqua non può essere più calda della mandata ai terminali." };
      const t = x.serie.t, o = x.ore, a = x.anni, n = t.length, q = caricoDi(v, t, o), f = daTarga(v.eer, 35, "aria", v.mandata), prezzo = dati ? [0, v.f1, v.f2, v.f3] : [0, 1, 1, 1], tiene = 1 - v.perdita / 100, calo = Math.max(0.3, 1 - 0.03 * (v.mandata - twc));
      const k0 = new Float64Array(n), kC = new Float64Array(n), c0 = new Float64Array(n), cC = new Float64Array(n), libera = new Float64Array(n), fa = new Uint8Array(n);
      for (let i = 0; i < n; i++) {
        fa[i] = fascia(o.anno[i], o.mmgg[i], o.dow[i], o.ora[i]); if (!fin(t[i])) { c0[i] = 0; cC[i] = 1e9; continue; }
        const ta = Math.max(PIATTA, t[i]), P = v.kw35 * Math.max(0.5, Math.min(1.3, 1 - 0.01 * (t[i] - 35) + 0.03 * (v.mandata - TW_TARGA))); k0[i] = 1 / f.eer(ta, v.mandata); kC[i] = 1 / f.eer(ta, twc) + v.aux / 100; c0[i] = k0[i] * prezzo[fa[i]]; cC[i] = kC[i] * prezzo[fa[i]]; libera[i] = Math.max(0, P - q[i]) * calo;
      }
      const giorni = cicli(o.ora, v.carica_da, v.carica_a), perM3 = gh ? v.kwh_m3 : B.CW * v.banda * v.utile / 100; let giornoMax = 0, tot = 0;
      for (let i = 0; i < n; i++) tot += q[i]; for (const [, c, z] of giorni) { let s = 0; for (let i = c; i < z; i++) s += q[i]; if (s > giornoMax) giornoMax = s; }
      if (!(tot > 0)) return { errore: "In questo comune, con questi dati, non serve mai freddo." }; if (!(giornoMax > 0)) return { errore: "Fuori dalle ore di carica non serve mai freddo: non c'è niente da spostare." };
      const giro = (m3) => gestisci({ q, giorni, costo0: c0, costoC: cC, libera, capacita: m3 * perM3, tiene }), r = giro(v.volume), F = { prima: [0, 0, 0, 0], dopo: [0, 0, 0, 0] }; let p0 = 0, p1 = 0, g0 = 0, g1 = 0, spostato = 0;
      for (let i = 0; i < n; i++) { const e0 = q[i] * k0[i], e1 = (q[i] - r.scarica[i]) * k0[i] + r.carica[i] * kC[i]; F.prima[fa[i]] += e0; F.dopo[fa[i]] += e1; if (e0 > p0) p0 = e0; if (e1 > p1) p1 = e1; if (fa[i] === 1) { if (e0 > g0) g0 = e0; if (e1 > g1) g1 = e1; } spostato += r.scarica[i]; }
      const E0 = somma(F.prima) / a, E1 = somma(F.dopo) / a, euro = (z) => [1, 2, 3].reduce((s, j) => s + z[j] * prezzo[j], 0) / a, risp = dati ? euro(F.prima) - euro(F.dopo) : null, vMax = giornoMax / perM3, vol = [0, 0.05, 0.1, 0.2, 0.3, 0.45, 0.6, 0.8, 1].map((z) => z * vMax), curva = vol.map((z) => (z ? giro(z).guadagno / a : 0)), ultimo = curva[curva.length - 1];
      let pieno = null; if (ultimo > 0) { const j = curva.findIndex((y) => y >= 0.9 * ultimo); pieno = vol[j - 1] + (vol[j] - vol[j - 1]) * (0.9 * ultimo - curva[j - 1]) / (curva[j] - curva[j - 1]); }
      const u = dati ? "€/anno" : "kWh/anno", cap = v.volume * perM3, dE = E0 - E1, niente = r.usati === 0;
      return {
        frase: niente ? `Con questi dati fare freddo di notte non conviene${dati ? "" : " per l'energia"}: quello che si guadagna con l'aria fresca si perde caricando il serbatoio.` : dati ? `Con ${fmt(v.volume, 1)} m³ di accumulo risparmi circa ${fmt(risp)} € l'anno e ${dE >= 0 ? `consumi ${fmt(dE)} kWh in meno` : `consumi ${fmt(-dE)} kWh in più`}.` : `Con ${fmt(v.volume, 1)} m³ di accumulo consumi ${fmt(dE)} kWh l'anno in meno, il ${fmt(100 * dE / E0, 1)} %: è il solo effetto dell'aria più fresca di notte.`,
        cifre: [{ v: cap, u: "kWh", et: "di freddo nel serbatoio pieno" }, { v: spostato / a, u: "kWh/anno", et: "di freddo spostato alla notte", nota: `${fmt(100 * spostato / tot)} % del totale, in ${fmt(r.usati / a)} giorni l'anno` }, ...(dati ? [{ v: risp, u: "€/anno", et: "risparmiati" }] : []), { v: Math.abs(dE), u: "kWh/anno", et: dE < 0 ? "di elettricità in più" : "di elettricità in meno" }, { v: g0 - g1, dec: 1, u: "kW", et: "in meno di punta in F1", nota: `da ${fmt(g0, 1)} a ${fmt(g1, 1)} kW` }, { v: pieno, u: "m³", et: "danno il 90 % del risparmio possibile" }, ...(dati && v.costo !== null ? [{ v: risp > 0 ? v.costo / risp : Infinity, dec: 1, u: "anni", et: "per ripagare l'accumulo" }] : [])],
        avvisi: [...(p1 > 1.02 * p0 ? [{ testo: `La punta elettrica di tutta la giornata sale da ${fmt(p0, 1)} a ${fmt(p1, 1)} kW, perché la carica si concentra in poche ore: controlla la potenza impegnata.`, grave: true }] : []), ...(dati && dE < 0 && !niente ? [{ testo: "Spendi meno ma consumi più energia: acqua più fredda, pompe e perdite pesano più del fresco della notte." }] : []),
          ...(gh ? [{ testo: "Per fare ghiaccio il gruppo perde potenza e resa: chiedi al costruttore i dati con glicole sotto zero.", grave: true }] : []), { testo: "Con il fotovoltaico può convenire il contrario: fare freddo di giorno con l'energia del tetto." }, { testo: "Il conto sceglie le ore migliori conoscendo già il giorno dopo: un impianto vero risparmia un po' meno." }],
        grafici: [{ titolo: "Risparmio al crescere del volume", tipo: "linee", x: vol, serie: [{ nome: dati ? "euro l'anno" : "kWh l'anno", y: curva, colore: 1 }], assex: "volume [m³]", assey: u }, { titolo: "Elettricità per fascia", tipo: "barre", x: ["F1", "F2", "F3"], serie: [{ nome: "senza accumulo", y: [1, 2, 3].map((j) => F.prima[j] / a), colore: 1 }, { nome: "con accumulo", y: [1, 2, 3].map((j) => F.dopo[j] / a), colore: 2 }], assey: "kWh/anno" }],
        tabelle: [{ titolo: "Prima e dopo", testa: ["Fascia", "Senza accumulo [kWh]", "Con accumulo [kWh]", ...(dati ? ["Senza accumulo [€]", "Con accumulo [€]"] : [])], dec: [null, 0, 0, 0, 0], righe: [...[1, 2, 3].map((j) => [`F${j}`, F.prima[j] / a, F.dopo[j] / a, ...(dati ? [F.prima[j] / a * prezzo[j], F.dopo[j] / a * prezzo[j]] : [])]), ["Totale", E0, E1, ...(dati ? [euro(F.prima), euro(F.dopo)] : [])]] },
          { titolo: "Quanto volume serve", testa: ["Volume [m³]", "Freddo utile [kWh]", `Risparmio [${u}]`], dec: [1, 0, 0], righe: vol.slice(1).map((z, j) => [z, z * perM3, curva[j + 1]]) }],
      };
    },
    metodo: ["Ogni giorno comincia con la carica. Il programma mette in fila le ore di carica dalla più economica e le ore di uso dalla più cara, e sposta freddo finché conviene, entro il volume, la potenza libera del gruppo e il freddo richiesto.",
      "Costo di un kWh di freddo = prezzo della fascia / EER dell'ora. Per quello accumulato: EER con l'acqua di carica, più le pompe, diviso per la parte che non si perde.",
      "L'EER segue il ciclo di Carnot tarato sul dato a 35 °C e resta costante sotto 13 °C fuori. La potenza cala dell'1 % per grado d'aria sopra 35 °C e del 3 % per grado d'acqua più fredda (ipotesi di EuGEnio)."],
    limiti: ["Il gruppo può servire l'edificio e caricare nella stessa ora: con acqua di carica molto più fredda serve una macchina a parte.", "I prezzi sono quelli scritti, uguali tutto l'anno. Le quote fisse e quelle sulla potenza non sono contate.", "Se la potenza del gruppo non basta nelle ore di punta, l'aiuto del serbatoio non è contato."],
    fonti: [["ARERA, deliberazione 181/06, tabella delle fasce orarie", "https://www.arera.it/allegati/docs/06/181-06tab.pdf"], ["ARERA, glossario: fasce orarie", "https://www.arera.it/bolletta/glossario-dei-termini/dettaglio/fasce-orarie"]],
  };

  const API = { strumenti: [ondate, condensa, pompe, piccolo, accumulo], rialzo, saltoAria, potenzaCaldo, scoperto, tagliaPer, elettricaFreddo, dueStagioni, scaldaCondensatore, evaporata, reintegro, aPerdere, quotaGratis, condensazione, geloDry, pompaA, pompaggio, calorMerce, caricoBanchi, fuoriStagione, pasquetta, fascia, cicli, gestisci };
  (radice.EUGENIO_PDC_STRUMENTI = radice.EUGENIO_PDC_STRUMENTI || []).push(...API.strumenti);
  if (typeof module !== "undefined" && module.exports) module.exports = API;
})(typeof self !== "undefined" ? self : globalThis);
