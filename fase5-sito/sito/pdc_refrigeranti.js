"use strict";
// Pompe di calore › Gas refrigeranti, calcoli 29–36 (regole in formule_pdc/CONTRATTO.md; formule in formule_pdc/refrigeranti.md).
// Le regole di legge stanno in REGOLE, DIVIETI e DEROGHE: chi le aggiorna cambia solo quei dati, con fonte e data di verifica.
(function (radice) {
  const nodo = typeof require === "function" && typeof document === "undefined";
  const B = nodo ? require("./pdc_base.js") : radice.EUGENIO_PDC_BASE, { N, S, C, T, R, F, fmt } = nodo ? require("./pdc_pagina.js") : radice.EUGENIO_PDC_PAGINA;
  const fin = Number.isFinite, somma = (v) => v.reduce((s, x) => s + x, 0);

  // ================================================================== regole di legge
  const UE573 = "https://eur-lex.europa.eu/legal-content/IT/TXT/HTML/?uri=OJ%3AL_202400573", VERIFICA = "02/01/2027";
  const DEROGHE_UE = "https://climate.ec.europa.eu/areas-action/fluorinated-greenhouse-gases/documentation/f-gas-legislation_en";
  // verificata: true = letta sul testo ufficiale (o sulla sua copia in Gazzetta); false = solo fonte secondaria o testo che lascia dubbi
  const REGOLE = {
    soglie: { art: "Reg. (UE) 2024/573, art. 5, par. 1", testo: "Controllo delle perdite da 5 t di CO2 equivalente (gas dell'allegato I) o da 1 kg (gas dell'allegato II, sezione 1). Ermetiche ed etichettate: esenti sotto 10 t o 2 kg; negli edifici residenziali sotto 3 kg di gas.", url: UE573, data: VERIFICA, verificata: true },
    frequenza: { art: "Reg. (UE) 2024/573, art. 5, par. 6", testo: "Ogni 12 mesi sotto 50 t o 10 kg; ogni 6 mesi sotto 500 t o 100 kg; ogni 3 mesi oltre. Con un sistema di rilevamento i mesi raddoppiano.", url: UE573, data: VERIFICA, verificata: true },
    riparazione: { art: "Reg. (UE) 2024/573, art. 4, par. 5", testo: "La perdita si ripara senza ritardi. Poi una persona certificata ricontrolla: dopo almeno 24 ore di funzionamento ed entro un mese.", url: UE573, data: VERIFICA, verificata: true },
    rilevatore: { art: "Reg. (UE) 2024/573, art. 6, par. 1 e 3", testo: "Da 500 t di CO2 equivalente o da 100 kg di gas dell'allegato II, sezione 1, serve un sistema di rilevamento delle perdite, da controllare almeno ogni 12 mesi.", url: UE573, data: VERIFICA, verificata: true },
    registro: { art: "Reg. (UE) 2024/573, art. 7", testo: "Registro per ogni apparecchiatura soggetta ai controlli, conservato almeno 5 anni se i dati non sono in una banca dati pubblica.", url: UE573, data: VERIFICA, verificata: true },
    miscele: { art: "Miscele e circuiti (UBA)", testo: "Lettura dell'agenzia tedesca per l'ambiente (UBA), non una regola scritta. Nelle miscele ogni parte si confronta con la sua soglia: gli HFC in t di CO2 equivalente, gli HFO in kg. I circuiti che non possono perdere insieme contano separati.", url: "https://www.umweltbundesamt.de/en/node/18612", data: VERIFICA, verificata: false },
    banca: { art: "D.P.R. 146/2018, art. 16", testo: "In Italia l'impresa certificata comunica alla Banca dati F-gas installazioni, controlli, riparazioni e smantellamenti entro 30 giorni; il gestore può scaricare l'attestato. Il decreto è scritto sul regolamento precedente.", url: "https://certifico.com/ambiente/legislazione-ambiente/246-legislazione-emissioni/7525-d-p-r-16-novembre-2018-n-146", data: VERIFICA, verificata: false },
    vendita: { art: "Reg. (UE) 2024/573, art. 11, par. 1", testo: "Vietata l'immissione sul mercato (prima fornitura nell'Unione) dalle date dell'allegato IV. Chi fornisce una macchina già immessa prima del divieto, passato un anno, deve poterlo dimostrare. I ricambi per le macchine esistenti restano ammessi se non aumentano potenza, quantità di gas o GWP.", url: UE573, data: VERIFICA, verificata: true },
    divieti: { art: "Reg. (UE) 2024/573, allegato IV, punti 4, 5, 7, 8 e 9", testo: "Date, potenze e GWP dei divieti per tipo di macchina. In alcune righe il testo italiano è scritto male (12 kW e 750 «pari a», 50 kW «inferiore a»): vale la lettura degli atti di deroga, «fino a» e «pari o superiore».", url: UE573, data: VERIFICA, verificata: true },
    ricaricaFreddo: { art: "Reg. (UE) 2024/573, art. 13, par. 3 e 5", testo: "Refrigerazione: gas con GWP da 2.500 vietato per la manutenzione dal 01/01/2025, rigenerato e riciclato ammesso fino al 01/01/2030. Dal 01/01/2032 vietato anche da 750, gruppi frigo esclusi, con rigenerato e riciclato ancora ammessi.", url: UE573, data: VERIFICA, verificata: true },
    ricaricaClima: { art: "Reg. (UE) 2024/573, art. 13, par. 4", testo: "Condizionamento e pompe di calore: gas con GWP da 2.500 vietato per la manutenzione dal 01/01/2026, rigenerato e riciclato ammesso fino al 01/01/2032.", url: UE573, data: VERIFICA, verificata: true },
    gwp: { art: "Reg. (UE) 2024/573, allegati I, II e VI", testo: "GWP dei gas puri; per le miscele media pesata sulla massa dei componenti.", url: UE573, data: VERIFICA, verificata: true },
    deroghe: { art: "Deroghe europee del 2026", testo: "Regolamenti di esecuzione (UE) 2026/286, 1975, 2485, 2486, 2491 e 2520. Deroghe a tempo per pochi tipi di macchina, con etichetta apposita. L'elenco è sulla pagina della Commissione; il 2026/2520 è su EUR-Lex. Leggi nell'atto la potenza esatta: a 12 kW giusti può cambiare.", url: DEROGHE_UE, data: VERIFICA, verificata: true },
    ozono: { art: "Reg. (UE) 2024/590, art. 4 e 21", testo: "R22: impiego vietato, quindi niente ricariche. Controllo delle perdite da 3 kg (ermetiche da 6 kg) ogni 12 mesi, da 30 kg ogni 6, da 300 kg ogni 3.", url: "https://eur-lex.europa.eu/eli/reg/2024/590/oj", data: VERIFICA, verificata: false },
  };
  // allegato IV: kw = [sopra, fino a], g = GWP da cui scatta (0 = ogni gas fluorurato), s = salvo requisiti di sicurezza del sito,
  // rip = GWP massimo se vale la sicurezza, hfc = solo gas dell'allegato I, kg = solo sotto questa carica
  const SPLIT = ["split_aa", "split_aw", "multi", "doppio_aa", "doppio_aw"];
  const DIVIETI = [
    { p: "4", t: ["refr_auto"], g: 150, dal: "2025-01-01", s: true },
    { p: "5 a", t: ["refr"], g: 2500, dal: "2020-01-01", hfc: true }, { p: "5 b", t: ["refr"], g: 2500, dal: "2025-01-01" }, { p: "5 c", t: ["refr"], g: 150, dal: "2030-01-01", s: true },
    { p: "7 a", t: ["chiller"], g: 2500, dal: "2020-01-01", hfc: true }, { p: "7 b", t: ["chiller"], kw: [0, 12], g: 150, dal: "2027-01-01", s: true },
    { p: "7 c", t: ["chiller"], kw: [0, 12], g: 0, dal: "2032-01-01", s: true }, { p: "7 d", t: ["chiller"], kw: [12, Infinity], g: 750, dal: "2027-01-01", s: true },
    { p: "8 a", t: ["spostabile"], g: 150, dal: "2020-01-01", hfc: true }, { p: "8 b", t: ["mono", "spostabile"], kw: [0, 12], g: 150, dal: "2027-01-01", s: true, rip: 750 },
    { p: "8 c", t: ["mono", "spostabile"], kw: [0, 12], g: 0, dal: "2032-01-01", s: true, rip: 750 }, { p: "8 d", t: ["mono"], kw: [12, 50], g: 150, dal: "2027-01-01", s: true, rip: 750 },
    { p: "8 e", t: ["mono", "spostabile"], kw: [12, Infinity], g: 150, dal: "2030-01-01", s: true, rip: 750 },
    { p: "9 a", t: ["split_aa", "split_aw"], g: 750, dal: "2025-01-01", hfc: true, kg: 3 }, { p: "9 b", t: ["split_aw", "doppio_aw"], kw: [0, 12], g: 150, dal: "2027-01-01", s: true },
    { p: "9 c", t: ["split_aa", "multi", "doppio_aa"], kw: [0, 12], g: 150, dal: "2029-01-01", s: true }, { p: "9 d", t: SPLIT, kw: [0, 12], g: 0, dal: "2035-01-01", s: true },
    { p: "9 e", t: SPLIT, kw: [12, Infinity], g: 750, dal: "2029-01-01", s: true }, { p: "9 f", t: SPLIT, kw: [12, Infinity], g: 150, dal: "2033-01-01", s: true },
  ];
  const DEROGHE = {
    medicale: { et: "Gruppo frigo medicale per terapia intensiva o salvavita", atto: "2026/2491", fasce: [{ p: ["7 b"], kw: [0, 12], al: "2028-12-31" }] },
    utensili: { et: "Gruppo frigo dentro una macchina utensile", atto: "2026/2485", fasce: [{ p: ["7 b"], kw: [0, 12], al: "2030-12-31" }] },
    aria: { et: "Essiccatore per aria compressa", atto: "2026/1975", fasce: [{ p: ["7 b", "8 b"], kw: [0, 12], al: "2030-12-31" }, { p: ["8 d"], kw: [12, 50], al: "2030-12-31" }] },
    chip: { et: "Gruppo frigo fino a 12 kW per fabbricare semiconduttori", atto: "2026/286", fasce: [{ p: ["7 b"], kw: [0, 12], al: "2029-12-31" }] },
    interno: { et: "Monoblocco da interno acqua-acqua o salamoia-acqua, 20–50 kW", atto: "2026/2486", fasce: [{ p: ["8 d"], kw: [20, 50], al: "2027-12-31" }] },
    doppio: { et: "Aria-acqua da interno a doppio condotto, fino a 12 kW", atto: "2026/2486", fasce: [{ p: ["9 b"], kw: [0, 12], al: "2027-12-31" }] },
    asciuga: { et: "Asciugabiancheria industriale a pompa di calore", atto: "2026/2520", fasce: [{ p: ["8 b"], kw: [0, 10], al: "2028-12-31" }, { p: ["8 b"], kw: [10, 12], al: "2030-12-31" }, { p: ["8 d"], kw: [12, 50], al: "2030-12-31" }] },
  };
  const TIPI = [["chiller", "Gruppo frigo (chiller)"], ["mono", "Monoblocco o altra macchina autonoma"], ["reversibile", "Monoblocco ad acqua, caldo e freddo"], ["split_aa", "Split aria-aria, una sola unità interna"], ["split_aw", "Split aria-acqua"],
    ["multi", "Multisplit o VRF"], ["doppio_aa", "A doppio condotto, aria-aria"], ["doppio_aw", "A doppio condotto, aria-acqua"], ["spostabile", "Condizionatore portatile con spina"], ["refr_auto", "Refrigerazione: apparecchio autonomo"], ["refr", "Refrigerazione: altro impianto"]];
  const NOME_TIPO = Object.fromEntries(TIPI);

  // ================================================================== gas
  // gwp a 100 anni e a 20 anni; all = allegato del regolamento (1 = HFC, 2 = HFO, 0 = non fluorurato); m = g/mol
  const PURI = {
    R32: { gwp: 675, g20: 2690, all: 1, m: 52.02 }, R125: { gwp: 3500, g20: 6740, all: 1, m: 120.02 }, R134a: { gwp: 1430, g20: 4140, all: 1, m: 102.03 }, R143a: { gwp: 4470, g20: 7840, all: 1, m: 84.04 }, R152a: { gwp: 124, g20: 591, all: 1, m: 66.05 }, R227ea: { gwp: 3220, g20: 5850, all: 1, m: 170.03 },
    R1234yf: { gwp: 0.501, g20: 1.81, all: 2, m: 114.04 }, "R1234ze(E)": { gwp: 1.37, g20: 4.94, all: 2, m: 114.04 }, R290: { gwp: 0.02, g20: 0.02, all: 0, m: 44.1 }, R600a: { gwp: 0, g20: 0, all: 0, m: 58.12 }, R717: { gwp: 0, g20: 0, all: 0, m: 17.03 }, R744: { gwp: 1, g20: 1, all: 0, m: 44.01 },
  };
  const MISCELE = {
    R404A: { R125: 44, R143a: 52, R134a: 4 }, R407A: { R32: 20, R125: 40, R134a: 40 }, R407C: { R32: 23, R125: 25, R134a: 52 }, R407F: { R32: 30, R125: 30, R134a: 40 }, R410A: { R32: 50, R125: 50 }, R422D: { R125: 65.1, R134a: 31.5, R600a: 3.4 },
    R448A: { R32: 26, R125: 26, R1234yf: 20, R134a: 21, "R1234ze(E)": 7 }, R449A: { R32: 24.3, R125: 24.7, R1234yf: 25.3, R134a: 25.7 }, R450A: { R134a: 42, "R1234ze(E)": 58 }, R452A: { R32: 11, R125: 59, R1234yf: 30 }, R452B: { R32: 67, R125: 7, R1234yf: 26 },
    R454A: { R32: 35, R1234yf: 65 }, R454B: { R32: 68.9, R1234yf: 31.1 }, R454C: { R32: 21.5, R1234yf: 78.5 }, R455A: { R744: 3, R32: 21.5, R1234yf: 75.5 }, R507A: { R125: 50, R143a: 50 }, R513A: { R1234yf: 56, R134a: 44 }, R515B: { "R1234ze(E)": 91.1, R227ea: 8.9 },
  };
  const INFIAMMABILI = new Set(["R32", "R152a", "R1234yf", "R1234ze(E)", "R290", "R600a", "R717", "R452B", "R454A", "R454B", "R454C", "R455A"]);
  // limite inferiore di infiammabilità dei gas puri [% in volume] (tabella ESCO Institute); miscele infiammabili: regola di Le Chatelier
  const LFL_VOL = { R32: 14.4, R1234yf: 6.2, R717: 15, R152a: 3.9, R290: 2.1, R600a: 1.8 };
  // liquido saturo a 40 °C [kg/m³] e pressione assoluta di bolla a 50 °C [bar], da CoolProp 8.2
  const FISICA = { R32: [893, 31.4], R134a: [1147, 13.2], R152a: [860, 11.8], R1234yf: [1034, 13], "R1234ze(E)": [1112, 10], R290: [467, 17.1], R600a: [531, 6.8], R717: [580, 20.3], R22: [1129, 19.4], R410A: [976, 30.7], R407C: [1068, 22.2], R404A: [965, 23.1], R507A: [966, 23.6], R407A: [1071, 23.2], R407F: [1044, null], R422D: [1065, 21],
    R448A: [1026, 23.8], R449A: [1026, 23.4], R450A: [1124, 11.8], R452A: [1042, 23.9], R452B: [924, 29.5], R454A: [957, 24.5], R454B: [917, 29.2], R454C: [981, 21.3], R455A: [966, 24.4], R513A: [1074, 13.7], R515B: [1127, 10] };
  const VMOLARE = 24.465;                                   // litri per mole a 25 °C e 101.325 Pa
  const composizione = (id) => MISCELE[id] || (PURI[id] ? { [id]: 100 } : null);
  function gas(id, libero) {
    if (id === "R22") return { id, gwp: 1960, g20: null, gwpHfc: 0, hfo: 0, hfc: false, fluorurato: false, ozono: true, infiammabile: false, m: 86.47, rho: 1129, p50: 19.4, lflVol: null, testo: "HCFC puro" };
    if (id === "altro") { const o = libero || {}; return { id: "gas scritto da te", gwp: o.gwp, g20: null, gwpHfc: o.gwp, hfo: (o.hfo || 0) / 100, hfc: o.gwp >= 5, fluorurato: true, infiammabile: null, m: null, rho: null, p50: null, lflVol: null, testo: "dati tuoi" }; }
    const c = composizione(id); if (!c) return null;
    const e = Object.entries(c), medio = (k) => somma(e.map(([x, q]) => q / 100 * PURI[x][k])), parte = (a) => somma(e.filter(([x]) => PURI[x].all === a).map(([, q]) => q / 100));
    const moli = e.map(([x, q]) => [x, q / PURI[x].m]), tot = somma(moli.map((x) => x[1])), infiammabile = INFIAMMABILI.has(id);
    // Le Chatelier solo se ogni componente ha un limite o è CO2 (che non brucia: il limite vero è più alto)
    const lfl = infiammabile && moli.every(([x]) => LFL_VOL[x] || x === "R744") ? 1 / somma(moli.map(([x, n]) => (LFL_VOL[x] ? n / tot / LFL_VOL[x] : 0))) : null;
    return { id, gwp: medio("gwp"), g20: medio("g20"), gwpHfc: somma(e.filter(([x]) => PURI[x].all === 1).map(([x, q]) => q / 100 * PURI[x].gwp)), hfo: parte(2), hfc: parte(1) > 0, fluorurato: parte(1) + parte(2) > 0, infiammabile, m: 100 / tot,
      rho: FISICA[id] ? FISICA[id][0] : null, p50: FISICA[id] ? FISICA[id][1] : null, lflVol: lfl, testo: e.length > 1 ? e.map(([x, q]) => `${x} ${fmt(q, q % 1 ? 1 : 0)} %`).join(", ") : "gas puro" };
  }
  const lflKg = (g) => (g.lflVol ? g.lflVol / 100 * g.m / VMOLARE : null);     // kg/m³ a 25 °C
  const ELENCO = ["R32", "R410A", "R454B", "R454C", "R452B", "R455A", "R290", "R134a", "R513A", "R1234ze(E)", "R1234yf", "R515B", "R450A", "R407C", "R407A", "R407F", "R404A", "R507A", "R448A", "R449A", "R452A", "R454A", "R422D", "R152a", "R22", "R744", "R717", "R600a"];
  const SOPRANNOMI = { R290: "R290 (propano)", R744: "R744 (CO2)", R717: "R717 (ammoniaca)", R600a: "R600a (isobutano)", R22: "R22 (vecchio, lede l'ozono)" };
  const VOCI = ELENCO.map((x) => [x, SOPRANNOMI[x] || x]), VOCI_ALTRO = [...VOCI, ["altro", "Altro: scrivo il GWP"]], dec = (x) => (x < 10 ? 1 : 0);
  const campiAltro = [N("gwp_altro", "GWP del gas", 500, 0, 15000, 1, { se: (v) => v.gas === "altro" }), N("hfo_altro", "Parte di HFO in peso [%]", 0, 0, 100, 1, { se: (v) => v.gas === "altro" })];
  const gasDi = (v) => gas(v.gas, { gwp: v.gwp_altro, hfo: v.hfo_altro });

  // ================================================================== date
  const due = (x) => String(x).padStart(2, "0"), iso = (a, m, g) => `${a}-${due(m)}-${due(g)}`;
  function leggiData(t) {
    const s = String(t || "").trim(); let q = /^(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})$/.exec(s), a, m, g;
    if (q) [a, m, g] = [+q[3], +q[2], +q[1]]; else if ((q = /^(\d{4})-(\d{1,2})-(\d{1,2})$/.exec(s))) [a, m, g] = [+q[1], +q[2], +q[3]]; else return null;
    const d = new Date(Date.UTC(a, m - 1, g)); return a >= 1980 && a <= 2100 && d.getUTCMonth() === m - 1 && d.getUTCDate() === g ? iso(a, m, g) : null;
  }
  const scriviData = (d) => (d ? d.split("-").reverse().join("/") : "—");
  const giorni = (da, a) => Math.round((Date.parse(a) - Date.parse(da)) / 86400000);
  function piuMesi(d, n) { const [a, m, g] = d.split("-").map(Number), k = a * 12 + m - 1 + n, aa = Math.floor(k / 12), mm = k % 12 + 1, max = new Date(Date.UTC(aa, mm, 0)).getUTCDate(); return iso(aa, mm, Math.min(g, max)); }
  const OGGI = ((d) => `${due(d.getDate())}/${due(d.getMonth() + 1)}/${d.getFullYear()}`)(new Date());
  const ERR_DATA = (et) => `${et}: scrivi la data come 31/12/2026.`;

  // ================================================================== 29. controlli delle perdite
  const MESI = [0, 12, 6, 3], livello = (x, s) => (x >= s * 100 ? 3 : x >= s * 10 ? 2 : x >= s ? 1 : 0), tieni = (x) => Math.round(x * 1e9) / 1e9;
  // o = { kg, ermetica, residenziale, rilevatore } → t totali, t dei soli HFC, kg di HFO, livello 0–3, mesi (0 = nessun controllo periodico)
  function controlli(g, o) {
    const t = o.kg * g.gwp / 1000, tHfc = tieni(o.kg * g.gwpHfc / 1000), kgHfo = tieni(o.kg * g.hfo);
    if (g.ozono) { const l = o.ermetica && o.kg < 6 ? 0 : livello(o.kg, 3); return { t, tHfc: 0, kgHfo: 0, livello: l, esente: l === 0 && o.kg >= 3, mesi: MESI[l], rilevatoreObbligo: false }; }
    const l = g.fluorurato ? Math.max(livello(tHfc, 5), livello(kgHfo, 1)) : 0;
    const esente = l > 0 && !!o.ermetica && ((tHfc < 10 && kgHfo < 2) || (!!o.residenziale && o.kg < 3));
    return { t, tHfc, kgHfo, livello: esente ? 0 : l, esente, mesi: esente || !l ? 0 : MESI[l] * (o.rilevatore ? 2 : 1), rilevatoreObbligo: l === 3 && !esente };
  }
  // kg da cui scatta ogni soglia: t in tonnellate per gli HFC, k in kg per gli HFO
  const kgSoglia = (g, t, k) => (g.ozono ? null : Math.min(g.gwpHfc > 0 ? 1000 * t / g.gwpHfc : Infinity, g.hfo > 0 ? k / g.hfo : Infinity));
  const righeRegole = (chiavi) => ({ titolo: "Regole usate", testa: ["Regola", "Letta sulla Gazzetta", "Data", "Che cosa dice"], dec: [null, null, null, null], nota: "Da verificare sul testo consolidato e sugli atti successivi: i collegamenti sono in fondo, fra le fonti.",
    righe: chiavi.map((k) => [REGOLE[k].art, REGOLE[k].verificata ? "sì" : "da confermare", REGOLE[k].data, REGOLE[k].testo]) });
  const fontiRegole = (chiavi) => { const u = new Map(); chiavi.forEach((k) => { const r = REGOLE[k]; u.set(r.url, u.has(r.url) ? (u.get(r.url).startsWith("Reg. (UE) 2024/573") ? "Reg. (UE) 2024/573, testo della Gazzetta ufficiale" : u.get(r.url)) : r.art); }); return [...u].map(([a, b]) => [`${b} (verificato il ${VERIFICA})`, a]); };
  const SINO = [["no", "no"], ["si", "sì"]];

  const R_CONTROLLI = ["soglie", "frequenza", "rilevatore", "riparazione", "registro", "miscele", "banca"];
  const rf1 = {
    n: 29, id: "controlli", titolo: "Quanto gas ho e quando controllarlo", clima: false,
    domanda: "Quante tonnellate di CO2 equivalente contiene la macchina, ogni quanto va cercata la perdita e quando scade il prossimo controllo.",
    gruppi: [
      { titolo: "Gas nella macchina", nota: "Gas e chili sono sulla targa. Se hai aggiunto gas per i tubi, somma anche quello.", campi: [S("gas", "Gas", VOCI_ALTRO, "R410A"), ...campiAltro, N("kg", "Gas in ogni circuito [kg]", 21.5, 0.01, 5000, 2), N("circuiti", "Numero di circuiti", 1, 1, 20, 0), C("separati", "I circuiti sono del tutto separati: una perdita non li svuota insieme", false)] },
      { titolo: "Tipo di impianto", nota: "Ermetica vuol dire saldata in fabbrica e con l'etichetta che lo dice. Uno split montato in cantiere di solito non lo è.", campi: [C("ermetica", "Ermetica, con etichetta", false), C("residenziale", "In un edificio residenziale", false), C("rilevatore", "Ha un sistema fisso che avvisa delle perdite", false)] },
      { titolo: "Date", campi: [T("ultimo", "Ultimo controllo (gg/mm/aaaa)", "", { facoltativo: true }), T("oggi", "Data di oggi (gg/mm/aaaa)", OGGI)] },
    ],
    calcola(v) {
      const g = gasDi(v), oggi = leggiData(v.oggi), ult = String(v.ultimo || "").trim() ? leggiData(v.ultimo) : null;
      if (!oggi) return { errore: ERR_DATA("Data di oggi") }; if (String(v.ultimo || "").trim() && !ult) return { errore: ERR_DATA("Ultimo controllo") }; if (ult && ult > oggi) return { errore: "L'ultimo controllo è dopo la data di oggi: correggi una delle due date." };
      const n = Math.round(v.circuiti), totale = v.kg * n, conta = v.separati ? v.kg : totale, o = { ermetica: v.ermetica, residenziale: v.residenziale, rilevatore: v.rilevatore }, r = controlli(g, { ...o, kg: conta }), t = totale * g.gwp / 1000;
      const prossimo = r.mesi && ult ? piuMesi(ult, r.mesi) : null, mancano = prossimo ? giorni(oggi, prossimo) : null, unita = v.separati && n > 1 ? "ogni circuito" : "la macchina";
      const perche = g.ozono ? "regola dell'R22, in kg" : r.kgHfo > 0 && livello(r.kgHfo, 1) > livello(r.tHfc, 5) ? `per i ${fmt(r.kgHfo, 2)} kg di HFO` : `per le ${fmt(r.tHfc, 1)} t di HFC`;
      const sogl = g.ozono ? [["3 kg (6 se ermetica)", 3, "ogni 12 mesi"], ["30 kg", 30, "ogni 6 mesi"], ["300 kg", 300, "ogni 3 mesi"]]
        : [["5 t o 1 kg di HFO", kgSoglia(g, 5, 1), "ogni 12 mesi"], ["10 t o 2 kg di HFO", kgSoglia(g, 10, 2), "controllo anche se ermetica"], ["50 t o 10 kg di HFO", kgSoglia(g, 50, 10), "ogni 6 mesi"], ["500 t o 100 kg di HFO", kgSoglia(g, 500, 100), "ogni 3 mesi, rilevatore obbligatorio"]];
      const avvisi = [];
      if (r.rilevatoreObbligo) avvisi.push({ testo: v.rilevatore ? "Il sistema di rilevamento qui è obbligatorio: fallo controllare almeno ogni 12 mesi." : "Da questa quantità il sistema di rilevamento delle perdite è obbligatorio, e manca.", grave: !v.rilevatore });
      if (mancano !== null && mancano < 0) avvisi.push({ testo: `Il controllo è scaduto da ${fmt(-mancano)} giorni.`, grave: true });
      if (r.mesi && !ult) avvisi.push({ testo: "Manca la data dell'ultimo controllo: cercala nel registro o chiedi all'impresa l'attestato della Banca dati F-gas." });
      if (r.esente) avvisi.push({ testo: "L'esenzione vale solo se la macchina ha l'etichetta che la dichiara ermeticamente sigillata." });
      if (!g.fluorurato && !g.ozono) avvisi.push({ testo: "Questo gas non è fluorurato: qui non ci sono controlli periodici, ma restano le regole di sicurezza e quelle sugli apparecchi in pressione." });
      if (n > 1 && !v.separati) avvisi.push({ testo: "I circuiti sono sommati: è la lettura prudente. Se una perdita non può svuotarli insieme, spunta la casella: ogni circuito conta da solo." });
      if (v.gas !== "altro" && g.hfo > 0 && g.hfc) avvisi.push({ testo: "È una miscela: la parte HFC si conta in tonnellate di CO2, la parte HFO in chili. Vale la più severa." });
      return {
        frase: r.mesi ? `Sono ${fmt(t, 1)} tonnellate di CO2 equivalente: ${unita} va controllat${unita === "la macchina" ? "a" : "o"} ogni ${r.mesi} mesi, ${perche}.${prossimo ? ` Prossima scadenza: ${scriviData(prossimo)}.` : ""}` : `Sono ${fmt(t, dec(t))} tonnellate di CO2 equivalente: per questa regola non serve un controllo periodico delle perdite.`,
        cifre: [{ v: t, dec: 1, u: "t CO2eq", et: "gas contenuto in tutto", nota: `${fmt(totale, 2)} kg con GWP ${fmt(g.gwp, dec(g.gwp))}` }, { v: r.mesi || "no", u: r.mesi ? "mesi" : undefined, et: r.mesi ? "fra un controllo e l'altro" : "controllo periodico" }, { v: prossimo ? scriviData(prossimo) : "—", et: "prossimo controllo entro", nota: mancano === null ? undefined : mancano >= 0 ? `fra ${fmt(mancano)} giorni` : "scaduto" }, { v: r.rilevatoreObbligo ? "sì" : "no", et: "rilevatore obbligatorio" }, ...(g.hfo > 0 ? [{ v: totale * g.hfo, dec: 2, u: "kg", et: "di HFO, che contano a peso" }] : [])],
        avvisi,
        tabelle: [{ titolo: `Da quanti chili di ${g.id} scatta ogni soglia`, testa: ["Soglia", "Gas [kg]", "Che cosa cambia"], dec: [null, 2, null], righe: sogl, nota: `Composizione: ${g.testo}. «Mai» vuol dire che il gas non ci arriva con nessuna quantità.` },
          { titolo: "Che cosa scrivere nel registro", testa: ["Dato", "Nel tuo caso"], dec: [null, null], righe: [["Gas e quantità", `${g.id}, ${fmt(totale, 2)} kg, ${fmt(t, 1)} t CO2eq`], ["Gas aggiunto: quanto e perché", "a ogni intervento"], ["Gas recuperato, riciclato o rigenerato", "con il nome dell'impianto e dell'impresa"], ["Impresa e persona certificata", "con il numero del certificato"], ["Data ed esito di ogni controllo", ult ? `ultimo: ${scriviData(ult)}` : "da cercare"], ["A fine vita", "come è stato recuperato ed eliminato il gas"], ["Per quanto tempo", "almeno 5 anni"]] },
          righeRegole(g.ozono ? ["ozono", "banca"] : R_CONTROLLI)],
      };
    },
    metodo: ["Tonnellate di CO2 equivalente = kg · GWP / 1.000. Per le miscele il GWP è la media dei componenti, pesata sulla massa.", "La parte di HFC si confronta con 5, 50 e 500 tonnellate; la parte di HFO con 1, 10 e 100 chili. Vale la classe più severa.", "Prossimo controllo = ultimo controllo più i mesi della classe. Con un sistema fisso di rilevamento i mesi raddoppiano."],
    limiti: ["Non sostituisce il registro né la Banca dati F-gas.", "Il regolamento non spiega con un esempio come contare le miscele e i circuiti: la pagina segue la lettura dell'agenzia tedesca per l'ambiente.", "Non tratta mezzi di trasporto, quadri elettrici e impianti antincendio."],
    fonti: fontiRegole([...R_CONTROLLI, "gwp", "ozono"]).concat([["Composizione delle miscele: elenco ASHRAE delle sigle", "https://www.ashrae.org/technical-resources/standards-and-guidelines/ashrae-refrigerant-designations"]]),
  };

  // ================================================================== 30. divieti
  const dentro = (kw, f) => !f || (kw > f[0] && kw <= f[1]);
  const regoleDi = (tipo, kw, kg) => DIVIETI.filter((d) => d.t.includes(tipo) && dentro(kw, d.kw) && !(d.kg && kg >= d.kg));
  // m = { tipo, kw, kg, sicurezza, caso }: la regola d colpisce questo gas alla data?
  function colpisce(d, g, m, data) {
    if (data < d.dal || g.ozono || !g.fluorurato || (d.hfc && !g.hfc) || g.gwp < d.g) return false;
    if (m.sicurezza && d.s && (!d.rip || g.gwp < d.rip)) return false;
    return !derogaDi(d, m, data);
  }
  function derogaDi(d, m, data) { const x = DEROGHE[m.caso], f = x && x.fasce.find((y) => y.p.includes(d.p) && dentro(m.kw, y.kw)); return f && data <= f.al ? { atto: x.atto, al: f.al } : null; }
  // macchina nuova: vietata?, regole che la vietano, prima data in cui lo diventa
  function vendibile(g, m, data) {
    const rr = regoleDi(m.tipo, m.kw, m.kg), attive = (d) => rr.filter((r) => colpisce(r, g, m, d)), ora = attive(data);
    if (g.ozono) return { vietata: true, regole: [], prossima: null, deroga: null };
    const passi = [...rr.map((r) => r.dal), ...(DEROGHE[m.caso] ? DEROGHE[m.caso].fasce.map((f) => iso(+f.al.slice(0, 4) + 1, 1, 1)) : [])].filter((d) => d > data).sort(), dopo = ora.length ? null : passi.find((d) => attive(d).length) || null;
    return { vietata: ora.length > 0, regole: ora, prossima: dopo ? { dal: dopo, regole: attive(dopo) } : null, deroga: rr.filter((r) => data >= r.dal && g.fluorurato && g.gwp >= r.g).map((r) => derogaDi(r, m, data)).find(Boolean) || null };
  }
  // ricarica di una macchina esistente: uso = "freddo" (refrigerazione) o "clima"; frigo = è un gruppo frigo
  function ricarica(g, uso, frigo, data) {
    if (g.ozono) return { vergine: false, recuperato: false, art: "ozono" };
    const fr = uso === "freddo", art = fr ? "ricaricaFreddo" : "ricaricaClima"; if (!g.fluorurato) return { vergine: true, recuperato: true, art };
    const alto = g.gwp >= 2500, v1 = alto && data >= (fr ? "2025-01-01" : "2026-01-01"), r1 = alto && data >= (fr ? "2030-01-01" : "2032-01-01"), v2 = fr && !frigo && g.gwp >= 750 && data >= "2032-01-01";
    return { vergine: !(v1 || v2), recuperato: !r1, art };
  }
  const DATE_RICARICA = ["2025-01-01", "2026-01-01", "2030-01-01", "2032-01-01"];
  const testoRicarica = (r) => (r.vergine ? "sì, anche con gas nuovo" : r.recuperato ? "solo con gas rigenerato o riciclato" : "no"), frigorifero = (t) => t === "refr" || t === "refr_auto";
  const letture = (t) => (t === "reversibile" ? ["chiller", "mono"] : [t]), dicituraG = (d) => (d.g ? `GWP da ${fmt(d.g)}` : "tutti i gas fluorurati");

  const R_DIVIETI = ["divieti", "vendita", "deroghe", "ricaricaClima", "ricaricaFreddo"];
  const rf2 = {
    n: 30, id: "divieti", titolo: "Posso ancora comprarlo o ricaricarlo?", clima: false,
    domanda: "Se una macchina nuova con quel gas si può ancora mettere in vendita, se quella che hai si può ricaricare e fino a quando.",
    gruppi: [
      { titolo: "Macchina", campi: [S("tipo", "Tipo", TIPI, "split_aw"), N("kw", "Potenza nominale [kW]", 10, 0.5, 5000, 1), S("gas", "Gas", VOCI_ALTRO, "R32"), ...campiAltro, N("kg", "Gas contenuto [kg]", 2, 0.01, 5000, 2), S("uso", "A che cosa serve il freddo", [["clima", "ambienti e comfort"], ["freddo", "processo o conservazione"]], "clima", { se: (v) => v.tipo === "chiller" })] },
      { titolo: "Date", campi: [T("data", "Data di acquisto (gg/mm/aaaa)", OGGI), N("anni_dopo", "Guarda anche fra quanti anni", 5, 1, 20, 0)] },
      { titolo: "Eccezioni", nota: "Le eccezioni sono poche e vanno dimostrate. La sicurezza del sito serve scritta: progetto, valutazione dei rischi o parere dei vigili del fuoco.", campi: [C("sicurezza", "Le regole di sicurezza del sito impediscono un gas più basso", false), S("caso", "Caso con deroga europea", [["no", "nessuno"], ...Object.entries(DEROGHE).map(([k, x]) => [k, x.et])], "no")] },
    ],
    calcola(v) {
      const data = leggiData(v.data), g = gasDi(v); if (!data) return { errore: ERR_DATA("Data di acquisto") };
      const casi = letture(v.tipo).map((tipo) => { const m = { tipo, kw: v.kw, kg: v.kg, sicurezza: v.sicurezza, caso: v.caso }; return { tipo, m, r: vendibile(g, m, data) }; });
      const uso = frigorifero(v.tipo) || (v.tipo === "chiller" && v.uso === "freddo") ? "freddo" : "clima", frigo = v.tipo === "chiller" || v.tipo === "reversibile", poi = piuMesi(data, 12 * Math.round(v.anni_dopo)), ora = ricarica(g, uso, frigo, data), fra = ricarica(g, uso, frigo, poi);
      const vietate = casi.filter((c) => c.r.vietata), tutte = vietate.length === casi.length, nessuna = !vietate.length, regola = (c) => c.r.regole.map((d) => `allegato IV, punto ${d.p}, dal ${scriviData(d.dal)}`).join("; ");
      const primo = casi.map((c) => c.r.prossima).filter(Boolean).sort((a, b) => (a.dal < b.dal ? -1 : 1))[0], avvisi = [];
      const risposta = tutte ? "no" : nessuna ? "sì" : "dipende", inizio = vietate[0] && vietate[0].r.regole.length ? vietate[0].r.regole.map((d) => d.dal).sort()[0] : null;
      const cambi = DATE_RICARICA.filter((d) => d > data && testoRicarica(ricarica(g, uso, frigo, d)) !== testoRicarica(ora));
      if (!tutte && !nessuna) avvisi.push({ testo: `Una macchina ad acqua che fa caldo e freddo si può leggere come gruppo frigo o come pompa di calore. Come ${NOME_TIPO[vietate[0].tipo].toLowerCase()} è vietata, nell'altro caso no: chiedi al costruttore la classificazione scritta prima di ordinare.`, grave: true });
      if (tutte && inizio) avvisi.push({ testo: data < piuMesi(inizio, 12) ? `Una macchina già messa sul mercato dell'Unione prima del ${scriviData(inizio)} si può ancora fornire e installare. Dal ${scriviData(piuMesi(inizio, 12))} chi la fornisce deve anche dimostrarlo.` : `Resta ammessa solo la macchina che era già sul mercato dell'Unione prima del ${scriviData(inizio)}, e chi la fornisce deve dimostrarlo.` });
      if (nessuna && primo && giorni(data, primo.dal) <= 1826) avvisi.push({ testo: `La regola cambia entro 5 anni: dal ${scriviData(primo.dal)} questa macchina nuova non si potrà più mettere sul mercato. Conta la consegna, non l'ordine.`, grave: true });
      const der = casi.map((c) => c.r.deroga).find(Boolean); if (der) avvisi.push({ testo: `Vale la deroga del regolamento (UE) ${der.atto}, fino al ${scriviData(der.al)}: la macchina deve avere l'etichetta che la cita.` }); else if (v.caso !== "no") avvisi.push({ testo: "La deroga scelta qui non cambia la risposta: controlla tipo, potenza e data." });
      if (v.sicurezza) avvisi.push({ testo: "L'eccezione di sicurezza riguarda il singolo sito e va documentata. Per le macchine autonome il gas deve comunque stare sotto GWP 750." });
      if (v.tipo.startsWith("doppio")) avvisi.push({ testo: "Le macchine fisse a doppio condotto seguono le regole degli split (nota dell'allegato IV). Non è chiaro se valga anche il punto 9 a, sugli split sotto 3 kg." });
      if (v.kw === 50 && ["mono", "reversibile"].includes(v.tipo)) avvisi.push({ testo: "A 50 kW esatti il testo italiano non è chiaro: qui vale la lettura più severa." });
      if (g.ozono) avvisi.push({ testo: "L'R22 danneggia l'ozono: segue un altro regolamento, che ne vieta l'impiego. La macchina può restare accesa finché tiene, ma non si può ricaricare.", grave: true });
      const limite = (tipo, d) => { const x = regoleDi(tipo, v.kw, v.kg).filter((r) => r.dal <= d).map((r) => r.g); return x.length ? Math.min(...x) : null; }, anni = Array.from({ length: 19 }, (_, i) => 2019 + i);
      const gasProva = ["R410A", "R32", "R454B", "R454C", "R455A", "R513A", "R1234ze(E)", "R290", "R744"];
      return {
        frase: `${risposta === "no" ? "Una macchina nuova così non si può più mettere sul mercato" : risposta === "sì" ? "Una macchina nuova così si può ancora mettere sul mercato" : "Per una macchina nuova così la risposta dipende da come è classificata"}${tutte && inizio ? `: il divieto vale dal ${scriviData(inizio)}` : nessuna && primo ? `, fino al ${scriviData(primo.dal)} escluso` : ""}. ${ora.vergine ? "Quella che hai si può ricaricare" : ora.recuperato ? "Quella che hai si ricarica solo con gas rigenerato o riciclato" : "Quella che hai non si può ricaricare"} e può restare accesa.`,
        cifre: [{ v: risposta, et: `macchina nuova il ${scriviData(data)}` }, { v: primo && nessuna ? scriviData(primo.dal) : tutte ? (inizio ? scriviData(inizio) : "già vietata") : "—", et: tutte ? "vietata dal" : "primo divieto in arrivo" }, { v: ora.vergine ? "sì" : ora.recuperato ? "in parte" : "no", et: "ricarica alla stessa data", nota: testoRicarica(ora) }, { v: g.gwp, dec: dec(g.gwp), et: `GWP di ${g.id}`, nota: g.testo }],
        avvisi,
        grafici: [{ titolo: "GWP da cui scatta il divieto, anno per anno", tipo: "linee", x: anni.map(String), serie: [...casi.map((c) => ({ nome: casi.length > 1 ? `limite come ${c.tipo === "chiller" ? "gruppo frigo" : "pompa di calore"}` : "divieto da questo GWP", y: anni.map((a) => limite(c.tipo, iso(a, 1, 1))) })), { nome: g.id, y: anni.map(() => g.gwp), colore: 3, tratto: "5 4" }], assex: "1° gennaio dell'anno", assey: "GWP", nota: "Zero vuol dire che sono vietati tutti i gas fluorurati. Le eccezioni non sono disegnate." }],
        tabelle: [{ titolo: "Le domande, una per una", testa: ["Domanda", "Risposta", "Regola"], dec: [null, null, null], righe: [
          ...casi.map((c) => [`Mettere sul mercato una macchina nuova${casi.length > 1 ? `, come ${NOME_TIPO[c.tipo].toLowerCase()}` : ""}`, c.r.vietata ? "no" : c.r.prossima ? `sì, fino al ${scriviData(c.r.prossima.dal)} escluso` : "sì, nessun divieto in calendario", c.r.vietata ? regola(c) || REGOLE.ozono.art : c.r.prossima ? c.r.prossima.regole.map((d) => `allegato IV, punto ${d.p}`).join("; ") : "allegato IV"]),
          [`Ricaricare la tua il ${scriviData(data)}`, testoRicarica(ora), REGOLE[ora.art].art], [`Ricaricarla fra ${fmt(v.anni_dopo)} anni`, testoRicarica(fra), cambi.length ? `cambia dal ${cambi.slice(0, 2).map(scriviData).join(" e dal ")}` : REGOLE[fra.art].art], ["Cambiare un pezzo", "sì, se non aumentano potenza, quantità di gas o GWP", REGOLE.vendita.art], ["Tenere accesa quella che hai", "sì, nessun divieto d'uso in questi articoli", "restano i controlli delle perdite"]] },
          { titolo: "Calendario dei divieti per questa macchina", testa: ["Dal", "Che cosa è vietato", "Punto dell'allegato IV", "Colpisce il tuo gas", "Eccezione di sicurezza"], dec: [null, null, null, null, null], righe: casi.flatMap((c) => regoleDi(c.tipo, v.kw, v.kg).slice().sort((a, b) => (a.dal < b.dal ? -1 : 1)).map((d) => [scriviData(d.dal), `${dicituraG(d)}${d.kg ? `, sotto ${d.kg} kg di gas` : ""}`, d.p, colpisce(d, g, { ...c.m, sicurezza: false, caso: "no" }, "2100-01-01") ? "sì" : "no", d.s ? (d.rip ? "sì, ma sotto GWP 750" : "sì") : "no"])) },
          { titolo: `Altri gas per una macchina nuova il ${scriviData(data)}`, testa: ["Gas", "GWP", "Ammesso", "Fino a"], dec: [null, 0, null, null], righe: gasProva.map((x) => { const q = gas(x), e = casi.map((c) => vendibile(q, c.m, data)), p = e.map((y) => y.prossima).filter(Boolean).map((y) => y.dal).sort()[0], no = e.filter((y) => y.vietata).length; return [x, q.gwp, no === e.length ? "no" : no ? "dipende" : "sì", no ? "—" : p ? scriviData(p) : "nessuna data"]; }), nota: "Dice solo se il regolamento lo ammette: non se una macchina così esiste o se va bene nel tuo locale." },
          righeRegole(R_DIVIETI)],
      };
    },
    metodo: ["La macchina si confronta con le righe dell'allegato IV per tipo, potenza, quantità di gas e GWP. Una riga vale dalla sua data in poi.", "Il divieto riguarda la prima fornitura nell'Unione di ogni singola macchina: non l'uso di quella che hai.", "Ricarica: conta il GWP del gas, l'impiego e la data. Il gas rigenerato e quello riciclato hanno scadenze diverse da quello nuovo."],
    limiti: ["Non tratta frigoriferi domestici e commerciali, centrali frigorifere dei supermercati, mezzi di trasporto, apparecchi per temperature sotto −50 °C e materiale militare.", "Un gas ammesso può diventare caro o difficile da trovare: la pagina non lo prevede.", "È aperta una proposta europea di modifica del regolamento: ricontrolla prima di firmare un contratto."],
    fonti: [...fontiRegole([...R_DIVIETI, "gwp", "ozono"]), ["Regolamento di esecuzione (UE) 2026/2520, asciugabiancheria industriali", "https://www.certifico.com/component/attachments/download/66511"]],
  };

  // ================================================================== 31. censimento
  const COLONNE = ["sede", "macchina", "tipo", "kw", "gas", "kg", "ermetica", "rilevatore", "ultimo_controllo", "kg_aggiunti", "anno"];
  const piatto = (t) => String(t === undefined || t === null ? "" : t).trim().toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, ""), chiave = (t) => piatto(t).replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "");
  const idGas = (t) => { const k = piatto(t).replace(/[^a-z0-9]/g, ""); return ELENCO.find((x) => x.toLowerCase().replace(/[^a-z0-9]/g, "") === k) || { r1234ze: "R1234ze(E)", propano: "R290", co2: "R744", ammoniaca: "R717", isobutano: "R600a" }[k] || null; };
  function idTipo(t) {
    const k = piatto(t), d = TIPI.find(([a, b]) => a === k || piatto(b) === k); if (d) return d[0];
    return /reversib|caldo e freddo/.test(k) ? "reversibile" : /vrf|vrv|multi/.test(k) ? "multi" : /split/.test(k) ? (/acqua|idron/.test(k) ? "split_aw" : "split_aa") : /chiller|frigo\b|refrigeratore/.test(k) ? "chiller" : /cella|refrigeraz/.test(k) ? "refr" : /monoblocco|pompa|roof|autonom/.test(k) ? "mono" : null;
  }
  const numCsv = (t) => { let s = String(t || "").replace(/\s/g, ""); if (!s) return null; if (s.includes(",")) s = s.replace(/\./g, "").replace(",", "."); const x = Number(s); return fin(x) ? x : NaN; };
  function celle(riga, sep) { const o = []; let c = "", q = false; for (let i = 0; i < riga.length; i++) { const x = riga[i]; if (q) { if (x === '"') { if (riga[i + 1] === '"') { c += x; i++; } else q = false; } else c += x; } else if (x === '"') q = true; else if (x === sep) { o.push(c); c = ""; } else c += x; } o.push(c); return o.map((x) => x.trim()); }
  function leggiCsv(testo, massimo = 5000) {
    const righe = String(testo).replace(/^\ufeff/, "").split(/\r\n|\n|\r/), scarti = [], out = []; let sep = null, pos = null, prima = 0;
    for (let i = 0; i < righe.length && !pos; i++) for (const s of [";", "\t", ","]) { const t = celle(righe[i], s).map(chiave); if (t.includes("gas") && t.includes("kg")) { sep = s; prima = i + 1; pos = Object.fromEntries(COLONNE.map((c) => [c, t.indexOf(c)])); break; } }
    if (!pos) throw new Error(`non trovo la riga dei titoli. Servono almeno le colonne gas e kg; il modello è: ${COLONNE.join(";")}`);
    for (let i = prima; i < righe.length; i++) {
      if (!righe[i].trim()) continue; const c = celle(righe[i], sep), di = (k) => (pos[k] >= 0 && c[pos[k]] !== undefined ? c[pos[k]] : ""); if (!di("gas") && !di("kg")) continue;
      const g = idGas(di("gas")), kg = numCsv(di("kg")), kw = numCsv(di("kw")), agg = numCsv(di("kg_aggiunti")), anno = numCsv(di("anno")), tipo = di("tipo") ? idTipo(di("tipo")) : "mono", ult = di("ultimo_controllo"), si = (k) => (/^(si|s|1|x|vero|true|yes)$/.test(piatto(di(k))) ? "si" : "no");
      const e = !g ? `gas «${di("gas").slice(0, 20)}» non riconosciuto` : !(kg > 0 && kg <= 5000) ? "kg non validi" : Number.isNaN(kw) || (kw !== null && !(kw > 0 && kw <= 20000)) ? "kw non validi" : Number.isNaN(agg) || agg < 0 ? "kg aggiunti non validi" : Number.isNaN(anno) || (anno !== null && !(anno >= 1950 && anno <= 2100)) ? "anno non valido" : !tipo ? `tipo «${di("tipo").slice(0, 20)}» non riconosciuto` : ult && !leggiData(ult) ? "data non valida" : null;
      if (e) { scarti.push({ riga: i + 1, perche: e }); continue; } if (out.length >= massimo) { scarti.push({ riga: i + 1, perche: `oltre le ${massimo} macchine` }); break; }
      out.push({ sede: di("sede").slice(0, 80), macchina: di("macchina").slice(0, 80), tipo, kw, gas: g, kg, ermetica: si("ermetica"), rilevatore: si("rilevatore"), ultimo: ult, agg, anno });
    }
    if (!out.length) throw new Error(`nessuna macchina leggibile${scarti.length ? ` (riga ${scarti[0].riga}: ${scarti[0].perche})` : ""}`);
    return { righe: out, scarti, esito: `${out.length} macchine lette${scarti.length ? `, ${scarti.length} righe saltate` : ""}` };
  }
  async function leggiFile(file) {
    if (file.size > 5e6) throw new Error("il file supera 5 MB"); const b = await file.arrayBuffer(); let t; try { t = new TextDecoder("utf-8", { fatal: true }).decode(b); } catch { t = new TextDecoder("windows-1252").decode(b); } return leggiCsv(t);
  }
  // p = { oggi (aaaa-mm-gg), vita [anni], pEta, pPerdita, pGas }: punti = età/vita · pEta + perdita %/10 · pPerdita + pGas se il gas nuovo non si può più usare
  function censisci(righe, p) {
    return righe.map((r, i) => {
      const g = gas(r.gas), c = controlli(g, { kg: r.kg, ermetica: r.ermetica === "si", rilevatore: r.rilevatore === "si" }), ult = leggiData(r.ultimo), prossimo = c.mesi && ult ? piuMesi(ult, c.mesi) : null, mancano = prossimo ? giorni(p.oggi, prossimo) : null;
      const eta = fin(r.anno) ? Math.max(0, +p.oggi.slice(0, 4) - r.anno) : null, perdita = fin(r.agg) ? 100 * r.agg / r.kg : null, ric = ricarica(g, frigorifero(r.tipo) ? "freddo" : "clima", r.tipo === "chiller" || r.tipo === "reversibile", p.oggi);
      const vietata = fin(r.kw) ? letture(r.tipo).map((t) => vendibile(g, { tipo: t, kw: r.kw, kg: r.kg, caso: "no" }, p.oggi).vietata) : null;
      return { i, r, g, ...c, ultimo: ult, prossimo, mancano, eta, perdita, tPerse: fin(r.agg) ? r.agg * g.gwp / 1000 : 0, ric, vietata: vietata === null ? "—" : vietata.every(Boolean) ? "no" : vietata.some(Boolean) ? "dipende" : "sì",
        stato: !c.mesi ? "nessun controllo" : !ult ? "manca la data" : mancano < 0 ? "scaduto" : mancano <= 60 ? "entro 60 giorni" : "in regola", manca: c.rilevatoreObbligo && r.rilevatore !== "si", punti: (eta === null ? 0 : eta / p.vita * p.pEta) + (perdita === null ? 0 : perdita / 10 * p.pPerdita) + (ric.vergine ? 0 : p.pGas) };
    });
  }
  const rf3 = {
    n: 31, id: "censimento", titolo: "Censimento delle macchine di un ente", clima: false,
    domanda: "Di tutte le macchine che hai: quali controlli sono scaduti, quanto gas c'è e quali conviene sostituire per prime.",
    gruppi: [
      { titolo: "Le macchine", nota: "I nomi restano nel browser e non entrano nel collegamento da condividere. Il PDF lo prepara il server: i nomi ci vanno solo se metti la spunta accanto al bottone.",
        campi: [R("macchine", "Elenco", [{ k: "sede", et: "Sede", tipo: "testo" }, { k: "macchina", et: "Macchina", tipo: "testo" }, { k: "tipo", et: "Tipo", tipo: "scelta", voci: TIPI }, { k: "kw", et: "kW", tipo: "num", min: 0.1, max: 20000, dec: 1, facoltativo: true }, { k: "gas", et: "Gas", tipo: "scelta", voci: VOCI }, { k: "kg", et: "Gas [kg]", tipo: "num", min: 0.01, max: 5000, dec: 2 }, { k: "ermetica", et: "Ermetica", tipo: "scelta", voci: SINO }, { k: "rilevatore", et: "Rilevatore", tipo: "scelta", voci: SINO }, { k: "ultimo", et: "Ultimo controllo", tipo: "testo" }, { k: "agg", et: "Gas aggiunto in 12 mesi [kg]", tipo: "num", min: 0, max: 5000, dec: 2, facoltativo: true }, { k: "anno", et: "Anno", tipo: "num", min: 1950, max: 2100, dec: 0, facoltativo: true }],
          [["Sede A", "Gruppo frigo 1", "chiller", 350, "R134a", 95, "no", "no", "15/03/2026", 6, 2009], ["Sede A", "VRF secondo piano", "multi", 45, "R410A", 21.5, "no", "no", "10/06/2026", 0, 2018], ["Sede B", "Cella farmaci", "refr", 8, "R404A", 14, "no", "no", "20/11/2025", 2, 2011], ["Sede B", "Gruppo frigo 2", "chiller", 1200, "R1234ze(E)", 690, "no", "si", "01/10/2026", 0, 2024], ["Sede C", "Split sala server", "split_aa", 7, "R32", 1.6, "no", "no", "", 0, 2022]], { max: 60, personale: true, aiuto: "Cinque macchine inventate: scrivi le tue. Date come 31/12/2026. Se i circuiti di una macchina sono del tutto separati, usa una riga per circuito." }),
          F("file", "Oppure un file CSV (se c'è, vale al posto dell'elenco)", leggiFile, { accetta: ".csv,.txt" })] },
      { titolo: "Formato del file", nota: `Prima riga con i titoli: ${COLONNE.join("; ")}. Obbligatorie solo gas e kg. Separatore punto e virgola, numeri con la virgola, date come 31/12/2026, sì o no per ermetica e rilevatore. Per avere un modello da riempire usa il bottone «Dati di dettaglio (CSV)» in fondo ai risultati: si può ricaricare così com'è.`, campi: [T("oggi", "Data di oggi (gg/mm/aaaa)", OGGI)] },
      { titolo: "Come si dà la priorità", nota: "Punti = età diviso durata attesa, per il suo peso; più perdita annua diviso 10 %, per il suo peso; più il peso del gas che non si può più ricaricare nuovo. Durata e pesi sono ipotesi: cambiali.", campi: [N("vita", "Durata attesa di una macchina [anni]", 15, 5, 40, 0), N("p_eta", "Peso dell'età", 1, 0, 10, 1), N("p_perdita", "Peso delle perdite", 1, 0, 10, 1), N("p_gas", "Peso del gas vietato", 1, 0, 10, 1)] },
    ],
    calcola(v) {
      const oggi = leggiData(v.oggi), file = v.file && v.file.righe, righe = file || v.macchine; if (!oggi) return { errore: ERR_DATA("Data di oggi") }; if (!righe.length) return { errore: "Aggiungi almeno una macchina o scegli un file." };
      const storte = righe.map((r, i) => [i, r]).filter(([, r]) => String(r.ultimo || "").trim() && !leggiData(r.ultimo)); if (storte.length) return { errore: storte.slice(0, 5).map(([i]) => ERR_DATA(`Riga ${i + 1}, ultimo controllo`)) };
      const c = censisci(righe, { oggi, vita: v.vita, pEta: v.p_eta, pPerdita: v.p_perdita, pGas: v.p_gas }), t = somma(c.map((x) => x.t)), perse = somma(c.map((x) => x.tPerse)), conta = (s) => c.filter((x) => x.stato === s).length, nome = (x) => [x.r.sede || "—", x.r.macchina || `riga ${x.i + 1}`];
      const soggette = c.filter((x) => x.mesi), ordine = { scaduto: 0, "manca la data": 1, "entro 60 giorni": 2, "in regola": 3 }, scad = soggette.slice().sort((a, b) => ordine[a.stato] - ordine[b.stato] || (a.prossimo || "").localeCompare(b.prossimo || "")), prime = c.filter((x) => x.punti > 0).sort((a, b) => b.punti - a.punti);
      const perGas = [...new Set(c.map((x) => x.g.id))].map((id) => { const q = c.filter((x) => x.g.id === id); return [id, q[0].g.gwp, q.length, somma(q.map((x) => x.r.kg)), somma(q.map((x) => x.t)), somma(q.map((x) => x.r.agg || 0)), somma(q.map((x) => x.tPerse))]; }).sort((a, b) => b[4] - a[4]);
      const sc = conta("scaduto"), md = conta("manca la data"), en = conta("entro 60 giorni"), senzaRil = c.filter((x) => x.manca), bloccate = c.filter((x) => !x.ric.vergine), MAX = 200, avvisi = [];
      if (sc) avvisi.push({ testo: `Controlli scaduti: ${fmt(sc)}. Sono in testa alla prima tabella.`, grave: true }); if (senzaRil.length) avvisi.push({ testo: `Manca il sistema di rilevamento obbligatorio su ${fmt(senzaRil.length)} macchine: ${senzaRil.slice(0, 5).map((x) => nome(x).join(", ")).join("; ")}.`, grave: true });
      if (md) avvisi.push({ testo: `Senza data dell'ultimo controllo: ${fmt(md)}.` }); if (bloccate.length) avvisi.push({ testo: `Con un gas che non si può più ricaricare nuovo: ${fmt(bloccate.length)}. In caso di perdita serve gas rigenerato o riciclato, oppure la macchina si ferma.` });
      if (file && v.file.scarti.length) avvisi.push({ testo: `Righe del file saltate: ${v.file.scarti.slice(0, 5).map((x) => `${x.riga} (${x.perche})`).join("; ")}${v.file.scarti.length > 5 ? "; altre ancora" : ""}.`, grave: true });
      avvisi.push({ testo: `Regole: Reg. (UE) 2024/573, art. 5, 6 e 13 e allegato IV, verificate il ${VERIFICA}; da verificare sul testo consolidato. Non sostituisce il registro né la Banca dati F-gas.` });
      return {
        frase: `${fmt(c.length)} macchine, ${fmt(somma(c.map((x) => x.r.kg)), 1)} kg di gas pari a ${fmt(t, 1)} tonnellate di CO2 equivalente. ${sc ? `Controlli scaduti: ${fmt(sc)}.` : "Nessun controllo scaduto fra quelli con la data."}${prime.length ? ` Da guardare per prima: ${nome(prime[0]).reverse().join(", ")}.` : ""}`,
        cifre: [{ v: c.length, et: "macchine", nota: `${fmt(soggette.length)} soggette al controllo` }, { v: sc, et: "controlli scaduti" }, { v: en, et: "in scadenza entro 60 giorni" }, { v: t, dec: 1, u: "t CO2eq", et: "di gas installato" }, { v: perse, dec: 1, u: "t CO2eq", et: "perse in 12 mesi", nota: "dal gas aggiunto" }],
        avvisi,
        grafici: [{ titolo: "Gas installato", tipo: "barre", x: perGas.slice(0, 10).map((x) => x[0]), serie: [{ nome: "t CO2eq", y: perGas.slice(0, 10).map((x) => x[4]) }], assey: "t CO2eq" }],
        tabelle: [{ titolo: "Scadenze dei controlli", testa: ["Sede", "Macchina", "Gas", "kg", "t CO2eq", "Ogni [mesi]", "Ultimo", "Prossimo", "Stato"], dec: [null, null, null, 1, 1, 0, null, null, null], righe: scad.slice(0, MAX).map((x) => [...nome(x), x.g.id, x.r.kg, x.t, x.mesi, scriviData(x.ultimo), scriviData(x.prossimo), x.stato]), nota: scad.length > MAX ? `Prime ${MAX} righe: le altre sono nel CSV di dettaglio.` : scad.length ? undefined : "Nessuna macchina arriva alla soglia dei controlli." },
          { titolo: "Riepilogo per gas", testa: ["Gas", "GWP", "Macchine", "kg", "t CO2eq", "kg aggiunti", "t CO2eq perse"], dec: [null, 0, 0, 1, 1, 1, 1], righe: perGas },
          { titolo: "Da valutare per prime", testa: ["Sede", "Macchina", "Punti", "Età [anni]", "Perdita annua [%]", "Ricarica", "Una uguale si vende ancora"], dec: [null, null, 2, 0, 1, null, null], righe: prime.slice(0, 50).map((x) => [...nome(x), x.punti, x.eta, x.perdita, testoRicarica(x.ric), x.vietata]), nota: "I punti mettono in fila le macchine: non sono una diagnosi." }],
        personali: [...new Set(c.flatMap((x) => [x.r.sede, x.r.macchina]))].filter(Boolean),
        dati: { nome: "macchine", testa: [...COLONNE, "gwp", "t_co2eq", "mesi_controllo", "prossimo_controllo", "stato", "punti"], righe: c.map((x) => [x.r.sede, x.r.macchina, x.r.tipo, x.r.kw, x.r.gas, x.r.kg, x.r.ermetica, x.r.rilevatore, x.r.ultimo || "", x.r.agg, x.r.anno, x.g.gwp, x.t, x.mesi, x.prossimo ? scriviData(x.prossimo) : "", x.stato, x.punti]) },
      };
    },
    metodo: ["Ogni riga segue le regole dei calcoli «Quanto gas ho» e «Posso ancora comprarlo».", "Perdita annua = gas aggiunto negli ultimi 12 mesi diviso gas contenuto. Tonnellate perse = gas aggiunto · GWP / 1.000.", "I gruppi frigo sono trattati come condizionamento, le celle come refrigerazione."],
    limiti: ["Il gas aggiunto è una stima della perdita: se l'impianto è rimasto scarico, la perdita vera è più alta.", "Le esenzioni degli edifici residenziali e le eccezioni ai divieti qui non sono applicate.", "L'elenco a mano arriva a 60 macchine, il file a 5.000."],
    fonti: fontiRegole(["soglie", "frequenza", "rilevatore", "ricaricaClima", "divieti", "ozono"]),
  };

  // ================================================================== 32. gas e volume del locale
  // o = { kg, area, altezza, lfl [kg/m³ o null], limite [kg/m³ o null], quota [0–1] }; m = g/mol. Tutta la carica esce e si mescola, senza ricambio d'aria
  function locale(o, m) {
    const V = o.area * o.altezza, c = o.kg / V, rho = m / VMOLARE, lim = [o.lfl ? o.lfl * o.quota : Infinity, o.limite || Infinity], soglia = Math.min(...lim), frazione = c / rho / (1 + c / rho);
    return { V, c, rho, vol: 100 * frazione, ossigeno: 20.9 * (1 - frazione), quotaLfl: o.lfl ? c / o.lfl : null, nubePura: o.kg / rho / o.area, nubeLfl: o.lfl && m > 29 ? o.kg / o.lfl / o.area : null, soglia, volumeMin: fin(soglia) ? o.kg / soglia : null, areaMin: fin(soglia) ? o.kg / soglia / o.altezza : null, kgMax: fin(soglia) ? soglia * V : null, circuiti: fin(soglia) ? Math.ceil(tieni(o.kg / (soglia * V))) : null };
  }
  const FONTE_LFL = ["Limiti di infiammabilità dei gas puri: tabella ESCO Institute, pubblicata da ACHR News", "https://www.achrnews.com/articles/146639-a2l-terms-you-should-know"];
  const DA_SCHEDA = "Limite di infiammabilità [kg/m³], se hai la scheda di sicurezza";
  const rf4 = {
    n: 32, id: "locale", titolo: "Gas e volume del locale", clima: false,
    domanda: "Se tutto il gas uscisse in una stanza, quanto ce ne sarebbe nell'aria e quanto grande dovrebbe essere il locale.",
    gruppi: [
      { titolo: "Gas", campi: [S("gas", "Gas", VOCI.filter(([x]) => x !== "R22"), "R32"), N("kg", "Gas del circuito [kg]", 2.5, 0.01, 2000, 2), N("lfl", DA_SCHEDA, null, 0.001, 2, 3, { facoltativo: true, aiuto: "Vuoto: valore della pagina, se c'è." })] },
      { titolo: "Locale più piccolo servito", campi: [N("area", "Superficie [m²]", 20, 1, 20000, 1), N("altezza", "Altezza [m]", 2.7, 1.5, 30, 2)] },
      { titolo: "Limite da rispettare", nota: "La quota la scegli tu: 20 % è solo un esempio di margine. Se il manuale dà un limite in kg/m³, scrivilo: vale il più severo dei due.", campi: [N("margine", "Quota del limite di infiammabilità [%]", 20, 1, 100, 0), N("limite", "Limite scritto nel manuale [kg/m³]", null, 0.001, 5, 3, { facoltativo: true })] },
    ],
    calcola(v) {
      const g = gas(v.gas), lfl = v.lfl || (g.infiammabile ? lflKg(g) : null), r = locale({ kg: v.kg, area: v.area, altezza: v.altezza, lfl, limite: v.limite, quota: v.margine / 100 }, g.m), avvisi = [{ testo: "È una prima verifica di sola fisica. La verifica di norma la fa il progettista, con le norme EN 378 ed EN 60335-2-40 in vigore e il manuale della macchina: può dare limiti più severi o ammettere più gas con le sicurezze a bordo." }];
      const ok = r.kgMax !== null && v.kg <= r.kgMax + 1e-9;
      if (r.quotaLfl >= 1) avvisi.unshift({ testo: "Il gas mescolato nella stanza supera il limite di infiammabilità: può bruciare ovunque nel locale.", grave: true }); else if (r.kgMax !== null && !ok) avvisi.unshift({ testo: `Il limite scelto è superato: in questo locale ci stanno al più ${fmt(r.kgMax, 2)} kg.`, grave: true });
      if (r.nubeLfl !== null) avvisi.push({ testo: "Il limite di infiammabilità è il punto in cui il gas può bruciare, non un valore di sicurezza. Vicino alla perdita la concentrazione è sempre più alta della media." });
      if (g.infiammabile && !lfl) avvisi.push({ testo: "Per questo gas la pagina non ha il limite di infiammabilità: scrivilo dalla scheda di sicurezza, altrimenti il confronto manca.", grave: true });
      if (!g.infiammabile) avvisi.push({ testo: "Questo gas non è classificato infiammabile, ma in un locale chiuso toglie ossigeno. Scrivi il limite del manuale per il confronto." });
      if (r.ossigeno < 19.5) avvisi.push({ testo: `L'ossigeno scenderebbe al ${fmt(r.ossigeno, 1)} %: pericolo per chi è nel locale.`, grave: true });
      if (v.gas === "R717") avvisi.push({ testo: "L'ammoniaca è tossica molto prima di bruciare: qui il limite di infiammabilità non basta, serve quello di tossicità.", grave: true }); if (v.gas === "R744") avvisi.push({ testo: "La CO2 fa male già a poche unità per cento, prima che manchi l'ossigeno: usa il limite del manuale.", grave: true });
      const x = Array.from({ length: 40 }, (_, i) => v.area * (0.25 + i * 0.1)), serie = [{ nome: "gas nell'aria", y: x.map((a) => v.kg / (a * v.altezza)) }]; if (lfl) serie.push({ nome: "può bruciare", y: x.map(() => lfl), colore: 3, tratto: "5 4" }); if (fin(r.soglia)) serie.push({ nome: "limite scelto", y: x.map(() => r.soglia), colore: 2, tratto: "5 4" });
      return {
        frase: `Se escono tutti i ${fmt(v.kg, 2)} kg, nell'aria ci sono ${fmt(r.c, 3)} kg/m³ di ${g.id}${r.quotaLfl !== null ? `, il ${fmt(100 * r.quotaLfl)} % del limite a cui può bruciare` : ""}.${r.kgMax === null ? "" : ok ? " Il limite scelto è rispettato." : ` Per restare nel limite scelto servono ${fmt(r.areaMin, 1)} m² di locale.`}`,
        cifre: [{ v: r.c, dec: 3, u: "kg/m³", et: "gas nell'aria, ben mescolato", nota: `${fmt(r.vol, 1)} % in volume` }, ...(r.areaMin === null ? [] : [{ v: r.areaMin, dec: 1, u: "m²", et: "superficie per stare nel limite", nota: `${fmt(r.volumeMin, 1)} m³ di volume` }, { v: r.kgMax, dec: 2, u: "kg", et: "gas massimo in questo locale" }, { v: r.circuiti, et: "circuiti separati in cui dividerlo" }]), ...(r.nubeLfl === null ? [] : [{ v: Math.min(r.nubeLfl, v.altezza), dec: 2, u: "m", et: "altezza della nube che può bruciare", nota: r.nubeLfl > v.altezza ? "tutto il locale" : "se il gas resta in basso" }]), { v: r.ossigeno, dec: 1, u: "%", et: "ossigeno che resta", nota: "normale: 20,9 %" }],
        avvisi, grafici: [{ titolo: "Concentrazione e superficie del locale", tipo: "linee", x, serie, assex: "superficie [m²]", assey: "kg/m³" }],
        tabelle: [{ titolo: "I limiti a confronto", testa: ["Limite", "kg/m³", "Gas che ci sta [kg]", "Superficie minima [m²]"], dec: [null, 3, 2, 1], righe: [...(lfl ? [["Limite di infiammabilità", lfl, lfl * r.V, v.kg / lfl / v.altezza], [`${fmt(v.margine)} % del limite di infiammabilità`, lfl * v.margine / 100, lfl * v.margine / 100 * r.V, v.kg / (lfl * v.margine / 100) / v.altezza]] : []), ...(v.limite ? [["Limite scritto dal manuale", v.limite, v.limite * r.V, v.kg / v.limite / v.altezza]] : []), ["Il tuo caso", r.c, v.kg, v.area]], nota: lfl && !v.lfl ? (g.testo === "gas puro" ? `Limite di ${g.id}: ${fmt(g.lflVol, 1)} % in volume.` : `Limite di ${g.id} stimato dai componenti: ${fmt(g.lflVol, 1)} % in volume. Usa quello della scheda di sicurezza.`) : undefined }],
      };
    },
    metodo: ["Concentrazione = kg di gas diviso volume del locale, come se si mescolasse tutto e l'aria non si ricambiasse. Percentuale in volume: dalla densità del gas a 25 °C, massa molare diviso 24,465 litri per mole.", "Altezza della nube = kg / (limite di infiammabilità · superficie): lo strato che si forma se il gas, più pesante dell'aria, resta sul pavimento.", "Volume minimo = kg / limite scelto. Superficie minima = volume minimo diviso altezza.", "Per le miscele senza un dato proprio il limite di infiammabilità viene dai componenti con la regola di Le Chatelier."],
    limiti: ["Non applica le formule delle norme: quelle tengono conto dell'altezza dell'unità, delle aperture e delle sicurezze a bordo.", "La quota del 20 % è un esempio, non un limite di legge.", "L'ammoniaca è più leggera dell'aria: per lei la nube in basso non vale."],
    fonti: [["Legge dei gas perfetti e bilancio di massa", null], FONTE_LFL],
  };

  // ================================================================== 33. sala macchine
  // V dC/dt = m/τ − Q·C durante la fuga, poi C scende da solo. kg, V [m³], minuti di fuga, Q [m³/h]
  const piccoFuga = (kg, V, minuti, q) => { const h = minuti / 60, a = q * h / V; return a < 1e-9 ? kg / V : kg / V * (1 - Math.exp(-a)) / a; };
  const concFuga = (kg, V, minuti, q, min) => { const h = minuti / 60, k = q / V, t = min / 60; return t <= h ? (k * h < 1e-9 ? kg / V * t / h : kg / (V * h * k) * (1 - Math.exp(-k * t))) : piccoFuga(kg, V, minuti, q) * Math.exp(-k * (t - h)); };
  function portataFuga(kg, V, minuti, lim) { if (kg / V <= lim) return 0; let a = 0, b = kg / (minuti / 60) / lim; for (let i = 0; i < 60; i++) { const m = (a + b) / 2; if (piccoFuga(kg, V, minuti, m) > lim) a = m; else b = m; } return b; }
  const rientro = (kg, V, minuti, q, lim) => { const c = piccoFuga(kg, V, minuti, q); return c <= lim ? 0 : q > 0 ? 60 * Math.log(c / lim) * V / q : Infinity; };   // minuti dopo la fine della fuga
  const rf5 = {
    n: 33, id: "sala", titolo: "Sala macchine: aria da estrarre", clima: false,
    domanda: "Quanta aria deve estrarre la sala perché una fuga di gas resti sotto una concentrazione data, e in quanto tempo si torna sotto.",
    gruppi: [
      { titolo: "Gas", campi: [S("gas", "Gas", VOCI.filter(([x]) => x !== "R22"), "R1234ze(E)"), N("kg", "Gas in ogni circuito [kg]", 115, 0.1, 5000, 1), N("circuiti", "Numero di circuiti nella sala", 6, 1, 50, 0), N("minuti", "Durata della fuga [min]", 10, 0.5, 600, 1, { aiuto: "Ipotesi: più è breve, più aria serve." })] },
      { titolo: "Sala", campi: [N("area", "Superficie [m²]", 190, 2, 20000, 0), N("altezza", "Altezza [m]", 7, 2, 30, 1), N("portata", "Estrazione di emergenza [m³/h]", 20000, 0, 2000000, 0)] },
      { titolo: "Concentrazioni", nota: "Esempi: prendi il limite di infiammabilità dalla scheda di sicurezza del gas e la concentrazione da non superare dal progetto.", campi: [N("limite", "Concentrazione da non superare [kg/m³]", 0.06, 0.0005, 5, 4), N("lfl", "Limite di infiammabilità [kg/m³]", 0.303, 0.005, 2, 3, { facoltativo: true })] },
    ],
    calcola(v) {
      const g = gas(v.gas), lfl = g.infiammabile ? v.lfl : null, V = v.area * v.altezza, n = Math.round(v.circuiti), casi = [{ nome: "un circuito", kg: v.kg }, ...(n > 1 ? [{ nome: `tutti e ${n}`, kg: v.kg * n }] : [])].map((c) => ({ ...c, ferma: c.kg / V, picco: piccoFuga(c.kg, V, v.minuti, v.portata), serve: portataFuga(c.kg, V, v.minuti, v.limite), dopo: rientro(c.kg, V, v.minuti, v.portata, v.limite), strato: lfl && g.m > 29 ? c.kg / lfl / v.area : null }));
      const u = casi[0], avvisi = [], fine = Math.max(v.minuti * 2, Math.min(600, v.minuti + (fin(u.dopo) ? u.dopo : v.minuti) * 1.5 + 5)), x = Array.from({ length: 121 }, (_, i) => fine * i / 120);
      const noto = lflKg(g); if (lfl && noto && Math.abs(lfl / noto - 1) > 0.15) avvisi.push({ testo: `Il limite di infiammabilità scritto non sembra quello di ${g.id}: la pagina conosce circa ${fmt(noto, 3)} kg/m³. Controlla la scheda di sicurezza.`, grave: true });
      if (!g.infiammabile) avvisi.push({ testo: "Questo gas non è classificato infiammabile: il limite di infiammabilità scritto non si usa." });
      if (lfl && v.limite >= lfl) avvisi.push({ testo: "La concentrazione da non superare è pari o sopra il limite di infiammabilità: il gas potrebbe già bruciare. Scegline una più bassa.", grave: true });
      if (u.picco > v.limite) avvisi.push({ testo: `Con ${fmt(v.portata)} m³/h la fuga di un solo circuito supera il limite scelto.`, grave: true });
      casi.forEach((c) => { if (lfl && c.ferma >= lfl) avvisi.push({ testo: `Con l'estrazione ferma, la fuga di ${c.nome} porta la sala sopra il limite di infiammabilità anche a gas ben mescolato.`, grave: true }); });
      if (!v.portata) avvisi.push({ testo: "Senza estrazione il gas resta nella sala finché qualcuno non la apre.", grave: true });
      const ctl = controlli(g, { kg: v.kg * n }); if (ctl.rilevatoreObbligo) avvisi.push({ testo: "Con questa quantità di gas, se i circuiti contano insieme, il sistema di rilevamento delle perdite è obbligatorio (Reg. (UE) 2024/573, art. 6; da verificare sul testo consolidato)." });
      avvisi.push({ testo: "Da portare al progettista: griglie di estrazione in basso se il gas pesa più dell'aria, scarichi e pozzetti chiusi, comando dell'estrazione fuori dalla sala, avvio dal rilevatore. I requisiti della sala li danno la norma EN 378 e i vigili del fuoco." });
      return {
        frase: `Per tenere la fuga di un circuito sotto ${fmt(v.limite, 3)} kg/m³ ${u.serve > 0 ? `servono ${fmt(u.serve)} m³/h, cioè ${fmt(u.serve / V, 1)} ricambi l'ora` : "basta il volume della sala"}. Con l'estrazione che hai scritto si arriva a ${fmt(u.picco, 3)} kg/m³.`,
        cifre: [{ v: u.serve, u: "m³/h", et: "estrazione per un circuito", nota: `${fmt(u.serve / V, 1)} ricambi l'ora` }, { v: u.picco, dec: 3, u: "kg/m³", et: "picco con la tua estrazione", nota: lfl ? `${fmt(100 * u.picco / lfl)} % del limite di infiammabilità` : undefined }, { v: u.dopo, u: "min", et: "per tornare sotto, finita la fuga" }, { v: u.ferma, dec: 3, u: "kg/m³", et: "con l'estrazione ferma" }, ...(u.strato === null ? [] : [{ v: Math.min(u.strato, v.altezza), dec: 2, u: "m", et: "strato che può bruciare, gas in basso" }])],
        avvisi, grafici: [{ titolo: "Concentrazione nella sala durante e dopo la fuga", tipo: "linee", x, serie: [...casi.map((c) => ({ nome: c.nome, y: x.map((m) => concFuga(c.kg, V, v.minuti, v.portata, m)) })), { nome: "da non superare", y: x.map(() => v.limite), colore: 3, tratto: "5 4" }], assex: "minuti dall'inizio della fuga", assey: "kg/m³" }],
        tabelle: [{ titolo: "Un circuito o tutti insieme", testa: ["Fuga di", "Gas [kg]", "Sala ferma [kg/m³]", "Picco con la tua estrazione [kg/m³]", "Estrazione che serve [m³/h]", "Ricambi l'ora", "Minuti per tornare sotto", "Strato che può bruciare [m]"], dec: [null, 0, 3, 3, 0, 1, 0, 2], righe: casi.map((c) => [c.nome, c.kg, c.ferma, c.picco, c.serve, c.serve / V, c.dopo, c.strato === null ? null : Math.min(c.strato, v.altezza)]), nota: `Volume della sala: ${fmt(V)} m³. La tua estrazione vale ${fmt(v.portata / V, 1)} ricambi l'ora.` }],
      };
    },
    metodo: ["Bilancio di massa della sala: volume · variazione della concentrazione = gas che entra meno portata · concentrazione. Il gas esce a ritmo costante per la durata indicata.", "Picco = (kg / volume) · (1 − e^(−a)) / a, con a = ricambi l'ora · durata in ore. La portata che serve si cerca per tentativi fino a stare nel limite.", "Finita la fuga la concentrazione scende come e^(−ricambi l'ora · tempo).", "Strato che può bruciare = kg / (limite di infiammabilità · superficie)."],
    limiti: ["Il gas è considerato ben mescolato: vicino alla perdita e sul pavimento la concentrazione è più alta.", "L'estrazione parte insieme alla fuga: il ritardo del rilevatore non è contato.", "Non è il dimensionamento di norma della ventilazione di emergenza."],
    fonti: [["Bilancio di massa di un volume ben mescolato", null], ["Reg. (UE) 2024/573, art. 6", UE573]],
  };

  // ================================================================== 34. effetto serra totale
  // o = { kg, perdita [%/anno], recupero [%], kwh [anno], anni, fe [kg CO2/kWh] } → tonnellate di CO2 equivalente
  function serra(gwp, o) { const fughe = gwp * o.kg * o.perdita / 100 * o.anni / 1000, fine = gwp * o.kg * (1 - o.recupero / 100) / 1000, elettrica = o.anni * o.kwh * o.fe / 1000; return { fughe, fine, elettrica, totale: fughe + fine + elettrica }; }
  const campiMacchina = (s, g, kg, kwh) => [S(`gas_${s}`, "Gas", VOCI.filter(([x]) => x !== "R22"), g), N(`kg_${s}`, "Gas contenuto [kg]", kg, 0.01, 5000, 2), N(`perdita_${s}`, "Perdita [% l'anno]", 2, 0, 100, 1), N(`rec_${s}`, "Gas recuperato a fine vita [%]", 80, 0, 100, 0), N(`kwh_${s}`, "Elettricità [kWh/anno]", kwh, 0, 1e9, 0)];
  const rf6 = {
    n: 34, id: "serra", titolo: "Effetto serra: fughe ed elettricità", clima: false,
    domanda: "Quanto pesano sul clima le fughe di gas e l'elettricità, e quale di due macchine fa meno danno nella sua vita.",
    gruppi: [
      { titolo: "Macchina A", campi: campiMacchina("a", "R410A", 10, 30000) },
      { titolo: "Macchina B", nota: "Perdite e recupero sono esempi: usa il gas aggiunto negli anni, scritto nel registro. Il gas che si perde si considera rimesso ogni anno.", campi: campiMacchina("b", "R290", 4, 31000) },
      { titolo: "Conto", nota: "Il fattore dell'elettricità è un esempio: scrivi quello del tuo fornitore o quello nazionale dell'anno che ti serve.", campi: [N("durata", "Anni di vita", 15, 1, 40, 0), N("fe", "CO2 dell'elettricità [kg/kWh]", 0.25, 0, 1.5, 3), S("orizzonte", "Effetto del gas su", [["100", "100 anni (quello delle regole)"], ["20", "20 anni"]], "100")] },
    ],
    calcola(v) {
      const g = ["a", "b"].map((s) => gas(v[`gas_${s}`])), w = g.map((x) => (v.orizzonte === "20" ? x.g20 : x.gwp)), r = ["a", "b"].map((s, i) => serra(w[i], { kg: v[`kg_${s}`], perdita: v[`perdita_${s}`], recupero: v[`rec_${s}`], kwh: v[`kwh_${s}`], anni: v.durata, fe: v.fe }));
      const d = r[0].totale - r[1].totale, pari = Math.abs(d) < 1e-6 * Math.max(r[0].totale, r[1].totale, 1e-9), peg = d >= 0 ? 0 : 1, nomi = ["A", "B"], e = ["a", "b"].map((s) => v[`kwh_${s}`]);
      // elettricità che dovrebbe consumare la peggiore per pareggiare, a parità di gas
      const kPari = v.fe > 0 ? (r[1 - peg].totale - r[peg].fughe - r[peg].fine) * 1000 / (v.durata * v.fe) : null, resa = kPari > 0 ? 100 * (e[peg] / kPari - 1) : null;
      const quota = r.map((x) => (x.totale > 0 ? 100 * (x.fughe + x.fine) / x.totale : 0)), et = g.map((x, i) => `${nomi[i]} (${x.id})`), avvisi = [];
      if (!pari && resa === null) avvisi.push({ testo: v.fe > 0 ? `La macchina ${nomi[peg]} non pareggia con nessuna resa: il solo gas pesa più di tutta l'altra macchina.` : "Con elettricità senza CO2 conta solo il gas." });
      if (v.orizzonte === "20") avvisi.push({ testo: "Su 20 anni gli HFC pesano molto di più. È un confronto utile, ma le regole usano i 100 anni." });
      avvisi.push({ testo: "Confronta macchine che danno lo stesso caldo e lo stesso freddo, altrimenti i kWh non si possono paragonare." });
      return {
        frase: pari ? "Le due macchine pesano uguale sul clima." : `In ${fmt(v.durata)} anni la macchina ${nomi[1 - peg]} con ${g[1 - peg].id} emette ${fmt(Math.abs(d), 1)} tonnellate di CO2 equivalente in meno.`,
        cifre: [{ v: r[0].totale, dec: 1, u: "t CO2eq", et: `macchina ${et[0]}`, nota: `gas: ${fmt(quota[0])} % del totale` }, { v: r[1].totale, dec: 1, u: "t CO2eq", et: `macchina ${et[1]}`, nota: `gas: ${fmt(quota[1])} % del totale` }, ...(pari ? [] : [{ v: resa === null ? "—" : resa, dec: 1, u: "%", et: `resa in più che serve alla ${nomi[peg]} per pareggiare` }])],
        avvisi, grafici: [{ titolo: "Da dove viene l'effetto serra", tipo: "barre", x: ["fughe", "fine vita", "elettricità", "totale"], serie: r.map((x, i) => ({ nome: et[i], y: [x.fughe, x.fine, x.elettrica, x.totale], colore: i + 1 })), assey: "t CO2eq" }],
        tabelle: [{ titolo: "Tonnellate di CO2 equivalente nella vita della macchina", testa: ["Voce", et[0], et[1]], dec: [null, 2, 2], righe: [["Fughe durante l'uso", r[0].fughe, r[1].fughe], ["Gas perso a fine vita", r[0].fine, r[1].fine], ["Elettricità", r[0].elettrica, r[1].elettrica], ["Totale", r[0].totale, r[1].totale]] },
          { titolo: "Quanto cambia con la perdita annua", testa: ["Perdita [% l'anno]", et[0], et[1]], dec: [0, 1, 1], righe: [0, 1, 2, 5, 10, 20].map((p) => [p, ...["a", "b"].map((s, i) => serra(w[i], { kg: v[`kg_${s}`], perdita: p, recupero: v[`rec_${s}`], kwh: e[i], anni: v.durata, fe: v.fe }).totale)]) },
          { titolo: "I due gas", testa: ["Gas", "GWP a 100 anni", "GWP a 20 anni", "Composizione"], dec: [null, 1, 1, null], righe: g.map((x) => [x.id, x.gwp, x.g20, x.testo]) }],
      };
    },
    metodo: ["Fughe = GWP · kg · perdita annua · anni / 1.000. Fine vita = GWP · kg · (1 − quota recuperata) / 1.000. Elettricità = anni · kWh · CO2 per kWh / 1.000.", "Resa in più per pareggiare: quanto dovrebbe consumare meno la macchina peggiore perché i totali siano uguali, a parità di gas."],
    limiti: ["Non conta la costruzione della macchina e i prodotti di decomposizione dei gas.", "Il fattore dell'elettricità resta fisso per tutti gli anni.", "Per i gas naturali la pagina usa a 20 anni lo stesso valore dei 100 anni: pesa pochissimo."],
    fonti: [["GWP a 100 e a 20 anni: Reg. (UE) 2024/573, allegati I, II e VI", UE573]],
  };

  // ================================================================== 35. gas per i tubi
  // tratti = [{ mm (diametro interno del tubo del liquido), m, compresi [m], gm [g/m o null] }], rho [kg/m³]
  function caricaTubi(tratti, rho) { return tratti.map((t) => { const extra = Math.max(0, t.m - t.compresi), fis = Math.PI / 4 * (t.mm / 1000) ** 2 * rho * 1000, man = fin(t.gm) ? t.gm : null; return { extra, fisica: fis, manuale: man, kg: extra * (man === null ? fis : man) / 1000, kgFisica: extra * fis / 1000 }; }); }
  const rf7 = {
    n: 35, id: "tubi", titolo: "Gas da aggiungere per i tubi", clima: false,
    domanda: "Quanto gas va aggiunto per la lunghezza dei tubi di uno split o di un VRF, e quanto ne contiene in tutto l'impianto.",
    gruppi: [
      { titolo: "Macchina", campi: [S("gas", "Gas", VOCI.filter(([x]) => !["R744", "R22"].includes(x)), "R32"), N("carica", "Gas messo in fabbrica [kg]", 1.8, 0, 500, 2), N("kw", "Potenza nominale [kW]", 7, 0.5, 1000, 1, { facoltativo: true })] },
      { titolo: "Tubo del liquido (il più sottile)", nota: "I grammi al metro sono scritti nel manuale, per ogni diametro. Se mancano, la pagina li stima dal volume del tubo: è un controllo, non una carica da usare.",
        campi: [R("tratti", "Tratti", [{ k: "mm", et: "Diametro interno [mm]", tipo: "num", min: 2, max: 60, dec: 2 }, { k: "m", et: "Lunghezza [m]", tipo: "num", min: 0, max: 1000, dec: 1 }, { k: "compresi", et: "Metri già compresi [m]", tipo: "num", min: 0, max: 200, dec: 1 }, { k: "gm", et: "Dal manuale [g/m]", tipo: "num", min: 0, max: 5000, dec: 1, facoltativo: true }], [[7.92, 25, 5, 40]], { max: 40, aiuto: "Una riga per diametro. Diametro interno = esterno meno due volte lo spessore. Il valore di partenza è un esempio." })] },
      { titolo: "Controllo", campi: [N("rho", "Densità del liquido [kg/m³]", null, 300, 1700, 0, { facoltativo: true, aiuto: "Vuoto: liquido a 40 °C." })] },
    ],
    calcola(v) {
      if (!v.tratti.length) return { errore: "Aggiungi almeno un tratto di tubo." }; const g = gas(v.gas), rho = v.rho || g.rho, r = caricaTubi(v.tratti, rho), agg = somma(r.map((x) => x.kg)), fis = somma(r.map((x) => x.kgFisica)), tot = v.carica + agg, c = controlli(g, { kg: tot }), t = tot * g.gwp / 1000, avvisi = [];
      if (!(tot > 0)) return { errore: "Il gas in tutto è zero: scrivi la carica di fabbrica o allunga i tubi." };
      const strani = r.map((x, i) => [i + 1, x]).filter(([, x]) => x.manuale !== null && x.extra > 0 && (x.manuale < 0.6 * x.fisica || x.manuale > 1.5 * x.fisica)), stimati = r.some((x) => x.manuale === null && x.extra > 0);
      if (strani.length) avvisi.push({ testo: `Il valore del manuale è lontano dal volume del tubo (tratto ${strani.map(([i]) => i).join(", ")}): controlla diametro interno, unità e riga della tabella.`, grave: true });
      if (stimati) avvisi.push({ testo: "Dove manca il valore del manuale il gas è stimato dal volume del tubo. Per caricare davvero usa solo il manuale.", grave: true });
      if (c.mesi) avvisi.push({ testo: `Con ${fmt(tot, 2)} kg la macchina arriva alla soglia dei controlli delle perdite: ogni ${c.mesi} mesi, se non è ermetica (Reg. (UE) 2024/573, art. 5; da verificare sul testo consolidato).` });
      avvisi.push({ testo: "Porta i kg totali nei calcoli «Quanto gas ho» e «Gas e volume del locale», e scrivili sull'etichetta della macchina." });
      return {
        frase: `Per i tubi vanno aggiunti ${fmt(agg, 2)} kg di ${g.id}: in tutto l'impianto ne contiene ${fmt(tot, 2)} kg.`,
        cifre: [{ v: agg, dec: 2, u: "kg", et: "da aggiungere" }, { v: tot, dec: 2, u: "kg", et: "in tutto", nota: v.kw ? `${fmt(1000 * tot / v.kw)} g per kW` : undefined }, { v: fis, dec: 2, u: "kg", et: "controllo dal volume dei tubi" }, { v: t, dec: 2, u: "t CO2eq", et: "gas contenuto", nota: `GWP ${fmt(g.gwp, dec(g.gwp))}` }],
        avvisi, tabelle: [{ titolo: "Tratto per tratto", testa: ["Tratto", "Metri da caricare", "Dal manuale [g/m]", "Dal volume [g/m]", "Gas da aggiungere [kg]"], dec: [0, 1, 1, 1, 2], righe: r.map((x, i) => [i + 1, x.extra, x.manuale, x.fisica, x.kg]), nota: `Densità usata: ${fmt(rho)} kg/m³.` }],
      };
    },
    metodo: ["Gas da aggiungere = grammi al metro del manuale · (lunghezza meno metri già compresi).", "Controllo = π/4 · diametro interno² · densità del liquido. Nel tubo grande c'è vapore, che pesa molto meno e qui non si conta."],
    limiti: ["Alcuni costruttori aggiungono gas anche per ogni unità interna o per il rapporto fra unità interne ed esterna: leggi il manuale.", "A impianto montato la carica non si misura: si pesa quando si recupera."],
    fonti: [["Densità del liquido saturo a 40 °C: libreria CoolProp", "http://www.coolprop.org/"], ["Soglie dei controlli: Reg. (UE) 2024/573, art. 5", UE573]],
  };

  // ================================================================== 36. cambio del gas, riparare o sostituire
  // tubi: "acqua" | "vista" | "murati"; spessore ammesso dal costruttore: "si" | "no" | "boh"; perdite: vero se ne sono state trovate nei tubi
  function esitoTubi(tubi, spessore, perdite) {
    if (tubi === "acqua") return ["si tengono", "Sono tubi dell'acqua: controlla solo portata, sporco e isolamento."];
    if (spessore === "no") return ["si cambiano", "Il costruttore non ammette quel diametro o quello spessore."];
    if (perdite) return tubi === "murati" ? ["si cambiano", "Hanno già perso e sono murati: le giunzioni non si possono controllare."] : ["prima si riparano", "Trova e ripara la perdita, poi lavaggio e prova di tenuta in pressione."];
    if (spessore === "boh") return ["chiedi al costruttore", "Serve la conferma scritta di diametro, spessore e pressione ammessa."];
    return ["si tengono dopo lavaggio e prova", "Lavaggio dell'olio, prova di tenuta in pressione e vuoto."];
  }
  // opzioni = [{ nome, spesa, resa, anni, man }], utile [kWh/anno], prezzo [€/kWh o null], tasso [0–1]
  const costiOpzioni = (opz, utile, prezzo, tasso) => opz.map((o) => { const kwh = utile / o.resa, energia = fin(prezzo) ? kwh * prezzo : null, rata = fin(o.spesa) ? o.spesa / B.fattoreAttuale(tasso, o.anni) : null; return { kwh, energia, rata, annuo: energia === null || rata === null ? null : energia + rata + (o.man || 0) }; });
  const rf9 = {
    n: 36, id: "cambio", titolo: "Cambio del gas, riparare o sostituire", clima: false,
    domanda: "Che cosa si può tenere quando cambia il gas, e quanto costa ogni anno riparare, cambiare il compressore o cambiare macchina.",
    gruppi: [
      { titolo: "Gas", campi: [S("gas_vecchio", "Gas di oggi", VOCI, "R410A"), N("kg", "Gas nella macchina di oggi [kg]", 8, 0.05, 5000, 2), S("gas_nuovo", "Gas della macchina nuova", VOCI.filter(([x]) => x !== "R22"), "R32"), S("impiego", "Impiego", [["clima", "ambienti e acqua calda"], ["freddo", "refrigerazione"]], "clima"), T("data", "Data di oggi (gg/mm/aaaa)", OGGI)] },
      { titolo: "Tubi fra le unità", campi: [S("tubi", "Che tubi sono", [["vista", "del gas, in vista"], ["murati", "del gas, murati"], ["acqua", "dell'acqua (monoblocco)"]], "murati"), S("spessore", "Il costruttore ammette diametro e spessore", [["boh", "non lo so"], ["si", "sì, per scritto"], ["no", "no"]], "boh", { se: (v) => v.tubi !== "acqua" }), C("perdite", "Hanno già perso gas", false, { se: (v) => v.tubi !== "acqua" })] },
      { titolo: "Le scelte", nota: "Rese e anni sono esempi. Le spese vengono dai tuoi preventivi: senza, la pagina mostra solo l'elettricità.", campi: [N("utile", "Caldo o freddo prodotto [kWh/anno]", 60000, 1, 1e9, 0), R("opzioni", "Scelte a confronto", [{ k: "nome", et: "Scelta", tipo: "testo" }, { k: "resa", et: "Resa media (COP o EER)", tipo: "num", min: 0.5, max: 15, dec: 2 }, { k: "anni", et: "Anni che dura", tipo: "num", min: 1, max: 40, dec: 0 }, { k: "spesa", et: "Spesa [€]", tipo: "num", min: 0, max: 1e8, dec: 0, facoltativo: true }, { k: "man", et: "Manutenzione [€/anno]", tipo: "num", min: 0, max: 1e7, dec: 0, facoltativo: true }], [["Riparo la perdita", 2.8, 4, null, null], ["Cambio il compressore", 2.8, 8, null, null], ["Cambio la macchina", 4, 15, null, null]], { max: 6 }), N("prezzo", "Prezzo dell'elettricità [€/kWh]", null, 0, 5, 3, { facoltativo: true }), N("tasso", "Tasso reale [%]", 3, 0, 15, 1)] },
    ],
    calcola(v) {
      const data = leggiData(v.data), a = gas(v.gas_vecchio), b = gas(v.gas_nuovo); if (!data) return { errore: ERR_DATA("Data di oggi") }; if (!v.opzioni.length) return { errore: "Aggiungi almeno una scelta." };
      const e = esitoTubi(v.tubi, v.spessore, v.perdite), r = costiOpzioni(v.opzioni, v.utile, v.prezzo, v.tasso / 100), ric = ricarica(a, v.impiego, false, data), nome = (i) => v.opzioni[i].nome || `scelta ${i + 1}`, t = v.kg * a.gwp / 1000;
      const conCosto = r.map((x, i) => [x.annuo, i]).filter(([x]) => x !== null).sort((x, y) => x[0] - y[0]), pochi = r.map((x, i) => [x.kwh, i]).sort((x, y) => x[0] - y[0]), avvisi = [];
      if (v.gas_vecchio !== v.gas_nuovo) avvisi.push({ testo: `Non mettere ${b.id} nella macchina fatta per ${a.id}: cambiano pressione, olio e sicurezze. Si usa solo il gas di targa, o quello che il costruttore di quella macchina ammette per scritto.`, grave: true });
      if (b.infiammabile && !a.infiammabile) avvisi.push({ testo: `${b.id} può bruciare, ${a.id} no: prima di scegliere controlla il locale con il calcolo «Gas e volume del locale».`, grave: true });
      if (a.p50 && b.p50 && b.p50 > 1.03 * a.p50 && v.tubi !== "acqua") avvisi.push({ testo: `${b.id} lavora a pressione più alta: a 50 °C ${fmt(b.p50, 1)} bar contro ${fmt(a.p50, 1)}. I tubi vecchi devono reggerla: serve la conferma del costruttore.`, grave: b.p50 > 1.15 * a.p50 });
      if (!ric.vergine) avvisi.push({ testo: `Se ripari, la ricarica di ${a.id} ${ric.recuperato ? "è ammessa solo con gas rigenerato o riciclato" : "non è più ammessa"} (${REGOLE[ric.art].art}; da verificare sul testo consolidato).`, grave: true });
      avvisi.push({ testo: `Prima di aprire il circuito il gas va recuperato da una persona certificata: sono ${fmt(v.kg, 1)} kg, pari a ${fmt(t, 1)} t di CO2 equivalente.` });
      if (v.perdite || v.opzioni.length > 1) avvisi.push({ testo: "Se manca gas c'è una perdita: trovala prima di cambiare il compressore, altrimenti si rompe anche quello nuovo." });
      return {
        frase: `Tubi: ${e[0]}. ${conCosto.length > 1 ? `La scelta che costa meno all'anno è «${nome(conCosto[0][1])}», con ${fmt(conCosto[0][0])} € l'anno fra spesa, elettricità e manutenzione.` : `La scelta che consuma meno è «${nome(pochi[0][1])}», con ${fmt(pochi[0][0])} kWh l'anno.${conCosto.length ? "" : " Scrivi prezzi e preventivi per vedere i costi."}`}`,
        cifre: [{ v: e[0], et: "i tubi che hai", nota: e[1] }, { v: t, dec: 1, u: "t CO2eq", et: "di gas da recuperare" }, { v: ric.vergine ? "sì" : ric.recuperato ? "in parte" : "no", et: `ricarica con ${a.id}`, nota: testoRicarica(ric) }, { v: Math.max(...r.map((x) => x.kwh)) - Math.min(...r.map((x) => x.kwh)), u: "kWh/anno", et: "fra la scelta migliore e la peggiore" }],
        avvisi, grafici: [conCosto.length > 1 ? { titolo: "Costo medio all'anno", tipo: "barre", x: conCosto.map(([, i]) => nome(i)), serie: [{ nome: "spesa divisa negli anni", y: conCosto.map(([, i]) => r[i].rata) }, { nome: "elettricità", y: conCosto.map(([, i]) => r[i].energia) }, { nome: "manutenzione", y: conCosto.map(([, i]) => v.opzioni[i].man || 0) }], assey: "€/anno" } : { titolo: "Elettricità all'anno", tipo: "barre", x: r.map((_, i) => nome(i)), serie: [{ nome: "kWh/anno", y: r.map((x) => x.kwh) }], assey: "kWh/anno" }],
        tabelle: [{ titolo: "Le scelte a confronto", testa: ["Scelta", "Elettricità [kWh/anno]", "Elettricità [€/anno]", "Spesa divisa negli anni [€/anno]", "Manutenzione [€/anno]", "Totale [€/anno]"], dec: [null, 0, 0, 0, 0, 0], righe: r.map((x, i) => [nome(i), x.kwh, x.energia, x.rata, v.opzioni[i].man, x.annuo]) },
          { titolo: "I due gas", testa: ["", `Oggi: ${a.id}`, `Nuovo: ${b.id}`], dec: [null, 1, 1], righe: [["GWP", a.gwp, b.gwp], ["Pressione a 50 °C [bar assoluti]", a.p50, b.p50], ["Può bruciare", a.infiammabile ? "sì" : "no", b.infiammabile ? "sì" : "no"], ["Composizione", a.testo, b.testo]] },
          righeRegole([a.ozono ? "ozono" : ric.art, "vendita"])],
      };
    },
    metodo: ["Elettricità = caldo o freddo prodotto diviso resa media. Spesa divisa negli anni = spesa / [(1 − (1 + tasso)^(−anni)) / tasso].", "I tubi del gas si tengono solo se il costruttore della macchina nuova ammette diametro, spessore e pressione, dopo lavaggio dell'olio e prova di tenuta.", "Pressioni: equilibrio fra liquido e vapore a 50 °C, per le miscele all'inizio della condensazione dal lato del liquido."],
    limiti: ["Non conta il rischio di un nuovo guasto: se pensi che sia alto, accorcia gli anni che dura.", "Gli incentivi vanno tolti dalla spesa a mano.", "Se la macchina nuova si possa ancora vendere lo dice il calcolo «Posso ancora comprarlo o ricaricarlo?»."],
    fonti: [...fontiRegole(["ricaricaClima", "ozono"]), ["Pressioni: libreria CoolProp", "http://www.coolprop.org/"]],
  };

  const API = { strumenti: [rf1, rf2, rf3, rf4, rf5, rf6, rf7, rf9], REGOLE, DIVIETI, DEROGHE, PURI, MISCELE, ELENCO, gas, lflKg, controlli, kgSoglia, leggiData, piuMesi, regoleDi, vendibile, ricarica, leggiCsv, censisci, locale, piccoFuga, concFuga, portataFuga, rientro, serra, caricaTubi, esitoTubi, costiOpzioni };
  (radice.EUGENIO_PDC_STRUMENTI = radice.EUGENIO_PDC_STRUMENTI || []).push(...API.strumenti);
  if (typeof module !== "undefined" && module.exports) module.exports = API;
})(typeof self !== "undefined" ? self : globalThis);
