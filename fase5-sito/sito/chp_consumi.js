"use strict";
// Cogenerazione › lettura dei consumi per il motore del cogeneratore (25/12/2026). Modulo senza DOM: il file resta nel
// browser. A differenza di leggiCurve (CER) tiene l'anno vero, con i giorni della settimana e il 29 febbraio.
//
//  leggiElettrico(testo, { unita, anno, pod, decimalePunto, cambioOra, etichetta })
//     → { ore: Array(8784) kWh (null = manca), anno, anni, formato, unita, unitaDubbia, passoMinuti, copertura, oreMancanti,
//         totale, energiaFile, pod, elencoPod, mesiFasce: 12 × [F1, F2, F3], avvisi }
//     formati riconosciuti (separatore ; , o tabulazione; date AAAA-MM-GG o GG/MM/AAAA):
//       portale     Giorno;00:00-00:15;…;23:45-00:00     una riga al giorno, 96 (o 24) colonne, anche con la colonna POD
//       load-curve  data;ORA;kWh                         ORA da 1 a 24 (il file orario della skill load-curve)
//       lungo       [pod;]data_ora;kwh                   una riga per valore, anche con data e ora in due colonne
//       largo       data_ora;<pod1>;<pod2>…              una colonna per prelievo
//  leggiGas(testo, { anno, decimalePunto, kWhPerSmc })
//     → { tipo: "giornaliero" | "mensile", giorni: Array(366) o null, mesi: Array(12), anno, copertura, avvisi }
//  completaMesi(ore, anno, { festaExtra, bollette })  consumi per mese e fascia, con i buchi riempiti alla potenza media
//  da8760(letto)   dal risultato di EUGENIO_CURVE.leggi (Excel, ODS) alle 8.784 ore di questo modulo
//  leggiMesiFasce(testo, { decimalePunto })  12 mesi × F1/F2/F3 → { mesiFasce, mesiPresenti, gas (se c'è), avvisi }
//
// Regole dichiarate:
//  - unità: dai titoli (kWh, kW, MWh, Wh…); senza indicazione si legge kWh e unitaDubbia = true. I kW diventano kWh dell'intervallo.
//  - l'ora k è il giorno dell'anno × 24 + ora civile d'inizio dell'intervallo; etichetta "fine" se il file scrive l'ora di fine.
//  - ora legale: l'ora 2 dell'ultima domenica di marzo non esiste → media delle due vicine; quella di ottobre dura due ore
//    → metà (cambioOra "media", così la potenza resta quella vera). Con cambioOra "somma" l'energia di ottobre resta
//    intera in un'ora e marzo resta a zero. energiaFile è sempre il totale scritto nel file.
//  - ore mancanti: restano null e le ricostruisce il motore; la copertura è dichiarata, senza stime nascoste.
//  - righe ripetute (due file dello stesso mese): vale l'ultima. Le due righe di ottobre del portale si sommano.
//  - più anni: si usa l'ultimo con almeno il 95 % delle ore, altrimenti quello più coperto; l'altro si chiede con `anno`.
(function (radice) {
  const CHP = () => radice.EUGENIO_CHP || (typeof require === "function" ? require("./chp_calcolo.js") : null);
  const ORE = 8784, GIORNO = 864e5;
  const MESI = ["gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"];
  const norm = (c) => String(c === null || c === undefined ? "" : c).trim().toLowerCase().replace(/³/g, "3").replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "");
  const COL_POD = ["id", "pod", "codice", "cod", "codice_pod", "pdr", "codice_pdr", "edificio", "sede"];
  const COL_DATA = ["data_ora", "dataora", "data_e_ora", "timestamp", "data", "giorno", "datetime", "date", "time", "inizio", "inizio_intervallo"];
  const COL_ORA = ["ora", "hour", "ora_inizio", "h", "orario"];
  const bisestile = (a) => (a % 4 === 0 && a % 100 !== 0) || a % 400 === 0;
  const eNum = (x) => typeof x === "number" && Number.isFinite(x);
  const oreAnno = (a) => (bisestile(a) ? 8784 : 8760);
  const giornoAnno = (a, m, g) => Math.round((Date.UTC(a, m - 1, g) - Date.UTC(a, 0, 1)) / GIORNO);
  // giorno dell'anno dell'ultima domenica di marzo (3) o di ottobre (10)
  function cambio(anno, mese) { const u = new Date(Date.UTC(anno, mese, 0)); return giornoAnno(anno, mese, u.getUTCDate() - u.getUTCDay()); }

  // ------------------------------------------------------------------ tabella e numeri
  function tabella(testo) {
    const linee = String(testo || "").replace(/^\ufeff/, "").split(/\r?\n/).filter((r) => r.trim() && !/^"?\s*#/.test(r) && !/^"?Fonte: EuGEnio/i.test(r));
    if (linee.length < 2) throw new Error("il file non contiene righe di dati");
    const conta = (c) => linee[0].split(c).length - 1, sep = conta(";") ? ";" : conta("\t") ? "\t" : ",";
    return linee.map((r) => {
      if (!r.includes('"')) return r.split(sep).map((x) => x.trim());
      const c = []; let v = "", q = false;
      for (let i = 0; i < r.length; i++) {
        const ch = r[i];
        if (ch === '"') { if (q && r[i + 1] === '"') { v += '"'; i++; } else q = !q; } else if (ch === sep && !q) { c.push(v.trim()); v = ""; } else v += ch;
      }
      c.push(v.trim());
      return c;
    });
  }
  // il segno decimale si decide sull'intero file: «0.125» non è 125 e «1.234» resta ambiguo solo se nient'altro lo chiarisce
  function lettoreNumeri(celle, decimalePunto, avvisi) {
    celle = [...celle];
    const N = radice.EUGENIO_NUMERI || (typeof require === "function" ? require("./numeri.js") : null);
    if (!decimalePunto && N && N.mescolati(celle)) { avvisi.push(N.AVVISO_MESCOLATI); return N.daMescolato; }
    let virgola = false, punto = false, dubbi = 0;
    if (!decimalePunto) for (const t of celle) {
      if (!t) continue;
      const v = t.lastIndexOf(","), p = t.lastIndexOf(".");
      if (v < 0 && p < 0) continue;
      if (v >= 0 && p >= 0) { if (v > p) virgola = true; else punto = true; }
      else if (v >= 0) virgola = true;
      else if (/^-?0\.\d+$/.test(t) || !/^-?\d{1,3}(\.\d{3})+$/.test(t)) punto = true;
      else dubbi++;
    }
    const dec = decimalePunto || (punto && !virgola) ? "." : ",";
    if (dubbi && !virgola && !punto) avvisi.push("I numeri con il punto (per esempio 1.234) sono letti come migliaia: controlla i totali.");
    if (virgola && punto) avvisi.push("Nel file ci sono numeri con la virgola e con il punto decimale: controlla i totali.");
    return (x) => {
      let t = String(x === null || x === undefined ? "" : x).replace(/[\s\u00a0']/g, "");
      if (!t) return null;
      t = dec === "." ? t.replace(/,/g, "") : t.replace(/\./g, "").replace(",", ".");
      return /^[-+]?(\d+\.?\d*|\.\d+)(e[-+]?\d+)?$/i.test(t) ? Number(t) : null;
    };
  }
  // data con ora facoltativa; con «Z» o lo scarto dal tempo universale si passa all'ora italiana
  function dataOra(s) {
    const t = String(s || "").trim();
    let m = t.match(/^(\d{4})[-/](\d{1,2})[-/](\d{1,2})(?:[T ]+(\d{1,2})[:.](\d{2})(?::\d{2}(?:\.\d+)?)?)?\s*(Z|[+-]\d{2}:?\d{2})?$/), d;
    if (m) d = { a: +m[1], m: +m[2], g: +m[3], h: +(m[4] || 0), min: +(m[5] || 0), conOra: m[4] !== undefined };
    else {
      m = t.match(/^(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})(?:[T ]+(\d{1,2})[:.](\d{2})(?::\d{2})?)?\s*(Z|[+-]\d{2}:?\d{2})?$/);
      if (!m) return null;
      d = { a: +m[3], m: +m[2], g: +m[1], h: +(m[4] || 0), min: +(m[5] || 0), conOra: m[4] !== undefined };
    }
    if (d.m < 1 || d.m > 12 || d.g < 1 || d.g > new Date(Date.UTC(d.a, d.m, 0)).getUTCDate() || d.h > 24 || (d.h === 24 && d.min) || d.min > 59) throw new Error(`data non valida: «${t}»`);
    if (m[6] && d.conOra) {
      const z = m[6] === "Z" ? 0 : (m[6][0] === "-" ? -1 : 1) * (+m[6].slice(1, 3) * 60 + +m[6].slice(-2));
      const utc = Date.UTC(d.a, d.m - 1, d.g, d.h, d.min) - z * 60000, a = new Date(utc).getUTCFullYear();
      const in2 = Date.UTC(a, 0, 1 + cambio(a, 3), 1), fi2 = Date.UTC(a, 0, 1 + cambio(a, 10), 1);
      const l = new Date(utc + (utc >= in2 && utc < fi2 ? 2 : 1) * 36e5);
      return { a: l.getUTCFullYear(), m: l.getUTCMonth() + 1, g: l.getUTCDate(), h: l.getUTCHours(), min: l.getUTCMinutes(), conOra: true, istante: utc };
    }
    return d;
  }
  // il titolo di una colonna è un orario? «00:15-00:30», «00:15», «h1», «ora_13», «q96», «1»…
  function titoloOrario(c) {
    const t = String(c || "").trim();
    let m = t.match(/^(\d{1,2})[:.](\d{2})(?:\s*[-–]\s*\d{1,2}[:.]\d{2})?$/);
    if (m) return true;
    m = t.match(/^(?:h|ora|q|v|e|kwh|kw|quarto)?[\s_.]*(\d{1,3})$/i);
    return !!m && +m[1] <= 100;
  }
  // unità dai titoli: fattore verso kWh (o kW) → { potenza, fattore, nome }
  function unitaDa(testi, scelta) {
    const U = { kwh: [false, 1], kw: [true, 1], mwh: [false, 1000], mw: [true, 1000], wh: [false, 0.001], w: [true, 0.001] };
    if (scelta) { const u = U[String(scelta).toLowerCase()]; if (!u) throw new Error(`unità non riconosciuta: «${scelta}»`); return { nome: scelta, potenza: u[0], fattore: u[1], dubbia: false }; }
    for (const t of testi) for (const k of ["kwh", "mwh", "wh", "kw", "mw", "w"]) if (new RegExp(`(^|_)${k}($|_)`).test(norm(t))) return { nome: { kwh: "kWh", mwh: "MWh", wh: "Wh", kw: "kW", mw: "MW", w: "W" }[k], potenza: U[k][0], fattore: U[k][1], dubbia: false };
    return { nome: "kWh", potenza: false, fattore: 1, dubbia: true };
  }

  // ------------------------------------------------------------------ curva elettrica
  function leggiElettrico(testo, { unita = null, anno = null, pod = null, decimalePunto = false, cambioOra = "media", etichetta = "inizio" } = {}) {
    if (!["media", "somma"].includes(cambioOra)) throw new Error("cambioOra può essere «media» o «somma»");
    const avvisi = [], tab = tabella(testo), titoli = tab[0], testa = titoli.map(norm), corpo = tab.slice(1);
    const cerca = (nomi) => testa.findIndex((x) => nomi.includes(x));
    const iPod = cerca(COL_POD);
    let iData = cerca(COL_DATA), iOra = cerca(COL_ORA);
    if (iData < 0) { iData = testa.findIndex((_, i) => { try { return i !== iPod && !!dataOra(corpo[0][i]); } catch { return false; } }); if (iData < 0) throw new Error("manca la colonna della data"); }
    if (iOra === iData) iOra = -1;
    const altre = testa.map((_, i) => i).filter((i) => i !== iPod && i !== iData && i !== iOra && testa[i] !== "");
    const orarie = altre.filter((i) => titoloOrario(titoli[i]));
    // una riga al giorno: le date non hanno un'ora (o è sempre 00:00) e i titoli delle colonne sono orari
    const soloGiorni = iOra < 0 && corpo.slice(0, 50).every((r) => { const d = dataOra(r[iData]); return !d || (d.h === 0 && d.min === 0); });
    const aRighe = soloGiorni && (orarie.length === 96 || orarie.length === 24 || altre.length === 96);
    const colonne = aRighe ? (orarie.length === 96 || orarie.length === 24 ? orarie : altre) : altre;
    const u = unitaDa(aRighe ? titoli : colonne.map((i) => titoli[i]), unita);
    if (aRighe && testa[iData] === "giorno" && colonne.every((i) => /^\d{1,2}:\d{2}-/.test(titoli[i]))) u.dubbia = false;    // file del portale: kWh
    if (u.dubbia) avvisi.push("I titoli non dicono l'unità: i valori sono letti come kWh dell'intervallo. Se sono kW, indicalo.");
    let formato, iVal = -1;
    if (aRighe) formato = "portale";
    else {
      const nomiVal = /^(kwh|mwh|wh|kw|mw|w|energia|consumo|valore|prelievo|potenza|attiva)(_|$)/;
      const v = colonne.filter((i) => nomiVal.test(testa[i]) || /(^|_)(kwh|mwh|kw)($|_)/.test(testa[i]));
      if (v.length === 1 || (colonne.length === 1)) { iVal = v.length ? v[0] : colonne[0]; formato = iOra >= 0 ? "load-curve" : "lungo"; }
      else formato = "largo";
      if (!colonne.length) throw new Error("manca la colonna dei consumi");
    }
    const leggi = lettoreNumeri((function* () { for (const r of corpo) for (const i of iVal >= 0 ? [iVal] : colonne) yield r[i]; })(), decimalePunto, avvisi);

    // valori per prelievo → anno → ora: { somma, quarti } ; le ripetizioni si riconoscono dall'istante
    const dati = new Map(), lette = new Map(), passi = new Map();
    let ripetute = 0, illeggibili = 0;
    const caselle = (id, a) => {
      if (!dati.has(id)) dati.set(id, new Map());
      const d = dati.get(id);
      if (!d.has(a)) d.set(a, { v: new Map(), doppia: false });
      return d.get(a);
    };
    if (aRighe) {
      const passo = 1440 / colonne.length, viste = new Map();
      passi.set(passo, 1);
      for (const r of corpo) {
        const d = dataOra(r[iData]);
        if (!d) { illeggibili++; continue; }
        const id = iPod >= 0 ? r[iPod] : "", g = giornoAnno(d.a, d.m, d.g), chiave = `${id}|${d.a}|${g}`, c = caselle(id, d.a);
        const val = colonne.map((i) => leggi(r[i]));
        const prima = viste.get(chiave);
        let usa = val;
        if (prima) {
          const uguale = prima.every((x, i) => x === val[i]);
          // ottobre: due righe, la prima con l'ora legale (poi zeri), la seconda con l'ora solare (prima zeri)
          const quarti = colonne.length / 24, zeriDopo = prima.slice(3 * quarti).every((x) => !x), zeriPrima = val.slice(0, 2 * quarti).every((x) => !x);
          if (!uguale && g === cambio(d.a, 10) && zeriDopo && zeriPrima) { usa = val.map((x, i) => (x === null && prima[i] === null ? null : (x || 0) + (prima[i] || 0))); c.doppia = true; }
          else ripetute++;
        }
        viste.set(chiave, val);
        usa.forEach((x, i) => c.v.set(g * 1440 + i * passo, x));
      }
    } else {
      let prec = null;
      const primaOra = iOra >= 0 && corpo.some((r) => /^0{1,2}$/.test(r[iOra])) ? 0 : 60;      // ORA 1…24 oppure 0…23
      for (const r of corpo) {
        const d = dataOra(r[iData]);
        if (!d) { illeggibili++; continue; }
        let min = d.h * 60 + d.min;
        if (iOra >= 0) {
          const o = String(r[iOra]).match(/^(\d{1,2})(?:[:.](\d{2}))?/);
          if (!o) { illeggibili++; continue; }
          min = +o[1] * 60 + +(o[2] || 0);
          if (o[2] === undefined) min -= primaOra;                    // con ORA 1…24 l'ora 1 è 00:00-01:00
          if (min < 0 || min > 1440) throw new Error(`ora non valida: «${r[iOra]}» (attesa da 1 a 24, oppure HH:MM)`);
        }
        let t = Date.UTC(d.a, 0, 1) + giornoAnno(d.a, d.m, d.g) * GIORNO + min * 60000;
        const id0 = iPod >= 0 ? r[iPod] : "", vero = d.istante === undefined ? t : d.istante;
        if (prec && prec.id === id0 && vero > prec.t) passi.set((vero - prec.t) / 60000, (passi.get((vero - prec.t) / 60000) || 0) + 1);
        prec = { id: id0, t: vero };
        for (const i of iVal >= 0 ? [iVal] : colonne) {
          const id = iPod >= 0 ? r[iPod] : iVal >= 0 ? "" : titoli[i];
          if (!lette.has(id)) lette.set(id, []);
          lette.get(id).push([t, leggi(r[i]), d.istante]);
        }
      }
    }
    const passo = [...passi].sort((a, b) => b[1] - a[1])[0]?.[0] || 60;
    if (![5, 10, 15, 30, 60].includes(passo)) throw new Error(`passo dei dati di ${passo} minuti: servono dati orari o a 15 minuti`);
    if (!aRighe) {
      const sposta = etichetta === "fine" ? passo * 60000 : 0;
      for (const [id, righe] of lette) {
        const visti = new Map();
        for (const [t0, x, ist] of righe) {
          const t = t0 - sposta, a = new Date(t).getUTCFullYear(), min = (t - Date.UTC(a, 0, 1)) / 60000, c = caselle(id, a), g = Math.floor(min / 1440);
          const k = ist === undefined ? null : ist;
          if (c.v.has(min)) {
            const h = Math.floor(min / 60) % 24, v0 = visti.get(min);
            // l'ora 2 di ottobre scritta due volte è l'ora ripetuta: si somma, non si sovrascrive
            if (g === cambio(a, 10) && h === 2 && v0.n === 1 && (k === null || k !== v0.k)) { c.v.set(min, (c.v.get(min) || 0) + (x || 0)); c.doppia = true; v0.n = 2; }
            else { ripetute++; c.v.set(min, x); }
          } else { c.v.set(min, x); visti.set(min, { n: 1, k }); }
        }
      }
    }
    if (illeggibili) avvisi.push(`${illeggibili} righe senza una data riconoscibile: ignorate.`);
    if (ripetute) avvisi.push(`${ripetute} righe ripetute: vale l'ultima.`);
    const elencoPod = [...dati.keys()].filter((x) => dati.get(x).size);
    if (!elencoPod.length) throw new Error("nessun valore letto: controlla le colonne della data e dei consumi");
    if (pod !== null && !dati.has(pod)) throw new Error(`prelievo non trovato nel file: «${pod}»`);
    const scelti = pod !== null ? [pod] : elencoPod;
    if (scelti.length > 1) avvisi.push(`Il file ha ${scelti.length} prelievi: sono sommati (un'ora vale solo se c'è in tutti).`);

    // ore di un anno: null se manca anche un solo quarto d'ora
    const quarti = 60 / passo, k0 = u.fattore * (u.potenza ? passo / 60 : 1);
    function anno1(id, a) {
      const c = dati.get(id).get(a), ore = new Array(ORE).fill(null);
      if (!c) return { ore, file: 0, presenti: 0, doppia: false };
      const s = new Float64Array(ORE), n = new Uint8Array(ORE);
      let file = 0;
      for (const [min, x] of c.v) { if (x === null) continue; const h = Math.floor(min / 60); s[h] += x * k0; n[h]++; file += x * k0; }
      let presenti = 0;
      for (let h = 0; h < oreAnno(a); h++) if (n[h] >= quarti) { ore[h] = s[h]; presenti++; }
      const mar = cambio(a, 3) * 24 + 2, ott = cambio(a, 10) * 24 + 2;
      if (cambioOra === "media") {
        if (!ore[mar] && eNum(ore[mar - 1]) && eNum(ore[mar + 1])) { if (ore[mar] === null) presenti++; ore[mar] = (ore[mar - 1] + ore[mar + 1]) / 2; }
        // riga unica con l'ora già sommata (load-curve): si riconosce perché supera una volta e mezza le vicine
        const vic = eNum(ore[ott - 1]) && eNum(ore[ott + 1]) ? (ore[ott - 1] + ore[ott + 1]) / 2 : null;
        if (ore[ott] !== null && (c.doppia || (vic > 0 && ore[ott] > 1.5 * vic && ["portale", "load-curve"].includes(formato)))) ore[ott] /= 2;
      } else if (ore[mar] === null && eNum(ore[mar - 1]) && eNum(ore[mar + 1])) { ore[mar] = 0; presenti++; }
      return { ore, file, presenti, doppia: c.doppia };
    }
    const anni = [...new Set(scelti.flatMap((id) => [...dati.get(id).keys()]))].sort((a, b) => a - b);
    const compone = (a) => {
      const pz = scelti.map((id) => anno1(id, a)), ore = pz[0].ore.map((_, h) => (pz.every((q) => q.ore[h] !== null) ? pz.reduce((s, q) => s + q.ore[h], 0) : null));
      let n = 0, tot = 0;
      for (let h = 0; h < oreAnno(a); h++) if (ore[h] !== null) { n++; tot += ore[h]; }
      return { anno: a, ore, copertura: n / oreAnno(a), oreMancanti: oreAnno(a) - n, totale: tot, energiaFile: pz.reduce((s, q) => s + q.file, 0) };
    };
    const casi = anni.map(compone);
    let s;
    if (anno !== null) { s = casi.find((c) => c.anno === anno); if (!s) throw new Error(`il file non ha dati del ${anno} (anni presenti: ${anni.join(", ")})`); }
    else s = casi.filter((c) => c.copertura >= 0.95).pop() || [...casi].sort((a, b) => b.copertura - a.copertura)[0];
    if (casi.length > 1) avvisi.push(`Il file copre più anni: si usa il ${s.anno}.`);
    if (s.oreMancanti) avvisi.push(`Mancano ${s.oreMancanti} ore del ${s.anno} (copertura ${(100 * s.copertura).toFixed(1).replace(".", ",")} %): le ricostruisce il calcolo con il profilo e i consumi mensili.`);
    if (s.ore.some((x) => x < 0 && x !== null)) avvisi.push("Ci sono valori negativi: controlla che il file sia il prelievo e non lo scambio.");
    return { ...s, anni: casi.map((c) => ({ anno: c.anno, copertura: c.copertura })), formato, unita: u.nome, unitaDubbia: u.dubbia, passoMinuti: passo, pod: pod === null && scelti.length === 1 ? scelti[0] : pod,
      elencoPod, mesiFasce: perMesiFasce(s.ore, s.anno), avvisi };
  }
  // kWh per mese e fascia (ore presenti), con lo stesso calendario del motore
  function perMesiFasce(ore, anno, festaExtra = null) {
    const c = CHP().calendario(anno, festaExtra), t = Array.from({ length: 12 }, () => [0, 0, 0]);
    for (let k = 0; k < ORE; k++) if (c.valido[k] && typeof ore[k] === "number") t[c.mese[k]][c.fascia[k]] += ore[k];
    return t;
  }

  // ------------------------------------------------------------------ mesi
  // mese da «gennaio», «gen», «2026-01», «01/2026», «1», «01/01/2026» → { m: 1-12, a: anno o null }
  function meseDa(testo) {
    const t = String(testo || "").trim().toLowerCase();
    let m = t.match(/^(\d{4})[-/.](\d{1,2})(?:[-/.]\d{1,2})?(?:[ t].*)?$/);
    if (m) return +m[2] >= 1 && +m[2] <= 12 ? { m: +m[2], a: +m[1] } : null;
    m = t.match(/^(?:\d{1,2}[-/.])?(\d{1,2})[-/.](\d{4})$/);
    if (m) return +m[1] >= 1 && +m[1] <= 12 ? { m: +m[1], a: +m[2] } : null;
    if (/^\d{1,2}$/.test(t)) return +t >= 1 && +t <= 12 ? { m: +t, a: null } : null;
    const i = MESI.indexOf(t.slice(0, 3)), a = t.match(/(\d{4})/);
    return i >= 0 ? { m: i + 1, a: a ? +a[1] : null } : null;
  }
  const annoMigliore = (conta, serve) => [...conta.entries()].sort((a, b) => a[0] - b[0]).filter(([, n]) => n >= serve).pop()?.[0] ?? [...conta.entries()].sort((a, b) => b[1] - a[1] || b[0] - a[0])[0]?.[0] ?? null;
  // fattore verso Sm³; i kWh di gas chiedono il potere calorifico usato in bolletta
  function unitaGas(titolo, kWhPerSmc) {
    const t = norm(titolo);
    const e = /(^|_)(kwh|mwh|gj)($|_)/.exec(t);
    if (!e) return { f: 1, dubbia: !/(^|_)(sm3|smc|mc|m3|stm3|gas)($|_)/.test(t) };
    if (!(kWhPerSmc > 0)) throw new Error(`il gas è in ${e[2]}: per passare a Sm³ serve il potere calorifico della bolletta (kWh/Sm³)`);
    return { f: { kwh: 1, mwh: 1000, gj: 277.7778 }[e[2]] / kWhPerSmc, dubbia: false };
  }

  // ------------------------------------------------------------------ gas
  function leggiGas(testo, { anno = null, decimalePunto = false, kWhPerSmc = null } = {}) {
    const avvisi = [], tab = tabella(testo), testa = tab[0].map(norm), corpo = tab.slice(1);
    let iD = testa.findIndex((x) => /^(giorno|data|date|mese|periodo|month)/.test(x));
    if (iD < 0) iD = 0;
    let iV = testa.findIndex((x, i) => i !== iD && /(^|_)(sm3|smc|stm3|mc|m3|gas|kwh|mwh|gj|consumo|valore|volume)($|_)/.test(x));
    if (iV < 0) iV = testa.findIndex((x, i) => i !== iD && !COL_POD.includes(x) && x !== "");
    if (iV < 0) throw new Error("manca la colonna dei consumi di gas");
    const u = unitaGas(tab[0][iV], kWhPerSmc), leggi = lettoreNumeri(corpo.map((r) => r[iV]), decimalePunto, avvisi);
    if (u.dubbia) avvisi.push("I titoli non dicono l'unità: i valori sono letti come Sm³.");
    const data = (t) => { try { return dataOra(t); } catch { return null; } };
    const date = corpo.map((r) => data(r[iD])), mesi = new Set(date.filter((d) => d).map((d) => d.a * 12 + d.m));
    const giornaliero = date.filter((d) => d).length > mesi.size * 1.5 && date.filter((d) => d).length > 12;
    const conta = new Map(), valori = new Map();
    let ripetute = 0;
    corpo.forEach((r, i) => {
      const x = leggi(r[iV]);
      if (x === null) return;
      const d = giornaliero ? date[i] : meseDa(r[iD]);
      if (!d) return;
      const a = d.a || 0, k = a * 1000 + (giornaliero ? giornoAnno(d.a, d.m, d.g) : d.m);
      if (valori.has(k)) ripetute++; else conta.set(a, (conta.get(a) || 0) + 1);
      valori.set(k, x * u.f);
    });
    if (!valori.size) throw new Error("nessun consumo di gas letto: controlla date e numeri");
    if (ripetute) avvisi.push(`${ripetute} righe ripetute: vale l'ultima.`);
    if (anno !== null && !conta.has(anno) && !conta.has(0)) throw new Error(`il file non ha dati del ${anno}`);
    const a = conta.has(anno) ? anno : conta.has(0) ? 0 : annoMigliore(conta, giornaliero ? 347 : 12);
    if (conta.size > 1) avvisi.push(`Il file copre più anni: si usa il ${a}.`);
    const out = { tipo: giornaliero ? "giornaliero" : "mensile", anno: a || anno, giorni: null, mesi: new Array(12).fill(null), avvisi };
    if (giornaliero) {
      out.giorni = new Array(366).fill(null);
      const nG = oreAnno(a) / 24;
      let n = 0;
      const pieni = new Array(12).fill(0), somme = new Array(12).fill(0);
      for (let g = 0; g < nG; g++) {
        const m = new Date(Date.UTC(a, 0, 1 + g)).getUTCMonth(), x = valori.get(a * 1000 + g);
        if (x !== undefined) { out.giorni[g] = x; n++; pieni[m]++; somme[m] += x; }
      }
      out.mesi = somme.map((s, m) => (pieni[m] === new Date(Date.UTC(a, m + 1, 0)).getUTCDate() ? s : null));    // solo mesi completi
      out.copertura = n / nG;
      if (n < nG) avvisi.push(`Mancano ${nG - n} giorni del ${a}: per quei giorni il calcolo ripartisce il consumo mensile.`);
    } else {
      for (let m = 1; m <= 12; m++) { const x = valori.get(a * 1000 + m); if (x !== undefined) out.mesi[m - 1] = x; }
      out.copertura = out.mesi.filter((x) => x !== null).length / 12;
      const v = out.mesi.map((x, i) => (x === null ? MESI[i] : null)).filter((x) => x);
      if (v.length) avvisi.push(`Mancano i mesi: ${v.join(", ")}.`);
    }
    if ([...valori.values()].some((x) => x < 0)) avvisi.push("Ci sono consumi negativi (conguagli?): controlla.");
    return out;
  }

  // ------------------------------------------------------------------ 12 mesi × F1/F2/F3
  function leggiMesiFasce(testo, { decimalePunto = false, kWhPerSmc = null } = {}) {
    const avvisi = [], tab = tabella(testo), testa = tab[0].map(norm), corpo = tab.slice(1);
    const iM = testa.findIndex((x) => /^(mese|month|periodo|data)/.test(x)), iF = ["f1", "f2", "f3"].map((f) => testa.findIndex((x) => new RegExp(`(^|_)${f}($|_)`).test(x)));
    if (iM < 0 || iF.some((i) => i < 0)) throw new Error("servono le colonne «mese», «F1», «F2» e «F3»");
    const iG = testa.findIndex((x) => /(^|_)(gas|smc|sm3)($|_)/.test(x));
    const leggi = lettoreNumeri(corpo.flatMap((r) => [...iF, ...(iG >= 0 ? [iG] : [])].map((i) => r[i])), decimalePunto, avvisi);
    const scala = iF.map((i) => (/(^|_)mwh($|_)/.test(testa[i]) ? 1000 : 1)), fg = iG >= 0 ? unitaGas(tab[0][iG], kWhPerSmc).f : 1;
    const mesiFasce = Array.from({ length: 12 }, () => [null, null, null]), gas = new Array(12).fill(null), anni = new Set();
    for (const r of corpo) {
      const d = meseDa(r[iM]);
      if (!d) continue;
      if (mesiFasce[d.m - 1].some((x) => x !== null)) throw new Error(`il mese «${r[iM]}» compare due volte: serve un solo anno`);
      if (d.a) anni.add(d.a);
      mesiFasce[d.m - 1] = iF.map((i, j) => { const x = leggi(r[i]); if (x !== null && x < 0) throw new Error(`consumo negativo in ${MESI[d.m - 1]}`); return x === null ? null : x * scala[j]; });
      if (iG >= 0) { const x = leggi(r[iG]); gas[d.m - 1] = x === null ? null : x * fg; }
    }
    const v = mesiFasce.map((r, i) => (r.some((x) => x === null) ? MESI[i] : null)).filter((x) => x);
    if (v.length) avvisi.push(`Mesi mancanti o incompleti: ${v.join(", ")}.`);
    return { mesiFasce, mesiPresenti: 12 - v.length, completo: !v.length, gas: iG >= 0 ? gas : null, anno: anni.size === 1 ? [...anni][0] : null, avvisi };
  }

  // Consumi per mese e fascia anche dove la curva ha buchi: il misurato più le ore mancanti alla potenza media dello stesso mese e
  // fascia (se il mese manca, della stessa fascia nell'anno). Dove c'è la bolletta vale la bolletta.
  function completaMesi(ore, anno, { festaExtra = null, bollette = null } = {}) {
    const c = CHP().calendario(anno, festaExtra), s = new Float64Array(36), n = new Uint16Array(36), manca = new Uint16Array(36), A = [0, 0, 0], N = [0, 0, 0];
    for (let k = 0; k < ORE; k++) if (c.valido[k]) { const i = c.mese[k] * 3 + c.fascia[k]; if (eNum(ore[k])) { s[i] += ore[k]; n[i]++; A[c.fascia[k]] += ore[k]; N[c.fascia[k]]++; } else manca[i]++; }
    return Array.from({ length: 12 }, (_, m) => [0, 1, 2].map((f) => {
      const i = m * 3 + f, b = bollette && bollette[m] && bollette[m][f];
      return eNum(b) ? b : s[i] + manca[i] * (n[i] ? s[i] / n[i] : N[f] ? A[f] / N[f] : 0);
    }));
  }
  // curva letta da curve_locali.js (xlsx, ods: 8.760 ore senza il 29 febbraio) → 8.784 ore di quell'anno; il 29 febbraio resta mancante
  function da8760(x) {
    const ore = new Array(ORE).fill(null), bis = bisestile(x.anno);
    for (let h = 0; h < 8760; h++) ore[bis && h >= 59 * 24 ? h + 24 : h] = eNum(x.ore[h]) ? x.ore[h] : null;
    const mar = cambio(x.anno, 3) * 24 + 2, ott = cambio(x.anno, 10) * 24 + 2;
    if (!ore[mar] && eNum(ore[mar - 1]) && eNum(ore[mar + 1])) ore[mar] = (ore[mar - 1] + ore[mar + 1]) / 2;
    if (eNum(ore[ott]) && eNum(ore[ott - 1]) && eNum(ore[ott + 1]) && ore[ott] > 1.5 * (ore[ott - 1] + ore[ott + 1]) / 2) ore[ott] /= 2;
    let n = 0, tot = 0; for (const v of ore) if (v !== null) { n++; tot += v; }
    return { ore, anno: x.anno, anni: x.anni, formato: x.formato, unita: "kWh", unitaDubbia: false, passoMinuti: x.passoMinuti, copertura: n / oreAnno(x.anno), oreMancanti: oreAnno(x.anno) - n, totale: tot, energiaFile: x.kwh,
      pod: null, elencoPod: [], mesiFasce: perMesiFasce(ore, x.anno), avvisi: [...x.avvisi, ...(bis ? ["Il 29 febbraio non è letto da Excel e ODS: lo ricostruisce il calcolo."] : [])] };
  }

  const API = { completaMesi, da8760, leggiElettrico, leggiGas, leggiMesiFasce, perMesiFasce, dataOra, cambio, oreAnno, giornoAnno, meseDa };
  radice.EUGENIO_CHP_CONSUMI = API;
  if (typeof module !== "undefined" && module.exports) module.exports = API;
})(typeof self !== "undefined" ? self : globalThis);
