"use strict";
// Pompe di calore › Acqua calda sanitaria, calcoli 43–47 (regole in formule_pdc/CONTRATTO.md; formule in formule_pdc/acqua_calda.md).
(function (radice) {
  const nodo = typeof require === "function" && typeof document === "undefined";
  const B = nodo ? require("./pdc_base.js") : radice.EUGENIO_PDC_BASE, { N, S, C, R, fmt } = nodo ? require("./pdc_pagina.js") : radice.EUGENIO_PDC_PAGINA;
  const fin = Number.isFinite, L = B.CW / 1000;       // acqua: kWh/(litro·K)
  const SCARTO_COP = 5;                               // mandata della macchina sopra l'acqua accumulata [K], ipotesi
  const REGOLE = {
    accumulo: { testo: "Acqua dell'accumulo almeno a 60 °C", valore: 60, articolo: "Linee guida per la prevenzione ed il controllo della legionellosi, 7 maggio 2015, par. 5.2, pag. 55", url: "https://www.unipr.it/sites/default/files/2024-07/Accordo%20Stato%20Regioni%2007%20maggio%202015.pdf", verifica: "02/01/2027", verificata: true },
    ricircolo: { testo: "Alla base di ogni colonna di ricircolo mai sotto 50 °C", valore: 50, articolo: "Linee guida per la prevenzione ed il controllo della legionellosi, 7 maggio 2015, par. 5.2, pag. 55", url: "https://www.unipr.it/sites/default/files/2024-07/Accordo%20Stato%20Regioni%2007%20maggio%202015.pdf", verifica: "02/01/2027", verificata: true },
  };
  const tabRegole = () => ({ titolo: "Temperature delle linee guida nazionali", testa: ["Indicazione", "Dove", "Controllata il"], righe: Object.values(REGOLE).map((r) => [r.testo, r.articolo, `${r.verifica}${r.verificata ? "" : " (non verificata)"}; da ricontrollare sul testo in vigore`]) });
  const FONTE_LG = ["Linee guida per la prevenzione ed il controllo della legionellosi (Conferenza Stato-Regioni, 7 maggio 2015)", REGOLE.accumulo.url];
  const AVVISO_LG = { testo: "Qui ci sono solo energia e costi. La scelta contro la legionella segue le linee guida nazionali (accumulo almeno a 60 °C, ricircolo mai sotto 50 °C alla base delle colonne) e il documento di valutazione del rischio dell'edificio: non abbassare le temperature sulla base di questo conto.", grave: true };
  const copA = (cop) => { const m = B.pompa({ cop, ts: 7, tw: 35 }); return (te, tacqua) => m.cop(te, tacqua + SCARTO_COP); };
  const durata = (h) => { if (!fin(h)) return "mai"; const m = Math.round(h * 60); return m < 60 ? `${m} min` : `${fmt(Math.floor(m / 60))} h ${String(m % 60).padStart(2, "0")} min`; };

  // ------------------------------------------------------------------ 43. accumulo e potenza
  // eventi = [{ da [h], ore, kWh }] in un giorno che si ripete; p = potenza [kW], sempre = carico continuo [kW] (ricircolo, perdite).
  // Deficit = energia da tenere pronta: massimo, su ogni intervallo, di prelievi − produzione. La macchina si ferma ad accumulo pieno.
  function giornata(eventi, p, sempre = 0) {
    const pezzi = [], tagli = new Set([0, 24]); let giorno = sempre * 24;
    for (const e of eventi) {
      if (!(e.kWh > 0) || !(e.ore > 0)) continue;
      const da = ((e.da % 24) + 24) % 24, ore = Math.min(24, e.ore), q = e.kWh / ore; giorno += e.kWh;
      for (const [a, b] of da + ore > 24 ? [[da, 24], [0, da + ore - 24]] : [[da, da + ore]]) { pezzi.push([a, b, q]); tagli.add(a); tagli.add(b); }
    }
    const x = [...tagli].sort((a, b) => a - b), rate = x.slice(0, -1).map((a, i) => { const m = (a + x[i + 1]) / 2; return sempre + pezzi.reduce((s, [c, d, q]) => s + (m > c && m < d ? q : 0), 0); });
    const punta = Math.max(...rate), basta = giorno <= p * 24 * (1 + 1e-9); let s = 0, max = 0, curva = [];
    for (let g = 0; g < 3; g++) { curva = [[0, s]]; for (let i = 0; i < rate.length; i++) { const d = rate[i] - p, dt = x[i + 1] - x[i]; if (d < 0 && s > 0 && s + d * dt < 0) curva.push([x[i] + s / -d, 0]); s = Math.max(0, s + d * dt); if (s > max) max = s; curva.push([x[i + 1], s]); } }
    return { giorno, punta, kWh: basta ? max : Infinity, basta, curva };
  }
  // salto utile [K] per tipo di accumulo: sanitaria; tecnica con ritorno freddo; tecnica tutta mescolata
  const salti = (o) => ({ sanitaria: o.tacc - o.fredda, tecnica: o.tacc - (o.fredda + o.scarto), mescolata: o.tacc - (o.prodotta + o.scarto) });
  const litriAccumulo = (kWh, salto, quota = 1) => (kWh <= 0 ? 0 : salto > 0 ? kWh / (L * salto * quota) : Infinity);
  const potenzaMinima = (eventi, kWh, sempre = 0) => { let b = giornata(eventi, 0, sempre).punta, a = giornata(eventi, 0, sempre).giorno / 24; if (giornata(eventi, a, sempre).kWh <= kWh) return a; for (let i = 0; i < 50; i++) { const m = (a + b) / 2; if (giornata(eventi, m, sempre).kWh <= kWh) b = m; else a = m; } return b; };
  // serpentino immerso in acqua a temperatura uniforme tb: mandata esatta per dare p kW. u [W/m²K], m2, dt = mandata − ritorno [K]
  const mandataSerpentino = (tb, p, u, m2, dt) => tb + dt / (1 - Math.exp(-u * m2 * dt / (1000 * p)));

  const accumulo = {
    n: 43, id: "accumulo", titolo: "Accumulo e potenza dai prelievi", clima: false,
    domanda: "Quanti litri e quanti kW servono per i tuoi prelievi, con acqua sanitaria o con acqua tecnica nell'accumulo.",
    gruppi: [
      { titolo: "Prelievi", campi: [S("modo", "Come li descrivi", [["punta", "Docce in un'ora di punta"], ["righe", "Prelievi ora per ora"]], "punta"), N("uso", "T dell'acqua usata [°C]", 40, 30, 60, 0), N("fredda", "T dell'acqua di rete [°C]", 12, 2, 30, 0)] },
      { titolo: "Ora di punta", se: (v) => v.modo === "punta", campi: [N("docce", "Docce in ogni punta", 24, 1, 2000, 0), N("minuti", "Durata di una doccia [min]", 6, 1, 30, 1), N("portata", "Portata di una doccia [l/min]", 8, 3, 25, 1), N("punta", "Durata della punta [min]", 60, 5, 600, 0), N("ricarica", "Tempo per ricaricare [h]", 2, 0.25, 20, 2), N("punte", "Punte al giorno", 1, 1, 6, 0)] },
      { titolo: "Prelievi del giorno", se: (v) => v.modo === "righe", nota: "Una riga per ogni prelievo: ora di inizio, durata, litri alla temperatura d'uso. I valori di partenza sono un esempio.",
        campi: [R("prelievi", "Prelievi di un giorno", [{ k: "da", et: "Inizio [h]", tipo: "num", min: 0, max: 23.99, dec: 2 }, { k: "min", et: "Durata [min]", tipo: "num", min: 1, max: 1440, dec: 0 }, { k: "litri", et: "Litri usati", tipo: "num", min: 0, max: 500000, dec: 0 }], [[6.5, 60, 900], [13, 60, 300], [19, 90, 800]], { max: 48 }), N("ore_marcia", "Ore di marcia al giorno volute", 14, 2, 24, 0)] },
      { titolo: "Accumulo", campi: [N("tacc", "T dell'accumulo [°C]", 55, 35, 90, 0), N("utile", "Quota utile dei litri [%]", 85, 40, 100, 0, { aiuto: "L'acqua calda e quella fredda in parte si mescolano." }), N("prodotta", "T all'uscita dello scambiatore [°C]", 45, 35, 65, 0, { aiuto: "Solo per l'acqua tecnica." }), N("scarto", "Gradi persi nello scambiatore [°C]", 5, 1, 15, 1), N("installati", "Accumulo che hai già [litri]", null, 50, 100000, 0, { facoltativo: true })] },
      { titolo: "Pompa di calore", campi: [N("kw", "Potenza per l'acqua calda [kW]", null, 0.5, 5000, 1, { facoltativo: true, aiuto: "Vuoto: la più piccola che ricarica in tempo." }), N("sempre", "Ricircolo e perdite [kW]", 0, 0, 500, 2)] },
      { titolo: "Serpentino", campi: [C("serp", "Controlla anche il serpentino del bollitore", false), N("m2", "Superficie del serpentino [m²]", 3, 0.2, 500, 1, { se: (v) => v.serp }), N("u", "Trasmittanza U [W/m²K]", 400, 50, 2000, 0, { se: (v) => v.serp, aiuto: "Ipotesi: prendila dal manuale. Con acqua ferma è bassa." }), N("dt", "Mandata − ritorno [°C]", 5, 2, 20, 0, { se: (v) => v.serp }), N("tmax", "Acqua massima della macchina [°C]", 60, 35, 90, 0, { se: (v) => v.serp }), N("cop", "COP di targa a 7/35", 4.3, 1.5, 8, 2, { se: (v) => v.serp }), N("aria", "T media dell'aria esterna [°C]", 10, -20, 35, 0, { se: (v) => v.serp })] },
    ],
    calcola(v) {
      if (v.uso <= v.fredda) return { errore: "L'acqua usata deve essere più calda di quella di rete." };
      if (v.tacc < v.uso) return { errore: "L'accumulo deve essere almeno alla temperatura dell'acqua usata." };
      const perLitro = L * (v.uso - v.fredda), righe = v.modo === "righe"; let eventi, kw = v.kw;
      if (righe) { eventi = v.prelievi.map((r) => ({ da: r.da, ore: r.min / 60, kWh: r.litri * perLitro })); if (!eventi.some((e) => e.kWh > 0)) return { errore: "Scrivi almeno un prelievo con dei litri." }; if (kw === null) kw = giornata(eventi, 0, v.sempre).giorno / v.ore_marcia; }
      else {
        const ore = v.punta / 60, kWh = v.docce * v.minuti * v.portata * perLitro, passo = ore + v.ricarica;
        if (v.punte * passo > 24 + 1e-9) return { errore: `Con ${fmt(v.punte)} punte e questi tempi si superano le 24 ore: riduci le punte o il tempo di ricarica.` };
        eventi = Array.from({ length: v.punte }, (_, i) => ({ da: 6.5 + i * passo, ore, kWh })); if (kw === null) kw = kWh / passo + v.sempre;
      }
      const g = giornata(eventi, kw, v.sempre); if (!g.basta) return { errore: `La potenza non basta nemmeno lavorando 24 ore al giorno: servono più di ${fmt(g.giorno / 24, 1)} kW.` };
      const q = v.utile / 100, ds = salti(v), V = { s: litriAccumulo(g.kWh, ds.sanitaria, q), t: litriAccumulo(g.kWh, ds.tecnica, q), m: litriAccumulo(g.kWh, ds.mescolata) }, lt = (x) => (fin(x) ? x : "non possibile"), netto = kw - v.sempre;
      const ric = netto > 0 ? g.kWh / netto : Infinity, avvisi = [], tabelle = [{ titolo: "Litri per tipo di accumulo", testa: ["Accumulo", "Salto utile [°C]", "Litri"], dec: [null, 0, 0], righe: [["Acqua sanitaria", ds.sanitaria, lt(V.s)], ["Acqua tecnica, lo scambiatore rimanda acqua fredda", Math.max(0, ds.tecnica), lt(V.t)], ["Acqua tecnica tutta mescolata (caso peggiore)", Math.max(0, ds.mescolata), lt(V.m)]], nota: "L'energia da tenere pronta è la stessa: cambiano i gradi che ogni litro può dare." }];
      const medio = g.giorno / 24, coppie = []; for (let i = 0; i <= 24; i++) { const p = medio + (g.punta - medio) * i / 24, e = giornata(eventi, p, v.sempre).kWh; coppie.push([p, litriAccumulo(e, ds.sanitaria, q), litriAccumulo(e, ds.tecnica, q), litriAccumulo(e, ds.mescolata)]); }
      if (V.s < 1) avvisi.push({ testo: "La potenza copre anche la punta: in teoria non serve accumulo (produzione istantanea)." });
      if (ds.mescolata <= 0) avvisi.push({ testo: "Con l'accumulo di acqua tecnica tutto mescolato lo scambiatore non arriva alla temperatura chiesta: alza l'accumulo o abbassa l'uscita.", grave: true });
      else if (fin(V.m) && V.m > 2 * V.t) avvisi.push({ testo: "L'acqua tecnica chiede pochi litri solo se lo scambiatore rimanda acqua fredda e l'accumulo resta a strati: il ricircolo lo rimescola e fa crescere i litri." });
      tabelle.push({ titolo: "Coppie di potenza e litri", testa: ["Potenza [kW]", "Sanitaria [litri]", "Tecnica, ritorno freddo [litri]", "Tecnica mescolata [litri]"], dec: [1, 0, 0, 0], righe: coppie.filter((_, i) => i % 3 === 0).map((r) => r.map((x, i) => (i ? lt(x) : x))) });
      if (v.installati) {
        const e = v.installati * q * L * ds.sanitaria, pm = potenzaMinima(eventi, e, v.sempre), lu = e / perLitro;
        tabelle.push({ titolo: "Con l'accumulo che hai già (acqua sanitaria)", testa: ["Grandezza", "Valore"], righe: [["Litri alla temperatura d'uso", `${fmt(lu)} litri`], ...(righe ? [] : [["Minuti di una doccia", `${fmt(lu / v.portata)} min`]]), [`Ricarica completa con ${fmt(kw, 1)} kW`, netto > 0 ? durata(v.installati * L * ds.sanitaria / netto) : "mai"], ["Potenza minima per i tuoi prelievi", `${fmt(pm, 1)} kW`]] });
        if (v.installati < V.s * 0.999) avvisi.push({ testo: `Con ${fmt(kw, 1)} kW servono ${fmt(V.s)} litri di acqua sanitaria: i ${fmt(v.installati)} installati non bastano per questa punta.`, grave: true });
      }
      if (v.serp) {
        const cop = B.pompa({ cop: v.cop, ts: 7, tw: 35 }), caso = (et, m2) => { const tm = mandataSerpentino(v.tacc, kw, v.u, m2, v.dt); return [et, m2, tm > 200 ? "oltre 200" : tm, tm > v.tmax ? "si ferma prima" : cop.cop(v.aria, tm), Math.max(v.fredda, v.tmax - (tm - v.tacc))]; }, r = [caso("Il tuo serpentino", v.m2), caso("0,25 m² per kW", 0.25 * kw), caso("0,5 m² per kW", 0.5 * kw)];
        tabelle.push({ titolo: "Serpentino: acqua che deve uscire dalla macchina a fine carica", testa: ["Serpentino", "Superficie [m²]", "Mandata [°C]", "COP a fine carica", "Bollitore più caldo possibile [°C]"], dec: [null, 1, 1, 2, 1], righe: r });
        if (r[0][4] < v.tacc - 1e-9) avvisi.push({ testo: `Con questo serpentino la macchina arriva a ${fmt(v.tmax)} °C quando il bollitore è a circa ${fmt(r[0][4])} °C: poi riduce la potenza o si ferma.`, grave: true });
      }
      if (v.tacc < 60) avvisi.push({ testo: "Un accumulo di acqua sanitaria sotto i 60 °C va valutato con chi risponde del rischio legionella (linee guida nazionali del 2015)." });
      const vivi = coppie.filter((r) => fin(r[1]));
      return {
        frase: `Con ${fmt(kw, 1)} kW servono circa ${fmt(V.s)} litri di acqua sanitaria a ${fmt(v.tacc)} °C${fin(V.t) ? `, oppure ${fmt(V.t)} litri di acqua tecnica se lo scambiatore rimanda acqua fredda` : ""}.`,
        cifre: [{ v: V.s, u: "litri", et: "accumulo di acqua sanitaria" }, { v: kw, dec: 1, u: "kW", et: "potenza della macchina", nota: v.kw === null ? "calcolata dai tempi" : undefined }, { v: g.kWh, dec: 1, u: "kWh", et: "da tenere pronti" }, { v: durata(ric), et: "per ricaricare" }, { v: g.giorno, u: "kWh/giorno", et: "calore di un giorno" }],
        avvisi, tabelle,
        grafici: [{ titolo: "Più potenza o più litri", tipo: "linee", x: vivi.map((r) => r[0]), serie: [{ nome: "acqua sanitaria", y: vivi.map((r) => r[1]) }, ...(ds.tecnica > 0 ? [{ nome: "tecnica, ritorno freddo", y: vivi.map((r) => r[2]), colore: 2 }] : []), ...(ds.mescolata > 0 ? [{ nome: "tecnica mescolata", y: vivi.map((r) => r[3]), tratto: "6 4", colore: 3 }] : [])], assex: "potenza [kW]", assey: "litri" },
          { titolo: "Energia che manca all'accumulo durante il giorno", tipo: "linee", x: g.curva.map((c) => c[0]), serie: [{ nome: "da ricaricare", y: g.curva.map((c) => c[1]) }], assex: "ora del giorno", assey: "kWh", decx: 0 }],
      };
    },
    metodo: ["Calore dei prelievi = litri · 1,163 · (T usata − T di rete) / 1.000. Si sommano ricircolo e perdite, se indicati.",
      "Energia da tenere pronta = il massimo, su ogni intervallo del giorno, di prelievi meno produzione. Il giorno si ripete uguale e la macchina si ferma quando l'accumulo è pieno. Con una sola punta è: calore della punta meno potenza per durata della punta.",
      "Litri = 1.000 · energia / (1,163 · salto utile · quota utile). Salto utile: accumulo − rete per l'acqua sanitaria; accumulo − (rete + gradi persi) per l'acqua tecnica con ritorno freddo; accumulo − (acqua prodotta + gradi persi) se l'acqua tecnica è tutta mescolata, senza quota utile.",
      "Serpentino: mandata = T bollitore + ΔT / (1 − e^(−U · S · ΔT / P)), con ΔT = mandata − ritorno. Il COP segue il ciclo di Carnot tarato sul dato di targa."],
    limiti: ["È un conto di energia, non il dimensionamento secondo le norme tecniche (UNI 9182, UNI EN 806).", "Il serpentino o lo scambiatore deve comunque dare la portata di punta: questo conto non lo verifica.", "La potenza è tenuta costante durante la carica; quella vera cala quando l'acqua si scalda o fuori fa freddo."],
    fonti: [["Bilancio di energia e di massa", null]],
  };

  // ------------------------------------------------------------------ 44. ricircolo e perdite dell'accumulo
  // W/m di un tubo isolato: de, s [mm], lambda [W/mK], h [W/m²K] aria esterna all'isolante
  const wattMetro = (t, ta, de, s, lambda, h = 10) => { const a = de / 1000, b = a + 2 * s / 1000; return 2 * Math.PI * (t - ta) / (Math.log(b / a) / lambda + 2 / (h * b)); };
  // perdita di carico [m di colonna d'acqua per metro]: Darcy-Weisbach con Haaland; g [m³/h], di e scabrezza [mm], acqua a circa 50 °C
  function metriPerMetro(g, di, scabrezza = 0.0015) { const d = di / 1000, w = g / 3600 / (Math.PI * d * d / 4), re = w * d / 0.55e-6; if (!(re > 0)) return 0; const f = re < 2300 ? 64 / re : (-1.8 * Math.log10((scabrezza / di / 3.7) ** 1.11 + 6.9 / re)) ** -2; return f / d * w * w / 19.62; }
  const portataMassima = (metri, lungo, di) => { let a = 0, b = 1; while (metriPerMetro(b, di) * lungo < metri && b < 1e5) b *= 2; for (let i = 0; i < 50; i++) { const m = (a + b) / 2; if (metriPerMetro(m, di) * lungo < metri) a = m; else b = m; } return a; };
  const uaAccumulo = (litri) => 0.16 * Math.sqrt(litri);   // W/K, stima di EuGEnio per accumuli isolati
  // tubi: kWh al giorno con la pompa accesa per ore h, n fermate; cw = kWh/K contenuti nei tubi (acqua)
  function tubiGiorno(kwTubi, salto, cw, h, n = 1) { const acceso = kwTubi * h; if (h >= 24 || !(kwTubi > 0)) return acceso; const fermo = (24 - h) / n, tau = cw * salto / kwTubi; return acceso + n * cw * salto * (1 - Math.exp(-fermo / tau)); }
  const litriTubo = (di, metri) => Math.PI * di * di / 4000 * metri;

  const ricircolo = {
    n: 44, id: "ricircolo", titolo: "Ricircolo e perdite dell'accumulo", clima: false,
    domanda: "Quanto calore perdono l'accumulo e i tubi del ricircolo in un anno: sempre acceso, a orari o spento.",
    gruppi: [
      { titolo: "Accumulo", campi: [N("litri", "Litri dell'accumulo", 300, 0, 100000, 0), N("tacc", "T dell'accumulo [°C]", 55, 35, 90, 0), N("locale", "T del locale [°C]", 18, -10, 40, 0), N("kwh24", "Dispersione dal manuale [kWh/24 h]", null, 0.1, 200, 2, { facoltativo: true, aiuto: "Vuoto: stima dai litri." }), N("dt24", "Gradi della prova [°C]", 45, 10, 70, 0, { aiuto: "Acqua meno aria nella prova del costruttore." })] },
      { titolo: "Tubi del ricircolo", campi: [S("modo", "Perdita dei tubi", [["isolante", "Calcolata dall'isolante"], ["watt", "La scrivo io in W/m"], ["misura", "Misurata: portata e salto"]], "isolante"), N("metri", "Andata più ritorno [m]", 60, 1, 20000, 0), N("di", "Diametro interno [mm]", 20, 6, 300, 1), N("tint", "T intorno ai tubi [°C]", 18, -10, 40, 0), N("tmand", "T dell'acqua in partenza [°C]", 52, 35, 80, 1)] },
      { titolo: "Isolante", se: (v) => v.modo === "isolante", campi: [N("de", "Diametro esterno del tubo [mm]", 22, 8, 350, 1), N("spessore", "Spessore isolante [mm]", 13, 0, 200, 0), N("lambda", "Conducibilità dell'isolante [W/mK]", 0.04, 0.015, 0.2, 3)] },
      { titolo: "Perdita scritta", se: (v) => v.modo === "watt", campi: [N("wm", "Perdita per metro [W/m]", 10, 0.5, 200, 1)] },
      { titolo: "Misura", se: (v) => v.modo === "misura", nota: "Se conosci la prevalenza della pompa, il calcolo controlla se quella portata può davvero passare nel tubo.", campi: [N("g", "Portata del ricircolo [m³/h]", 0.3, 0.01, 200, 2), N("trit", "T di ritorno [°C]", 48, 10, 79, 1), N("prev", "Prevalenza massima della pompa [m]", null, 0.2, 60, 1, { facoltativo: true })] },
      { titolo: "Uso e costi", campi: [N("ore", "Ore accese a orari [h/giorno]", 14, 1, 23, 0), N("fermate", "Fermate al giorno a orari", 1, 1, 12, 0), N("prelievi", "Prelievi al giorno a ricircolo spento", 15, 0, 5000, 0), N("tratto", "Metri dall'accumulo al rubinetto [m]", 20, 0, 1000, 0), N("pompa", "Pompa del ricircolo [W]", 20, 0, 5000, 0), N("cop", "COP con cui fai l'acqua calda", 2.6, 0.5, 8, 2), N("prezzo", "Prezzo elettricità [€/kWh]", null, 0.01, 2, 3, { facoltativo: true })] },
    ],
    calcola(v) {
      const avvisi = [], ua = v.litri === 0 ? 0 : v.kwh24 !== null ? v.kwh24 * 1000 / 24 / v.dt24 : uaAccumulo(v.litri), acc = Math.max(0, ua * (v.tacc - v.locale)) * 8.76;
      if (v.tmand <= v.tint) return { errore: "L'acqua del ricircolo deve essere più calda dell'aria intorno ai tubi." };
      let wm, trit = null;
      if (v.modo === "misura") { if (v.trit >= v.tmand) return { errore: "Il ritorno deve essere più freddo della partenza." }; wm = 1000 * B.potenza(v.g, v.tmand - v.trit) / v.metri; trit = v.trit; }
      else if (v.modo === "watt") wm = v.wm; else { if (v.de <= v.di) return { errore: "Il diametro esterno del tubo deve essere più grande di quello interno." }; wm = wattMetro(v.tmand, v.tint, v.de, v.spessore, v.lambda); }
      const kwT = wm * v.metri / 1000, salto = v.tmand - v.tint, cw = litriTubo(v.di, v.metri) * L, cwTr = litriTubo(v.di, v.tratto) * L;
      const uso = [["Sempre acceso", 24], ["A orari", v.ore], ["Spento", 0]].map(([et, h]) => { const tubi = (h ? tubiGiorno(kwT, salto, cw, h, v.fermate) : Math.min(kwT * 24, v.prelievi * cwTr * salto)) * 365, el = v.pompa * h * 0.365, c = (tubi + acc) / v.cop + el; return { et, h, tubi, el, c, acqua: h ? 0 : v.prelievi * litriTubo(v.di, v.tratto) * 365 / 1000 }; });
      const [su, orari, spento] = uso, euro = (k) => (v.prezzo !== null ? [k * v.prezzo] : []), gMin = B.portata(kwT, 2);
      if (v.modo === "misura" && v.prev !== null) { const serve = metriPerMetro(v.g, v.di) * v.metri, gm = portataMassima(v.prev, v.metri, v.di); if (serve > v.prev) avvisi.push({ testo: `Portata impossibile con questa pompa: anche con un tubo liscio servirebbero ${fmt(serve, 1)} m di prevalenza, la pompa ne dà ${fmt(v.prev, 1)}. Al massimo passano ${fmt(gm, 2)} m³/h: controlla portata, diametro e lunghezza. La perdita vera è più bassa.`, grave: true }); }
      if (v.modo === "misura" && v.tmand - v.trit > 5) avvisi.push({ testo: "Fra partenza e ritorno ci sono più di 5 °C: la portata è poca, oppure l'isolante manca o è bagnato, oppure nel circuito entra acqua fredda.", grave: true });
      if (wm > 25) avvisi.push({ testo: `I tubi perdono ${fmt(wm)} W per metro: è il valore di tubi poco o per niente isolati.` });
      const ritorno = trit !== null ? trit : v.tmand - 2; if (ritorno < REGOLE.ricircolo.valore) avvisi.push({ testo: `Con ritorno a ${fmt(ritorno, 1)} °C${trit === null ? " (2 °C meno della partenza)" : ""} il ricircolo sta sotto i 50 °C chiesti dalle linee guida nazionali contro la legionella.`, grave: true });
      avvisi.push({ testo: "Spegnere il ricircolo, anche solo di notte, lascia raffreddare i tubi: prima di farlo in edifici collettivi serve il parere di chi risponde del rischio legionella.", grave: true }, { testo: "Il COP di prova di uno scaldacqua con il suo serbatoio comprende già le perdite del serbatoio: in quel caso scrivi 0 litri, per non contarle due volte." });
      const iso = v.modo === "isolante" ? [0, 9, 13, 20, 30, 40, 50].map((s) => [s, wattMetro(v.tmand, v.tint, v.de, s, v.lambda)]) : null;
      return {
        frase: `Accumulo e ricircolo sempre acceso perdono ${fmt(acc + su.tubi)} kWh di calore l'anno; a orari ${fmt(acc + orari.tubi)}, spento ${fmt(acc + spento.tubi)}.`,
        cifre: [{ v: acc, u: "kWh/anno", et: "persi dall'accumulo" }, { v: su.tubi, u: "kWh/anno", et: "persi dai tubi, sempre acceso" }, { v: wm, dec: 1, u: "W/m", et: "perdita dei tubi" }, { v: su.c - orari.c, u: "kWh/anno", et: "elettricità evitata a orari" }, { v: gMin, dec: 2, u: "m³/h", et: "portata per perdere solo 2 °C" }],
        avvisi,
        grafici: [{ titolo: "Calore perso in un anno", tipo: "barre", x: uso.map((u) => u.et), serie: [{ nome: "tubi", y: uso.map((u) => u.tubi), colore: 1 }, { nome: "accumulo", y: uso.map(() => acc), colore: 2 }], assey: "kWh/anno" }],
        tabelle: [{ titolo: "I tre modi di usare il ricircolo", testa: ["Ricircolo", "Ore al giorno", "Calore dei tubi [kWh/anno]", "Calore totale [kWh/anno]", "Elettricità, pompa compresa [kWh/anno]", "Acqua sprecata [m³/anno]", ...(v.prezzo !== null ? ["Costo [€/anno]"] : [])], dec: [null, 0, 0, 0, 0, 1, 0], righe: uso.map((u) => [u.et, u.h, u.tubi, u.tubi + acc, u.c, u.acqua, ...euro(u.c)]), nota: "Acqua sprecata: quella fredda che esce prima che arrivi la calda, a ricircolo spento." },
          ...(iso ? [{ titolo: "Quanto conta l'isolante", testa: ["Spessore [mm]", "Perdita [W/m]", "Sempre acceso [kWh/anno]"], dec: [0, 1, 0], righe: iso.map(([s, w]) => [s, w, w * v.metri * 8.76]) }] : []), tabRegole()],
      };
    },
    metodo: ["Tubo isolato: W/m = 2π · (T acqua − T intorno) / (ln(De/Di)/λ + 2/(h · De)), con Di = diametro esterno del tubo, De = diametro con l'isolante, h = 10 W/m²K verso l'aria (ipotesi).",
      "Dalla misura: kW = 1,163 · m³/h · (partenza − ritorno); diviso i metri dà i W/m. La portata possibile viene dalla perdita di carico di Darcy-Weisbach in un tubo liscio, il caso più favorevole.",
      "Accumulo: dispersione del manuale divisa per i gradi della prova, oppure 0,16 · √litri W/K (ipotesi di EuGEnio per accumuli ben isolati).",
      "A orari si sommano le ore accese e il calore che i tubi perdono raffreddandosi a ogni fermata. Spento: a ogni prelievo si raffredda l'acqua nel tratto fino al rubinetto."],
    limiti: ["Il calore perso in locali riscaldati d'inverno non è tutto sprecato, d'estate pesa sul raffrescamento: qui non è contato.", "Valvole, staffe e tratti senza isolante possono raddoppiare la perdita calcolata.", "La temperatura dell'acqua lungo i tubi è presa uguale a quella di partenza: con salti piccoli l'errore è piccolo."],
    fonti: [["Conduzione in un cilindro e bilancio di energia", null], FONTE_LG],
  };

  // ------------------------------------------------------------------ 45. strategie contro la legionella: energia e costi
  // o = { litri, fredda, locale, usoLitri (al giorno, a tUso), tUso, rete [kW con l'acqua a 50 °C], litriRete, tmax (acqua più calda con la macchina), cop(t) → COP, recupero 0–1 }
  // ciclo = { t, ore, volte all'anno } o null. Ritorna kWh/anno
  function strategia(o, t, ciclo) {
    const ua = uaAccumulo(o.litri) / 1000, el = (q, da, a) => { const alto = Math.max(da, Math.min(a, o.tmax)), f = a > da ? (alto - da) / (a - da) : 1, m = q * f; return { pompa: m / o.cop(alto), resistenza: q - m, calore: q }; };
    const caldo = o.usoLitri * L * (o.tUso - o.fredda) * 365, perdite = (Math.max(0, ua * (t - o.locale)) + o.rete) * 8760; let recuperato = 0, c = { pompa: 0, resistenza: 0, calore: 0 };
    if (ciclo) {
      const acqua = (o.litri + o.litriRete) * L * (ciclo.t - t), tenuta = ciclo.ore * (ua * (ciclo.t - t) + o.rete * (ciclo.t - 50) / Math.max(5, 50 - o.locale));
      c = el((acqua + Math.max(0, tenuta)) * ciclo.volte, t, ciclo.t); recuperato = Math.min(caldo, o.recupero * o.litri * L * (ciclo.t - t) * ciclo.volte);
    }
    const b = el(caldo + perdite - recuperato, o.fredda, t); return { uso: caldo, perdite, ciclo: c.calore, pompa: b.pompa + c.pompa, resistenza: b.resistenza + c.resistenza, elettrica: b.pompa + b.resistenza + c.pompa + c.resistenza, cicloEl: c.pompa + c.resistenza, cop: o.cop(Math.min(t, o.tmax)) };
  }
  const legionella = {
    n: 45, id: "legionella", titolo: "Costo delle strategie antilegionella", clima: false,
    domanda: "Quanta energia e quanto denaro costa ogni modo di gestire l'acqua calda contro la legionella. Solo energia e costi, nessuna indicazione sanitaria.",
    gruppi: [
      { titolo: "Impianto", campi: [N("litri", "Litri dell'accumulo", 2000, 50, 200000, 0), N("uso_litri", "Acqua usata al giorno [litri]", 4000, 0, 2000000, 0), N("uso", "T dell'acqua usata [°C]", 40, 30, 60, 0), N("fredda", "T dell'acqua di rete [°C]", 13, 2, 30, 0), N("locale", "T del locale [°C]", 20, 0, 40, 0), N("rete", "Perdite del ricircolo [kW]", 1, 0, 500, 2, { aiuto: "Con l'acqua a 50 °C. Le calcola «Ricircolo e perdite»." }), N("litri_rete", "Litri nei tubi", 100, 0, 50000, 0)] },
      { titolo: "Pompa di calore", campi: [N("cop", "COP di targa a 7/35", 4.2, 1.5, 8, 2), N("aria", "T media dell'aria esterna [°C]", 14, -10, 30, 0), N("tmax", "Accumulo più caldo senza resistenza [°C]", 58, 35, 85, 0, { aiuto: "Oltre lavora la resistenza, con COP 1." })] },
      { titolo: "Temperature da confrontare", campi: [N("calda", "Accumulo sempre caldo [°C]", 60, 50, 80, 0), N("tiepida", "Accumulo tiepido [°C]", 50, 35, 59, 0), N("erogata", "Acqua dallo scambiatore istantaneo [°C]", 52, 40, 65, 0), N("scarto", "Gradi in più sul primario [°C]", 5, 1, 15, 0)] },
      { titolo: "Ciclo periodico", campi: [N("t_ciclo", "T del ciclo [°C]", 65, 60, 85, 0), N("giorni", "Un ciclo ogni [giorni]", 7, 1, 60, 0), N("ore_ciclo", "Durata a caldo [h]", 1, 0.1, 24, 1), N("recupero", "Calore del ciclo usato dopo [%]", 0, 0, 100, 0, { aiuto: "0 è il caso prudente: tutto perso." })] },
      { titolo: "Costi", campi: [N("prezzo", "Prezzo elettricità [€/kWh]", null, 0.01, 2, 3, { facoltativo: true }), N("trattamento", "Trattamento continuo [€/anno]", null, 0, 500000, 0, { facoltativo: true, aiuto: "Prodotto, manutenzione e analisi." })] },
    ],
    calcola(v) {
      if (v.uso <= v.fredda) return { errore: "L'acqua usata deve essere più calda di quella di rete." };
      if (v.t_ciclo <= v.tiepida) return { errore: "Il ciclo deve essere più caldo dell'accumulo tiepido." };
      if (v.calda < v.tiepida) return { errore: "L'accumulo sempre caldo non può essere più freddo di quello tiepido." };
      if (v.calda < v.uso || v.tiepida < v.uso || v.erogata < v.uso) return { errore: "Le temperature da confrontare non possono stare sotto quella dell'acqua usata." };
      const c = copA(v.cop), o = { litri: v.litri, fredda: v.fredda, locale: v.locale, usoLitri: v.uso_litri, tUso: v.uso, rete: v.rete, litriRete: v.litri_rete, tmax: v.tmax, cop: (t) => c(v.aria, t), recupero: v.recupero / 100 }, volte = 365 / v.giorni, tt = v.erogata + v.scarto;
      const s = [{ et: "Accumulo sempre caldo", t: v.calda, r: strategia(o, v.calda, null), sotto: v.calda >= 60 ? 0 : 8760 },
        { et: "Accumulo tiepido con ciclo periodico", t: v.tiepida, r: strategia(o, v.tiepida, { t: v.t_ciclo, ore: v.ore_ciclo, volte }), sotto: Math.max(0, 8760 - volte * v.ore_ciclo) },
        { et: "Acqua tecnica e scambiatore istantaneo", t: tt, r: strategia(o, tt, null), sotto: "acqua non sanitaria" },
        { et: "Accumulo tiepido con trattamento continuo", t: v.tiepida, r: strategia(o, v.tiepida, null), sotto: 8760, extra: v.trattamento }];
      const min = Math.min(...s.map((x) => x.r.elettrica)), un = s[1].r.ciclo / volte, costo = (x) => (v.prezzo === null ? null : x.extra === null ? "manca il trattamento" : x.r.elettrica * v.prezzo + (x.extra || 0)), avvisi = [AVVISO_LG];
      if (v.t_ciclo > v.tmax || v.calda > v.tmax) avvisi.push({ testo: `Sopra ${fmt(v.tmax)} °C lavora la resistenza: ogni kWh di calore costa un kWh di elettricità.` });
      avvisi.push({ testo: "Il ciclo scalda l'accumulo e i tubi del ricircolo, ma non i rami fermi e i rubinetti poco usati, se non si fa scorrere l'acqua calda anche lì." });
      if (v.erogata < 50 || v.erogata - 2 < 50) avvisi.push({ testo: "Con lo scambiatore istantaneo il ricircolo resta acqua sanitaria: anche lì valgono i 50 °C alla base delle colonne." });
      return {
        frase: `Tenere l'accumulo sempre a ${fmt(v.calda)} °C chiede ${fmt(s[0].r.elettrica)} kWh elettrici l'anno; a ${fmt(v.tiepida)} °C con un ciclo ogni ${fmt(v.giorni)} giorni ne chiede ${fmt(s[1].r.elettrica)}.`,
        cifre: [{ v: s[0].r.elettrica - s[1].r.elettrica, u: "kWh/anno", et: "elettricità in più con l'accumulo sempre caldo" }, { v: un, dec: 1, u: "kWh", et: "calore di un ciclo" }, { v: s[1].r.ciclo, u: "kWh/anno", et: "calore di tutti i cicli" }, { v: s[0].r.cop, dec: 2, et: "COP con l'accumulo sempre caldo" }, { v: s[1].r.cop, dec: 2, et: "COP con l'accumulo tiepido" }],
        avvisi,
        grafici: [{ titolo: "Elettricità per strategia", tipo: "barre", x: ["sempre caldo", "ciclo periodico", "istantaneo", "trattamento"], serie: [{ nome: "pompa di calore", y: s.map((x) => x.r.pompa), colore: 2 }, { nome: "resistenza", y: s.map((x) => x.r.resistenza), colore: 1 }], assey: "kWh/anno" }],
        tabelle: [{ titolo: "Energia e costo delle strategie", testa: ["Strategia", "T accumulo [°C]", "Pompa di calore [kWh/anno]", "Resistenza [kWh/anno]", "In più della minima [kWh/anno]", ...(v.prezzo !== null ? ["Costo [€/anno]"] : [])], dec: [null, 0, 0, 0, 0, 0], righe: s.map((x) => [x.et, x.t, x.r.pompa, x.r.resistenza, x.r.elettrica - min, ...(v.prezzo !== null ? [costo(x)] : [])]), nota: "Le strategie non sono equivalenti dal punto di vista sanitario: la tabella confronta solo l'energia." },
          { titolo: "Da riportare a chi valuta il rischio", testa: ["Strategia", "Ore con l'accumulo sotto 60 °C [h/anno]"], dec: [null, 0], righe: s.map((x) => [x.et, x.sotto]) }, tabRegole()],
      };
    },
    metodo: ["Per tutte: calore dell'acqua usata + perdite dell'accumulo (0,16 · √litri W/K, ipotesi di EuGEnio) + perdite del ricircolo, prodotto dalla pompa di calore alla temperatura dell'accumulo più 5 °C. Sopra la temperatura massima della macchina lavora la resistenza.",
      "Ciclo = (litri dell'accumulo + litri dei tubi) · 1,163 · (T ciclo − T accumulo) / 1.000, più le perdite maggiori nelle ore a caldo. La parte di calore usata dopo dalle docce si toglie dal resto: di partenza è zero.",
      "Scambiatore istantaneo: l'accumulo contiene acqua tecnica, più calda dell'acqua prodotta dei gradi indicati; nessun ciclo."],
    limiti: ["Il conto non misura il rischio e non dice quale strategia è ammessa.", "Il COP è quello a fine carica: un accumulo a strati, che parte da acqua fredda, rende un po' di più.", "Le perdite del ricircolo sono tenute uguali per tutte le strategie, tranne che durante il ciclo."],
    fonti: [["Bilancio di energia", null], FONTE_LG],
  };

  // ------------------------------------------------------------------ 46. estate: minuti senza raffrescamento
  // kWh e ore di un carico di acqua calda: tubi in comune scaldati dalla macchina e poi raffreddati di nuovo
  function interruzione(o) {
    const acqua = o.litri * L * (o.tacc - o.tin), tubi = o.tubi * L * (o.tacc - o.tfreddo), scalda = (acqua + tubi) / (o.kwAcqua + (o.resistenza || 0)), raffredda = tubi / o.kwFreddo, ferma = o.inversione / 60;
    const ore = scalda + raffredda + ferma, coperte = o.carico > 0 ? o.litriFreddo * L * o.banda / o.carico : Infinity, scoperte = Math.max(0, ore - coperte);
    return { acqua, tubi, scalda, raffredda, ore, scoperte, gradi: o.carico * scoperte / o.capacita, ripresa: scoperte > 0 && o.carico > 0 ? (o.kwFreddo > o.carico ? o.carico * scoperte / (o.kwFreddo - o.carico) : Infinity) : 0 };
  }
  const estate = {
    n: 46, id: "estate", titolo: "Estate: minuti senza fresco", clima: false,
    domanda: "D'estate la stessa macchina fa il fresco e l'acqua calda: per quanto tempo la casa resta senza raffrescamento, e che cosa puoi fare.",
    gruppi: [
      { titolo: "Acqua calda", campi: [N("litri", "Litri da scaldare", 300, 20, 20000, 0), N("tin", "T all'inizio [°C]", 20, 5, 60, 0), N("tacc", "T alla fine [°C]", 50, 35, 70, 0), N("volte", "Volte al giorno", 1, 1, 6, 0), N("giorni", "Giorni di raffrescamento all'anno", 90, 1, 365, 0)] },
      { titolo: "Macchina d'estate", campi: [N("kw_acqua", "Potenza per l'acqua calda [kW]", 8, 0.5, 2000, 1), N("kw_freddo", "Potenza in freddo [kW]", 7, 0.5, 2000, 1), N("cop", "COP per l'acqua calda d'estate", 3.2, 1, 8, 2), N("eer", "EER in freddo", 3.5, 1, 9, 2), N("inversione", "Tempo perso per cambiare modo [min]", 10, 0, 60, 0), N("resistenza", "Resistenza in aiuto [kW]", 0, 0, 500, 1)] },
      { titolo: "Impianto e casa", campi: [N("carico", "Calore che entra in casa [kW]", 4, 0.1, 2000, 1), N("m2", "Superficie raffrescata [m²]", 120, 10, 50000, 0), N("capacita", "Inerzia utile [Wh/m²K]", 45, 10, 200, 0, { aiuto: "Ipotesi: 25 leggera, 45 media, 80 pesante." }), N("tubi", "Litri nei tubi in comune", 20, 0, 5000, 0), N("tfreddo", "Acqua fredda dell'impianto [°C]", 7, 5, 22, 0), N("litri_freddo", "Serbatoio di acqua fredda [litri]", 0, 0, 20000, 0), N("banda", "Gradi utili del serbatoio freddo [°C]", 5, 1, 15, 0)] },
    ],
    calcola(v) {
      if (v.tacc <= v.tin) return { errore: "La temperatura finale dell'acqua deve superare quella iniziale." };
      const base = { litri: v.litri, tacc: v.tacc, tin: v.tin, tubi: v.tubi, tfreddo: v.tfreddo, kwAcqua: v.kw_acqua, kwFreddo: v.kw_freddo, inversione: v.inversione, resistenza: v.resistenza, carico: v.carico, litriFreddo: v.litri_freddo, banda: v.banda, capacita: v.m2 * v.capacita / 1000 }, r = interruzione(base), n = v.volte * v.giorni, min = r.scoperte * 60;
      const quotaR = v.resistenza / (v.kw_acqua + v.resistenza), elM = (r.acqua + r.tubi) * ((1 - quotaR) / v.cop + quotaR) + r.tubi / v.eer, rec = Math.min(v.carico, v.kw_freddo) * (1 + 1 / v.eer), avvisi = [];
      const righe = [["Com'è adesso, nelle ore calde", min, r.gradi, elM * n], ["Stesso carico di notte o quando non serve fresco", 0, 0, elM * n], ["Solo resistenza nel bollitore", 0, 0, r.acqua * n], ["Scaldacqua a pompa di calore a parte (COP 3)", 0, 0, r.acqua / 3 * n]];
      if (!(v.litri_freddo > 0)) avvisi.push({ testo: `Un serbatoio di acqua fredda da ${fmt(v.carico * r.ore / (L * v.banda))} litri coprirebbe tutta la pausa.` });
      if (r.ripresa === Infinity) avvisi.push({ testo: "La potenza in freddo non supera il calore che entra: dopo la pausa la casa non recupera finché non scende il caldo.", grave: true });
      if (r.gradi > 1) avvisi.push({ testo: "La temperatura in casa sale di più di un grado: sposta l'acqua calda di notte o al mattino presto.", grave: true });
      avvisi.push({ testo: `Recupero: mentre fa il fresco, una macchina con recupero di calore può dare fino a ${fmt(rec, 1)} kW gratis all'acqua calda e scaldare questi litri in ${durata(r.acqua / rec)}. Chiedi al costruttore se lo prevede e fino a quale temperatura.` });
      const passi = [15, 20, 30, 40, 50, 60, 70, 80].map((m) => m / 50), lit = passi.map((p) => p * v.litri);
      return {
        frase: min >= 0.5 ? `Ogni carico di acqua calda lascia la casa senza fresco per circa ${durata(r.scoperte)}: dentro la temperatura sale di circa ${fmt(r.gradi, 1)} °C.` : "Il serbatoio di acqua fredda copre tutta la pausa: la casa non resta senza fresco.",
        cifre: [{ v: min, u: "minuti", et: "senza fresco a ogni carico" }, { v: r.gradi, dec: 1, u: "°C", et: "in più in casa" }, { v: durata(r.scalda), et: "per scaldare l'acqua" }, { v: r.ripresa === Infinity ? "non recupera" : durata(r.ripresa), et: "per tornare come prima" }, { v: elM * n, u: "kWh/anno", et: "elettricità per l'acqua calda d'estate" }],
        avvisi,
        grafici: [{ titolo: "Quanto conta la quantità d'acqua", tipo: "linee", x: lit, serie: [{ nome: "minuti senza fresco", y: lit.map((l) => interruzione({ ...base, litri: l }).scoperte * 60) }], assex: "litri da scaldare", assey: "minuti" }],
        tabelle: [{ titolo: "Che cosa puoi fare", testa: ["Scelta", "Minuti senza fresco", "Gradi in più in casa", "Elettricità d'estate [kWh/anno]"], dec: [null, 0, 1, 0], righe, nota: "Di notte fuori è più fresco e la macchina rende un po' di più: qui il COP è lasciato uguale." },
          { titolo: "Come si compone la pausa", testa: ["Parte", "Minuti"], dec: [null, 0], righe: [["Scaldare l'acqua e i tubi", r.scalda * 60], ["Cambiare modo", v.inversione], ["Raffreddare di nuovo i tubi", r.raffredda * 60], ["Coperti dal serbatoio freddo", -Math.min(r.ore, v.litri_freddo * L * v.banda / v.carico) * 60 + 0]] }],
      };
    },
    metodo: ["Tempo = [litri · 1,163 · (T finale − T iniziale) + litri dei tubi · 1,163 · (T finale − T fredda)] / (1.000 · potenza per l'acqua calda), più il tempo per cambiare modo, più quello per raffreddare di nuovo i tubi con la potenza in freddo.",
      "Temperatura in casa: calore che entra · tempo scoperto / inerzia utile. È la salita massima: nella realtà, scaldandosi, la casa prende un po' meno calore.",
      "Recupero: calore gratis = potenza in freddo usata · (1 + 1/EER)."],
    limiti: ["La potenza per l'acqua calda cala quando l'acqua si scalda: usa quella del catalogo con aria a 30–35 °C e acqua alla temperatura finale.", "L'umidità torna a salire prima della temperatura: il disagio può arrivare anche con meno di un grado."],
    fonti: [["Bilancio di energia", null]],
  };

  // ------------------------------------------------------------------ 47. scaldacqua a pompa di calore: da dove prende l'aria
  // cantina: temperatura di equilibrio con calore tolto w [W]. ua = { casa, terreno, fuori } [W/K]
  const equilibrio = (ua, t, w = 0) => (ua.casa * t.casa + ua.terreno * t.terreno + ua.fuori * t.fuori - w) / (ua.casa + ua.terreno + ua.fuori);
  const copNetto = (cop, copRisc) => 1 / (1 / cop + (1 - 1 / cop) / copRisc);
  // un giorno di una stagione: st = { te, ti, tipo: "inverno"|"estate"|"mezza" }; ritorna elettricità netta, calore tolto, T dell'aria o dell'acqua presa
  function scaldacquaGiorno(dove, q, m, st) {
    const inv = st.tipo === "inverno", est = st.tipo === "estate", peso = (kWh) => (inv ? kWh / m.copRisc : est ? -kWh / m.eer : 0);
    if (dove === "casa") { const el = q / m.cop(st.ti); return { el, netta: el + peso(q - el), tolto: q - el, aria: st.ti }; }
    if (dove === "espulsa") { const el = q / m.cop(st.ti), aria = 0.34 * m.portata * q / m.kw / 1000 * (st.ti - st.te); return { el, netta: el + (inv ? Math.max(0, aria) / m.copRisc : est ? Math.max(0, -aria) / m.eer : 0), tolto: q - el, aria: st.ti }; }
    if (dove === "cantina") {
      const t = { casa: st.ti, terreno: m.terreno, fuori: st.te }, prima = equilibrio(m.ua, t); let tc = prima;
      for (let i = 0; i < 60; i++) tc = (tc + equilibrio(m.ua, t, q * (1 - 1 / m.cop(tc)) * 1000 / 24)) / 2;
      const el = q / m.cop(tc); return { el, netta: el + peso(m.ua.casa * (prima - tc) * 24 / 1000), tolto: q - el, aria: tc, prima };
    }
    if (dove === "fuori") { const el = q / m.cop(st.te); return { el, netta: el, tolto: q - el, aria: st.te }; }
    const ta = est ? m.anelloEstate : m.anello, el = q / m.copAnello(ta); return { el, netta: el + (est ? -(q - el) / m.eer : (q - el) / m.copRisc), tolto: q - el, aria: ta };   // due macchine in serie
  }
  const scaldacqua = {
    n: 47, id: "scaldacqua", titolo: "Scaldacqua: da dove prende l'aria", clima: false,
    domanda: "Uno scaldacqua a pompa di calore raffredda il locale da cui prende l'aria: quanto rende davvero, e quanto si raffredda la cantina.",
    gruppi: [
      { titolo: "Acqua calda", campi: [N("litri", "Acqua usata al giorno [litri]", 150, 20, 5000, 0), N("uso", "T dell'acqua usata [°C]", 40, 30, 60, 0), N("fredda", "T dell'acqua di rete [°C]", 13, 2, 30, 0), N("tacc", "T dell'accumulo [°C]", 55, 40, 70, 0)] },
      { titolo: "Scaldacqua", campi: [N("cop", "COP di prova", 3, 1.5, 6, 2), N("t_prova", "Aria della prova [°C]", 14, -10, 30, 0), N("kw", "Calore reso all'acqua [kW]", 1.5, 0.3, 50, 1), N("portata", "Aria del ventilatore [m³/h]", 350, 50, 20000, 0)] },
      { titolo: "Stagioni", nota: "Temperature medie di esempio: scrivi quelle del tuo comune.", campi: [N("g_inv", "Giorni di riscaldamento", 180, 0, 365, 0), N("te_inv", "T media fuori, inverno [°C]", 7, -20, 20, 1), N("g_est", "Giorni di raffrescamento", 60, 0, 365, 0), N("te_est", "T media fuori, estate [°C]", 26, 15, 40, 1), N("te_mezza", "T media fuori, resto dell'anno [°C]", 16, 0, 30, 1), N("ti_inv", "Casa d'inverno [°C]", 20, 10, 25, 0), N("ti_est", "Casa d'estate [°C]", 26, 20, 32, 0)] },
      { titolo: "Casa", campi: [N("cop_risc", "COP del riscaldamento di casa", 3.5, 0.3, 8, 2, { aiuto: "Con una caldaia: rendimento · prezzo del kWh elettrico / prezzo del kWh di gas." }), C("fresco", "D'estate la casa è raffrescata", true), N("eer", "EER del raffrescamento", 3, 1, 9, 2, { se: (v) => v.fresco })] },
      { titolo: "Cantina", nota: "Scambio della cantina con la casa, il terreno e l'esterno: circa U · superficie. Valori di esempio per 30 m².", campi: [N("ua_casa", "Scambio con la casa [W/K]", 30, 0, 2000, 0), N("ua_terreno", "Scambio con il terreno [W/K]", 40, 0, 2000, 0), N("ua_fuori", "Scambio con l'esterno [W/K]", 10, 1, 2000, 0), N("terreno", "T del terreno [°C]", 14, 2, 25, 0)] },
      { titolo: "Due macchine in serie", campi: [C("cascata", "Confronta anche uno scaldacqua sull'acqua dell'impianto", false), N("anello", "Acqua dell'impianto d'inverno [°C]", 30, 15, 45, 0, { se: (v) => v.cascata }), N("anello_est", "Ritorno dell'acqua fredda d'estate [°C]", 15, 8, 25, 0, { se: (v) => v.cascata }), N("cop_acqua", "COP acqua-acqua, da 30 °C all'accumulo", 4.5, 1.5, 8, 2, { se: (v) => v.cascata })] },
    ],
    calcola(v) {
      if (v.uso <= v.fredda) return { errore: "L'acqua usata deve essere più calda di quella di rete." };
      if (v.g_inv + v.g_est > 365) return { errore: "I giorni di riscaldamento e di raffrescamento insieme superano 365." };
      if (v.t_prova >= v.tacc - 10) return { errore: "L'aria della prova deve essere molto più fredda dell'accumulo." };
      const q = v.litri * L * (v.uso - v.fredda), ma = B.pompa({ cop: v.cop, ts: v.t_prova, tw: v.tacc }), mb = B.pompa({ cop: v.cop_acqua, ts: 30, tw: v.tacc, fonte: "acqua" }), ore = q / v.kw;
      if (ore > 24) return { errore: `Con questa potenza servirebbero ${fmt(ore)} ore al giorno: aumenta i kW o riduci i litri.` };
      const m = { cop: (t) => ma.cop(t), copAnello: (t) => mb.cop(t), copRisc: v.cop_risc, eer: v.eer, portata: v.portata, kw: v.kw, terreno: v.terreno, ua: { casa: v.ua_casa, terreno: v.ua_terreno, fuori: v.ua_fuori }, anello: v.anello, anelloEstate: v.anello_est };
      const st = [{ et: "inverno", tipo: "inverno", g: v.g_inv, te: v.te_inv, ti: v.ti_inv }, { et: "mezza stagione", tipo: "mezza", g: 365 - v.g_inv - v.g_est, te: v.te_mezza, ti: (v.ti_inv + v.ti_est) / 2 }, { et: "estate", tipo: v.fresco ? "estate" : "mezza", g: v.g_est, te: v.te_est, ti: v.ti_est }];
      const dove = [["casa", "Casa, aria fredda resa in casa"], ["espulsa", "Casa, aria buttata fuori"], ["cantina", "Cantina non riscaldata"], ["fuori", "Aria esterna con i canali"], ...(v.cascata ? [["anello", "Acqua dell'impianto (due macchine)"]] : [])].map(([k, et]) => { const r = st.map((s) => scaldacquaGiorno(k, q, m, s)), netta = r.reduce((a, x, i) => a + x.netta * st[i].g, 0), el = r.reduce((a, x, i) => a + x.el * st[i].g, 0); return { k, et, r, netta, el }; });
      const caldo = q * 365, bravo = dove.reduce((a, x) => (x.netta < a.netta ? x : a)), pari = dove.filter((x) => x !== bravo && x.netta - bravo.netta < 0.05 * Math.abs(bravo.netta)), casa = dove[0], can = dove[2].r[0], copDi = (netta, c) => (netta > 0 ? c / netta : Infinity), resa = (netta, c) => { const x = copDi(netta, c); return x === Infinity || x > 20 ? "oltre 20" : x; }, avvisi = [];
      if (can.aria < 5 && v.g_inv > 0) avvisi.push({ testo: `D'inverno la cantina scenderebbe a circa ${fmt(can.aria)} °C: sotto i 5 °C molti scaldacqua si fermano o passano alla resistenza.`, grave: true });
      avvisi.push({ testo: "Non prendere aria da un locale con caminetti, stufe o apparecchi a gas che usano l'aria della stanza: il ventilatore può richiamare i fumi.", grave: true }, { testo: "Il COP di prova comprende già le perdite del serbatoio: qui non sono aggiunte." });
      if (v.te_inv < 5) avvisi.push({ testo: "Con aria esterna sotto i 5–7 °C c'è anche la brina, che qui non è contata: la resa con i canali è un po' ottimista." });
      return {
        frase: pari.length ? `Poca differenza (meno del 5 %) fra queste scelte: ${[bravo, ...pari].map((x) => x.et.toLowerCase()).join("; ")}. Circa ${fmt(bravo.netta)} kWh elettrici l'anno, effetti su riscaldamento e raffrescamento compresi.`
          : `Consuma meno: ${bravo.et.toLowerCase()}, con ${fmt(bravo.netta)} kWh elettrici l'anno, effetti su riscaldamento e raffrescamento compresi.`,
        cifre: [{ v: resa(casa.r[0].netta, q), dec: 2, et: "COP vero d'inverno con l'aria di casa", nota: `dello scaldacqua da solo: ${fmt(q / casa.r[0].el, 2)}` }, { v: casa.r[0].tolto * 1000 / 24, u: "W", et: "di calore tolto alla casa, in media" }, { v: can.prima - can.aria, dec: 1, u: "°C", et: "persi dalla cantina d'inverno", nota: `da ${fmt(can.prima, 1)} a ${fmt(can.aria, 1)} °C` }, { v: casa.netta - bravo.netta, u: "kWh/anno", et: "in più con l'aria di casa rispetto alla scelta migliore" }, { v: ore, dec: 1, u: "h/giorno", et: "di funzionamento" }],
        avvisi,
        grafici: [{ titolo: "Elettricità di un anno, effetti sulla casa compresi", tipo: "barre", x: dove.map((d) => ({ casa: "casa", espulsa: "casa, espulsa", cantina: "cantina", fuori: "fuori", anello: "impianto" })[d.k]), serie: [{ nome: "solo scaldacqua", y: dove.map((d) => d.el), colore: 2 }, { nome: "con gli effetti sulla casa", y: dove.map((d) => d.netta), colore: 1 }], assey: "kWh/anno" }],
        tabelle: [{ titolo: "Da dove prende il calore", testa: ["Posizione", "Scaldacqua [kWh/anno]", "Effetto sulla casa [kWh/anno]", "Totale [kWh/anno]", "Resa vera"], dec: [null, 0, 0, 0, 2], righe: dove.map((d) => [d.et, d.el, d.netta - d.el, d.netta, resa(d.netta, caldo)]) },
          { titolo: "Resa vera per stagione", testa: ["Posizione", ...st.map((s) => `${s.et[0].toUpperCase()}${s.et.slice(1)}`)], dec: [null, 2, 2, 2], righe: dove.map((d) => [d.et, ...d.r.map((x, i) => (st[i].g > 0 ? resa(x.netta, q) : null))]), nota: "D'estate l'aria fredda resa in casa aiuta il raffrescamento, se c'è." },
          { titolo: "Cantina: temperatura media", testa: ["Stagione", "Senza scaldacqua [°C]", "Con scaldacqua [°C]"], dec: [null, 1, 1], righe: dove[2].r.map((x, i) => [st[i].et, x.prima, x.aria]) }],
      };
    },
    metodo: ["Calore tolto all'aria = calore dell'acqua · (1 − 1/COP). In casa, d'inverno, lo rimette il riscaldamento: COP vero = 1 / [1/COP + (1 − 1/COP) / COP del riscaldamento]. D'estate, se la casa è raffrescata, lo stesso calore è raffrescamento gratis.",
      "Se l'aria di casa viene buttata fuori, la casa perde l'aria calda che se ne va e ne riceve altrettanta esterna: 0,34 · m³/h · ore · (T casa − T fuori). Il calore tolto dalla macchina a quell'aria non si conta una seconda volta.",
      "Cantina: temperatura a cui il calore che entra da casa, terreno ed esterno pareggia quello tolto. La cantina più fredda prende più calore dalla casa: d'inverno lo paga il riscaldamento.",
      "Due macchine in serie: la prima scalda l'acqua dell'impianto, lo scaldacqua la usa come sorgente. Resa totale = COP1 · COP2 / (COP1 + COP2 − 1). D'estate la sorgente è il ritorno dell'acqua fredda.",
      "Il COP cambia con l'aria presa secondo il ciclo di Carnot tarato sul dato di prova."],
    limiti: ["Se l'aria buttata fuori è già quella della ventilazione obbligatoria, la sua perdita non va contata di nuovo: per quella scelta guarda solo il consumo dello scaldacqua.", "Le medie di stagione nascondono i giorni più freddi, quando la cantina scende di più.", "Il ventilatore lavora di più con canali lunghi: il costruttore indica la lunghezza massima.", "Con un riscaldamento a gas il COP del riscaldamento va scritto come equivalente in costo, e i kWh elettrici sono equivalenti."],
    fonti: [["Bilancio di energia e di massa", null]],
  };

  const API = { strumenti: [accumulo, ricircolo, legionella, estate, scaldacqua], REGOLE, giornata, salti, litriAccumulo, potenzaMinima, mandataSerpentino, wattMetro, metriPerMetro, portataMassima, uaAccumulo, tubiGiorno, strategia, interruzione, equilibrio, copNetto, scaldacquaGiorno };
  (radice.EUGENIO_PDC_STRUMENTI = radice.EUGENIO_PDC_STRUMENTI || []).push(...API.strumenti);
  if (typeof module !== "undefined" && module.exports) module.exports = API;
})(typeof self !== "undefined" ? self : globalThis);
