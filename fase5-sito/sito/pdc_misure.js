"use strict";
// Pompe di calore › Resa misurata, calcoli 57–63 (regole in formule_pdc/CONTRATTO.md; formule in formule_pdc/misure.md).
// I file scelti dall'utente si leggono solo qui, nel browser: nessuna richiesta di rete. I calcoli 58 e 62 usano
// firma_energetica.js (firma con la temperatura) e, per i formati delle curve di carico, curve_locali.js.
(function (radice) {
  const nodo = typeof require === "function" && typeof document === "undefined";
  const B = nodo ? require("./pdc_base.js") : radice.EUGENIO_PDC_BASE, { N, S, C, T, R, F, fmt } = nodo ? require("./pdc_pagina.js") : radice.EUGENIO_PDC_PAGINA;
  const FIRMA = () => (nodo ? require("./firma_energetica.js") : radice.EUGENIO_FIRMA), CURVE = () => (nodo ? require("./curve_locali.js") : radice.EUGENIO_CURVE);
  const MESI = ["gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"];
  const fin = Number.isFinite, K0 = 273.15, ORA = 3600000, GIORNO = 86400000, due = (n) => String(n).padStart(2, "0");
  const somma = (v) => v.reduce((a, b) => a + b, 0), media = (v) => (v.length ? somma(v) / v.length : NaN);
  const quant = (v, q) => B.quantile(v, q), ver = (x) => (fin(x) ? x : null);
  const dataMin = (m) => { const d = new Date(m * 60000); return `${due(d.getUTCDate())}/${due(d.getUTCMonth() + 1)}/${d.getUTCFullYear()}`; };
  const caso = (i) => { const x = Math.sin(i * 12.9898 + 4.1414) * 43758.5453; return x - Math.floor(x); };      // rumore ripetibile per gli esempi
  const il = (v) => { const t = fmt(v); return /^(8|11$|1$)/.test(t) ? `l'${t}` : `il ${t}`; };          // «il 12», «l'8»
  const SI = [["non_so", "Non so"], ["si", "Sì"], ["no", "No"]];

  // ================================================================== lettura dei file CSV
  // → { testa: [titoli], righe: [[celle]], sep, avvisi }
  function dividi(testo) {
    let t = String(testo).replace(/^\uFEFF/, ""), sep = null; const s0 = t.match(/^sep=(.)\r?\n/i); if (s0) { sep = s0[1]; t = t.slice(s0[0].length); }
    const linee = t.split(/\r\n|\n|\r/).filter((r) => r.trim() && !r.trim().startsWith("#"));
    if (!linee.length) throw new Error("il file è vuoto");
    const taglia = (r, c) => {
      if (!r.includes('"')) return r.split(c).map((x) => x.trim());
      const out = []; let q = "", dentro = false;
      for (const ch of r) { if (ch === '"') dentro = !dentro; else if (ch === c && !dentro) { out.push(q.trim()); q = ""; } else q += ch; }
      out.push(q.trim()); return out;
    };
    if (!sep) {                                     // il separatore che divide più righe nello stesso numero di colonne
      const campione = linee.length > 60 ? [...linee.slice(0, 20), ...linee.slice(-40)] : linee; let m = 0; sep = ";";
      for (const c of [";", "\t", "|", ","]) { const k = new Map(); campione.forEach((r) => { const n = taglia(r, c).length; if (n > 1) k.set(n, (k.get(n) || 0) + 1); }); const p = Math.max(0, ...k.values()); if (p > m * 1.2) { m = p; sep = c; } }
      if (!m) throw new Error("non trovo le colonne: servono separate da punto e virgola, virgola o tabulazione");
    }
    return { righe: linee.map((r) => taglia(r, sep)), sep };
  }
  const giorniDi = (a, m) => new Date(Date.UTC(a, m, 0)).getUTCDate();
  // data e ora, italiane o ISO → minuti civili dal 1970 (senza ora legale) o null. ora = cella a parte; mdy = mese prima del giorno
  function istante(s, ora, mdy) {
    s = String(s === null || s === undefined ? "" : s).trim(); let m, a, me, g, resto;
    if ((m = s.match(/^(\d{4})[-/.](\d{1,2})(?:[-/.](\d{1,2}))?(?!\d)(.*)$/))) { a = +m[1]; me = +m[2]; g = m[3] ? +m[3] : 1; resto = m[4]; }
    else if ((m = s.match(/^(\d{1,2})[-/.](\d{1,2})[-/.](\d{4}|\d{2})(?!\d)(.*)$/))) { a = +m[3] < 100 ? 2000 + +m[3] : +m[3]; me = mdy ? +m[1] : +m[2]; g = mdy ? +m[2] : +m[1]; resto = m[4]; }
    else if ((m = s.match(/^(\d{1,2})[-/](\d{4})$/))) { a = +m[2]; me = +m[1]; g = 1; resto = ""; }
    else if ((m = s.match(/^(20\d{2})(\d{2})(\d{2})(?!\d)(.*)$/))) { a = +m[1]; me = +m[2]; g = +m[3]; resto = m[4]; }
    else return null;
    if (a < 1990 || a > 2100 || me < 1 || me > 12 || g < 1 || g > giorniDi(a, me)) return null;
    let min = 0; const h = (x) => { const k = String(x).trim().match(/^T?[\s:,]*(\d{1,2})[:.](\d{2})(?:[:.](\d{2})(?:[.,]\d+)?)?\s*(AM|PM)?\s*(?:Z|UTC|[+-]\d{2}:?\d{2})?$/i); if (!k || +k[1] > 24 || +k[2] > 59 || +(k[3] || 0) > 59) return null; const o = k[4] ? (+k[1] % 12) + (/pm/i.test(k[4]) ? 12 : 0) : +k[1]; return o * 60 + +k[2] + +(k[3] || 0) / 60; };
    if (resto && resto.trim()) { min = h(resto); if (min === null) return null; } else if (ora !== undefined && ora !== null && String(ora).trim() !== "") { min = /^\d{1,2}$/.test(String(ora).trim()) && +ora <= 24 ? +ora * 60 : h(ora); if (min === null) return null; }
    return Date.UTC(a, me - 1, g) / 60000 + min;
  }
  // una colonna di testi → numeri (NaN = manca). Con virgole decimali il punto è delle migliaia, se è sempre seguito da tre cifre
  function colonna(celle, sep, avvisi, nome) {
    const p = celle.map((x) => String(x === undefined || x === null ? "" : x).replace(/[\s\u00a0'’]/g, "").replace(/^[−–]/, "-").replace(/(kwh|kw|wh|w|°c|k|%|m3\/h|m³\/h|l\/min)$/i, ""));
    let vir = 0, conPunto = 0, puntoMig = 0, insieme = 0, virMig = 0;
    for (const x of p) { const v = x.includes(","), q = x.includes("."); if (v && q) insieme += x.lastIndexOf(",") > x.lastIndexOf(".") ? 1 : -1; else if (v) { vir++; if (/^-?[1-9]\d{0,2}(,\d{3})+$/.test(x)) virMig++; } else if (q) { conPunto++; if (/^-?[1-9]\d{0,2}(\.\d{3})+$/.test(x)) puntoMig++; } }
    let virgola = insieme > 0 || (insieme === 0 && vir > 0), misti = false;
    if (insieme < 0) virgola = false;
    if (virgola && conPunto && puntoMig < conPunto) { misti = true; if (avvisi) avvisi.push(`Nella colonna «${nome}» ci sono decimali con la virgola e con il punto: li ho letti tutti e due come decimali.`); }
    const migInglesi = !virgola && insieme < 0;
    return Float64Array.from(p, (x) => {
      if (!x) return NaN;
      if (misti) x = x.replace(",", "."); else if (virgola) x = x.replace(/\./g, "").replace(",", "."); else if (migInglesi || virMig) x = x.replace(/,/g, ""); else if ((x.match(/\./g) || []).length > 1) x = x.replace(/\./g, "");
      return /^[-+]?(\d+\.?\d*|\.\d+)(e[-+]?\d+)?$/i.test(x) ? Number(x) : NaN;
    });
  }
  const norma = (c) => String(c || "").replace(/[Δ∆]/g, " delta ").normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
  // che cosa c'è in una colonna, dal titolo normalizzato
  function tipoColonna(n) {
    const u = /\b(mwh|kwh|wh|mw|kw|w)[etf]?\b/.test(n), el = /elett|electr|assorb|\bel\b|\bk?wh?e\b|compress/.test(n);
    if (/costo|prezzo|euro|\bcop\b|\beer\b|reattiv|immiss/.test(n)) return null;
    if (/portata|flow rate|\bm3 h\b|\bmc h\b|\bl h\b|\bl min\b|\bl s\b|\blpm\b/.test(n)) return "portata";
    if (/umidit|humid|\bur\b|\brh\b/.test(n)) return "ur";
    if (!el && /\bk?wh?[tf]\b|\bterm|therm|frigor|calore|heat|cooling|energia resa|potenza resa/.test(n) && !/temp/.test(n)) return "qt";
    if (el || u) return "el";
    if (/delta|\bdt\b|salto/.test(n)) return "dt";
    if (/estern|outdoor|outside|\bt ?ext?\b|\bte\b|\btae\b|sorgente|falda/.test(n)) return "te";
    if (/mandata|supply|leaving|flow|uscita|\blwt\b|\btm\b/.test(n)) return "tm";
    if (/ritorno|return|entering|ingresso|\bewt\b|\btr\b/.test(n)) return "tr";
    if (/\bm3\b|\bmc\b|volume/.test(n)) return "vol";
    return /consumo|prelievo|energia|potenza|power|energy|attiva/.test(n) ? "el" : null;
  }
  const unitaEnergia = (n) => { const m = n.match(/\b(mwh|kwh|wh|mw|kw|w|gj|mcal)[etf]?\b/); return m ? { f: { mwh: 1000, kwh: 1, wh: 0.001, mw: 1000, kw: 1, w: 0.001, gj: 277.778, mcal: 1.163 }[m[1]], potenza: /w$/.test(m[1]) } : null; };
  const unitaPortata = (n) => (/\bl min\b|\blpm\b/.test(n) ? 0.06 : /\bl h\b/.test(n) ? 0.001 : /\bl s\b/.test(n) ? 3.6 : 1);
  // testo CSV → { t: [minuti civili], passo [min], n, col: { el, qt: energia per riga [kWh]; portata [m³/h]; vol [m³]; tm, tr, dt, te [°C, K]; ur [%] }, nomi, avvisi, scartate }
  function leggiTabella(testo, o = {}) {
    const { righe, sep } = dividi(testo), avvisi = [], dataIn = (r) => { for (let c = 0; c < Math.min(5, r.length); c++) if (istante(r[c]) !== null || istante(r[c], null, true) !== null) return c; return -1; };
    const i0 = righe.slice(0, 80).findIndex((r) => dataIn(r) >= 0); if (i0 < 0) throw new Error("non trovo una colonna con le date: servono scritte come 31/01/2026 08:15 oppure 2026-01-31 08:15");
    const iD = dataIn(righe[i0]); let corpo = righe.slice(i0), testa = i0 ? righe[i0 - 1] : [];
    if (testa.filter((x) => x).length < 2) testa = [];
    if (i0 > 1 && testa.length && righe[i0 - 2].length === testa.length && testa.every((x) => !x || /^[[(]?\s*([mk]?wh?[etf]?|°\s?[cf]|k|%|-|l\/(min|h|s)|m[3³c](\/h)?|hh?[:.]mm.*|[dgmya/]{6,10}.*)\s*[\])]?$/i.test(x)) && righe[i0 - 2].filter((x) => x).length > 1) testa = testa.map((x, i) => `${righe[i0 - 2][i]} ${x}`);
    // separatore «,» e decimali con la virgola senza virgolette: le colonne sono spezzate in due
    if (sep === "," && testa.length > 1 && corpo.slice(0, 50).every((r) => r.length === 2 * testa.length - 1) && iD === 0) { corpo = corpo.map((r) => r.length === 2 * testa.length - 1 ? [r[0], ...testa.slice(1).map((_, i) => `${r[1 + 2 * i]}.${r[2 + 2 * i]}`)] : r); avvisi.push("Separatore e decimali sono tutti e due virgole: ho riunito le cifre a coppie. Controlla i numeri."); }
    const nomi = testa.map(norma), largo = corpo.slice(0, 200).reduce((m, r) => Math.max(m, r.length), 0), altre = [...Array(largo).keys()].filter((c) => c !== iD);
    const conOra = corpo.slice(0, 300).some((r) => /\d[:.]\d{2}/.test(String(r[iD] || "").replace(/^\S+/, "")) || /T\d/.test(r[iD] || ""));
    const iO = conOra ? undefined : altre.find((c) => /^(ora|orario|time|hour|hh mm)( |$)/.test(nomi[c] || "") || (c === iD + 1 && corpo.slice(0, 30).every((r) => /^\d{1,2}[:.]\d{2}([:.]\d{2})?$/.test(r[c] || "") && (r[c] || "").includes(":"))));
    // mese prima del giorno solo se il file lo prova (seconda cifra oltre 12 e mai la prima)
    let primo = 0, secondo = 0; for (const r of corpo) { const m = String(r[iD] || "").match(/^(\d{1,2})[-/.](\d{1,2})[-/.]\d{2,4}/); if (m) { if (+m[1] > 12) primo++; if (+m[2] > 12) secondo++; } }
    const mdy = secondo > 0 && primo === 0; if (mdy) avvisi.push("Le date hanno il mese prima del giorno: le ho lette così.");
    let t = corpo.map((r) => istante(r[iD], iO === undefined ? null : r[iO], mdy)), buone = []; t.forEach((x, i) => { if (x !== null) buone.push(i); });
    const scartate = t.length - buone.length; if (buone.length < (o.minimo || 2)) throw new Error("troppe poche righe con una data leggibile");
    let giu = 0; for (let i = 1; i < buone.length; i++) if (t[buone[i]] < t[buone[i - 1]]) giu++;
    if (giu > 0.5 * buone.length) { buone.reverse(); giu = 0; for (let i = 1; i < buone.length; i++) if (t[buone[i]] < t[buone[i - 1]]) giu++; }
    let indietro = false; for (let i = 1; i < buone.length; i++) if (t[buone[i]] < t[buone[i - 1]] - 60) indietro = true;      // un'ora indietro = ritorno all'ora solare
    if (indietro || giu > 2) { buone.sort((a, b) => t[a] - t[b]); avvisi.push("Le righe non erano in ordine di tempo: le ho ordinate."); }
    corpo = buone.map((i) => corpo[i]); t = Float64Array.from(buone, (i) => t[i]);
    const salti = []; for (let i = 1; i < t.length; i++) if (t[i] > t[i - 1]) salti.push(t[i] - t[i - 1]); const passo = passoDi(salti);
    if (scartate) avvisi.push(`${fmt(scartate)} ${scartate === 1 ? "riga saltata" : "righe saltate"}: data mancante o impossibile.`);
    const dove = {}, col = {}, liberi = altre.filter((c) => c !== iO); let senza = !testa.length;
    if (!senza) for (const c of liberi) { const k = tipoColonna(nomi[c] || ""); if (!k) continue; if (dove[k] !== undefined) avvisi.push(`Più colonne per la stessa grandezza: uso «${testa[dove[k]]}» e lascio «${testa[c]}».`); else dove[k] = c; }
    if (senza) { const ordine = o.ordine || ["el", "qt", "te"], num = liberi.filter((c) => corpo.slice(0, 50).some((r) => fin(colonna([r[c]], sep)[0]))); num.slice(0, ordine.length).forEach((c, i) => { dove[ordine[i]] = c; }); avvisi.push(`Il file non ha i titoli delle colonne: le ho lette nell'ordine data, ${ordine.slice(0, num.length).map((k) => NOMI_COL[k]).join(", ")}.`); }
    for (const [k, c] of Object.entries(dove)) {
      const nome = testa[c] || NOMI_COL[k]; let v = colonna(corpo.map((r) => r[c]), sep, avvisi, nome); if (!v.some(fin)) { avvisi.push(`La colonna «${nome}» non contiene numeri leggibili.`); continue; }
      if (k === "portata") { const f = unitaPortata(nomi[c] || ""); v = v.map((x) => x * f); }
      if (k === "vol" && /litri|\bl\b/.test(nomi[c] || "") && !/m3|mc/.test(nomi[c] || "")) v = v.map((x) => x / 1000);
      if (k === "el" || k === "qt") {
        let u = unitaEnergia(nomi[c] || ""); if (!u) { u = { f: 1, potenza: !!o.potenza }; if (o.potenza && quant(v, 0.9) > 60) { u.f = 0.001; avvisi.push(`«${nome}» non dice l'unità: dai valori sembrano watt.`); } else avvisi.push(`«${nome}» non dice l'unità: l'ho letta in ${u.potenza ? "kW" : "kWh"}.`); }
        if (!u.potenza && progressiva(v, nomi[c] || "")) { const w = new Float64Array(v.length).fill(NaN); let p = NaN; v.forEach((x, i) => { if (!fin(x)) return; if (fin(p) && x >= p) w[i] = x - p; p = x; }); v = w; avvisi.push(`«${nome}» è una lettura progressiva: ho usato le differenze fra una riga e l'altra.`); }
        const f = u.f * (u.potenza ? passo / 60 : 1); v = v.map((x) => x * f);
      }
      col[k] = v;
    }
    if (!Object.keys(col).length) throw new Error("non riconosco nessuna colonna: scrivi nei titoli le grandezze, per esempio «Potenza elettrica [kW]», «Mandata [°C]»");
    return { t, n: t.length, passo, col, nomi: Object.fromEntries(Object.entries(dove).map(([k, c]) => [k, testa[c] || NOMI_COL[k]])), avvisi, scartate };
  }
  // passo dei dati: la differenza più frequente; se gli orari ballano, la mediana
  function passoDi(salti) {
    if (!salti.length) return 1440; const k = new Map(); for (const x of salti) { const y = Math.round(x * 60); k.set(y, (k.get(y) || 0) + 1); }
    const [s, n] = [...k].reduce((a, b) => (b[1] > a[1] || (b[1] === a[1] && b[0] < a[0]) ? b : a)); return n >= 0.3 * salti.length ? s / 60 : quant(salti, 0.5);
  }
  const NOMI_COL = { el: "energia o potenza elettrica", qt: "energia o potenza termica", portata: "portata", vol: "metri cubi", tm: "mandata", tr: "ritorno", dt: "salto d'acqua", te: "temperatura esterna", ur: "umidità" };
  // contatore che sale sempre: dal titolo, o da molte righe crescenti con passi piccoli rispetto alla lettura
  function progressiva(v, nome) {
    const x = Array.from(v).filter(fin), n = x.length; if (n < 3) return false; for (let i = 1; i < n; i++) if (x[i] < x[i - 1]) return false;
    return x[n - 1] > x[0] && (/lettura|contator|progress|totalizz|cumul/.test(nome) || (n >= 30 && (x[n - 1] - x[0]) / (n - 1) < 0.2 * quant(x, 0.5)));
  }
  async function testoDi(file) {
    if (file.testo !== undefined) return file.testo;
    const b = file.byte || (await (file.size > 60e6 ? Promise.reject(new Error("il file supera 60 MB")) : file.arrayBuffer().then((a) => new Uint8Array(a))));
    if (!b.length) throw new Error("il file è vuoto");
    if (b[0] === 0x50 && b[1] === 0x4b) throw new Error("qui si legge solo il CSV: apri il foglio di calcolo e salvalo come CSV");
    if (b[0] === 0xd0 && b[1] === 0xcf) throw new Error("il vecchio formato .xls non si legge: salvalo come CSV");
    if (b[0] === 0xff && b[1] === 0xfe) return new TextDecoder("utf-16le").decode(b);
    try { return new TextDecoder("utf-8", { fatal: true }).decode(b); } catch (e) { return new TextDecoder("windows-1252").decode(b); }
  }
  const trovate = (d) => Object.keys(d.col).map((k) => NOMI_COL[k]).join(", ");
  const passoTesto = (p) => (p === 1 ? "ogni minuto" : p === 1440 ? "al giorno" : p === 60 ? "all'ora" : p < 1 ? `ogni ${fmt(p * 60)} secondi` : p < 60 ? `ogni ${fmt(p)} minuti` : p < 1440 ? `ogni ${fmt(p / 60, p % 60 ? 1 : 0)} ore` : `ogni ${fmt(p / 1440)} giorni`);
  const esitoTabella = (d) => `${fmt(d.n)} righe, una ${passoTesto(d.passo)}, dal ${dataMin(d.t[0])} al ${dataMin(d.t[d.n - 1])}; colonne: ${trovate(d)}${d.avvisi.length ? `. ${d.avvisi.join(" ").replace(/\.$/, "")}` : ""}`;
  async function leggiMisure(file) {
    const d = leggiTabella(await testoDi(file), { ordine: ["el", "qt", "te"] });
    if (!d.col.el) throw new Error("manca la colonna dell'elettricità (kWh o kW)");
    if (!d.col.qt && !((d.col.portata || d.col.vol) && (d.col.dt || (d.col.tm && d.col.tr)))) throw new Error("manca il calore: serve una colonna di kWh termici, oppure portata, mandata e ritorno");
    return { ...d, esito: esitoTabella(d) };
  }
  async function leggiMinuti(file) {
    const d = leggiTabella(await testoDi(file), { ordine: ["el", "te"], potenza: true, minimo: 10 }); if (!d.col.el) throw new Error("manca la colonna della potenza elettrica (kW, W o kWh)");
    if (d.passo > 60) throw new Error("i dati sono più radi di un'ora: per contare le accensioni servono registrazioni al minuto"); return { ...d, esito: esitoTabella(d) };
  }

  // ================================================================== 57. resa dai contatori
  // righe: [{ E [kWh], Q [kWh] oppure V [m³] e dt [K], te, tw, nome }]; freddo; strumenti { eT [K], eQ, eP, eC (relativi) }; attesa(te, tw) → resa o null
  function resaContatori(righe, o) {
    let E = 0, Q = 0, V = 0, Ec = 0, Qc = 0, Eatt = 0, piccoli = 0, scartate = 0, strane = 0; const buone = [], daAcqua = righe.some((r) => !fin(r.Q) && fin(r.V));
    for (const r of righe) {
      const q = fin(r.Q) ? r.Q : o.cw * r.V * r.dt; if (!(r.E >= 0) || !fin(q) || (r.E === 0 && q === 0)) { scartate++; continue; }
      E += r.E; Q += q; if (!fin(r.Q)) { V += r.V; if (Math.abs(r.dt) < 1) piccoli++; }
      const a = fin(r.te) && fin(r.tw) && r.E > 0 && (o.freddo ? r.te - r.tw : r.tw - r.te) >= 3 ? o.attesa(r.te, r.tw) : null; if (a === null && fin(r.te) && fin(r.tw)) strane++; if (a) { Ec += r.E; Qc += q; Eatt += Math.max(0, q) / a; }
      buone.push({ ...r, q, resa: r.E > 0 ? q / r.E : null, att: a });
    }
    if (!(E > 0) || !(Q > 0)) return null;
    // le sonde sbagliano sempre dalla stessa parte: l'errore sul salto non si riduce sommando molte righe
    const dtMedio = daAcqua && V > 0 ? Math.abs(Q / (o.cw * V)) : null, inc = daAcqua ? B.incertezza(dtMedio, o.eT, o.eQ, o.eP) : Math.hypot(o.eC, o.eP), attesa = Eatt > 0 ? Qc / Eatt : null;
    return { E, Q, resa: Q / E, inc, dtMedio, attesa, rapporto: attesa ? Qc / Ec / attesa : null, coperta: Ec / E, buone, piccoli, scartate, strane };
  }
  const CLASSI_T = [-5, 0, 5, 10, 15, 20, 25, 30, 35];
  const nomeClasse = (i) => (i === 0 ? `sotto ${fmt(CLASSI_T[0])}` : i === CLASSI_T.length ? `oltre ${CLASSI_T[i - 1]}` : `da ${fmt(CLASSI_T[i - 1])} a ${fmt(CLASSI_T[i])}`), classeT = (t) => { const i = CLASSI_T.findIndex((a) => t < a); return i < 0 ? CLASSI_T.length : i; };
  // righe del file → un record al giorno (somme di kWh, temperature medie pesate sull'elettricità)
  function giornalieri(d, freddo) {
    const c = d.col, g = new Map(), verso = freddo ? -1 : 1, ore = d.passo / 60;
    for (let i = 0; i < d.n; i++) {
      const E = c.el[i], dt = c.dt ? c.dt[i] : c.tm && c.tr ? verso * (c.tm[i] - c.tr[i]) : NaN, V = c.vol ? c.vol[i] : c.portata ? c.portata[i] * ore : NaN, misQ = c.qt ? c.qt[i] : NaN, k = Math.floor(d.t[i] / 1440);
      if (!fin(E) || (c.qt ? !fin(misQ) : !fin(dt) || !fin(V))) continue;
      let r = g.get(k); if (!r) { r = { E: 0, Q: 0, V: 0, VdT: 0, st: 0, pt: 0, sw: 0, pw: 0, k }; g.set(k, r); }
      r.E += E; if (c.qt) r.Q += misQ; else { r.V += V; r.VdT += V * dt; }
      if (c.te && fin(c.te[i])) { r.st += E * c.te[i]; r.pt += E; } if (c.tm && fin(c.tm[i])) { r.sw += E * c.tm[i]; r.pw += E; }
    }
    return [...g.values()].sort((a, b) => a.k - b.k).map((r) => ({ E: r.E, Q: c.qt ? r.Q : NaN, V: c.qt ? NaN : r.V, dt: r.V > 0 ? r.VdT / r.V : 0, te: r.pt > 0 ? r.st / r.pt : NaN, tw: r.pw > 0 ? r.sw / r.pw : NaN, nome: dataMin(r.k * 1440) }));
  }
  const col = (k, et, min, max, dec, o = {}) => ({ k, et, tipo: "num", min, max, dec, ...o }), QUANDO = { k: "quando", et: "Periodo", tipo: "testo" };
  const resa57 = {
    n: 57, id: "resa", titolo: "Resa dai contatori", clima: false,
    domanda: "Quanto calore o quanto freddo dà davvero la macchina per ogni kWh elettrico, con quale incertezza e se è quanto ci si aspetta.",
    gruppi: [
      { titolo: "Che cosa misuri", campi: [S("modo", "La macchina sta facendo", [["caldo", "Caldo (COP)"], ["freddo", "Freddo (EER)"]], "caldo"), S("dati", "Da dove vengono i dati", [["contatori", "Due contatori, in kWh"], ["acqua", "Contatore, acqua e salto"], ["file", "Un file CSV"]], "contatori"),
        F("file", "File con le misure (CSV)", leggiMisure, { accetta: ".csv,.txt", se: (v) => v.dati === "file", aiuto: "Una riga per intervallo." })], nota: "Nel file servono una colonna con la data, una di kWh o kW elettrici e poi i kWh termici, oppure portata, mandata e ritorno. La temperatura esterna serve per il confronto con l'atteso. Il file non esce dal tuo computer." },
      { titolo: "Letture", se: (v) => v.dati !== "file", nota: "Una riga per mese, settimana o giorno. Le temperature sono facoltative: senza, manca solo il confronto con l'atteso.", campi: [
        R("contatori", "Letture dei due contatori", [QUANDO, col("el", "Elettrici [kWh]", 0, 1e8, 1), col("ter", "Calore o freddo [kWh]", 0, 1e9, 1), col("te", "T esterna [°C]", -30, 50, 1, { facoltativo: true }), col("tw", "T mandata [°C]", -15, 90, 1, { facoltativo: true })],
          [["gennaio", 1480, 4350, 2.5, 43], ["febbraio", 1190, 3700, 4.5, 41], ["marzo", 760, 2620, 9, 37], ["aprile", 350, 1310, 13, 33]], { se: (v) => v.dati === "contatori" }),
        R("letture", "Elettricità, acqua e salto", [QUANDO, col("el", "Elettrici [kWh]", 0, 1e8, 1), col("m3", "Acqua passata [m³]", 0, 1e8, 1), col("dt", "Salto medio [K]", 0, 40, 2), col("te", "T esterna [°C]", -30, 50, 1, { facoltativo: true }), col("tw", "T mandata [°C]", -15, 90, 1, { facoltativo: true })],
          [["gennaio", 1480, 820, 4.55, 2.5, 43], ["febbraio", 1190, 740, 4.3, 4.5, 41]], { se: (v) => v.dati === "acqua" })] },
      { titolo: "Precisione degli strumenti", nota: "Guarda la classe scritta sugli strumenti. I valori di partenza sono ipotesi.", campi: [N("e_el", "Contatore elettrico ± [%]", 1, 0, 20, 1), N("e_cal", "Contatore di calore o di freddo ± [%]", 5, 0, 50, 1, { se: (v) => v.dati !== "acqua" }), N("e_sonda", "Ciascuna sonda di temperatura ± [K]", 0.2, 0, 5, 2, { se: (v) => v.dati !== "contatori" }), N("e_port", "Misuratore di portata ± [%]", 3, 0, 50, 1, { se: (v) => v.dati !== "contatori" }),
        N("cw", "Calore del fluido [kWh/(m³·K)]", 1.163, 0.8, 1.2, 3, { se: (v) => v.dati !== "contatori", aiuto: "1,163 per l'acqua; con il glicole prendilo dalla sua scheda." })] },
      { titolo: "Dati di targa per il confronto", campi: [S("fonte", "La macchina scambia con", [["aria", "Aria esterna"], ["acqua", "Acqua o terreno"]], "aria"), N("cop", "COP di targa", 4.3, 1.5, 9, 2, { se: (v) => v.modo === "caldo" }), N("cop_ts", "con aria o acqua a [°C]", 7, -25, 30, 1, { se: (v) => v.modo === "caldo" }), N("cop_tw", "e mandata a [°C]", 35, 20, 80, 1, { se: (v) => v.modo === "caldo" }),
        N("eer", "EER di targa", 3.1, 1.2, 12, 2, { se: (v) => v.modo === "freddo" }), N("eer_ts", "con aria o acqua a [°C]", 35, 10, 50, 1, { se: (v) => v.modo === "freddo" }), N("eer_tw", "e acqua fredda a [°C]", 7, -15, 20, 1, { se: (v) => v.modo === "freddo" })] },
      { titolo: "Costo (facoltativo)", campi: [N("prezzo", "Prezzo dell'elettricità [€/kWh]", null, 0, 5, 3, { facoltativo: true }), N("quota_fissa", "Quota fissa del periodo [€]", null, 0, 1e7, 0, { facoltativo: true }), N("altro", "Costo del calore da un'altra fonte [€/kWh]", null, 0, 5, 3, { facoltativo: true, aiuto: "Per esempio caldaia o teleriscaldamento, rendimento compreso." })] },
    ],
    calcola(v) {
      const freddo = v.modo === "freddo", file = v.dati === "file", d = v.file; if (file && !d) return { errore: "Scegli un file CSV con le misure, oppure scrivi le letture a mano." };
      if (!freddo && v.cop_tw < v.cop_ts + 5) return { errore: "Dati di targa: la mandata deve superare di almeno 5 °C l'aria o l'acqua da cui la macchina prende il calore." };
      if (freddo && v.eer_ts < v.eer_tw + 5) return { errore: "Dati di targa: l'acqua fredda deve stare almeno 5 °C sotto l'aria o l'acqua a cui la macchina cede il calore." };
      const m = freddo ? B.frigo({ eer: v.eer, ts: v.eer_ts, tw: v.eer_tw, fonte: v.fonte }) : B.pompa({ cop: v.cop, ts: v.cop_ts, tw: v.cop_tw, fonte: v.fonte }), resaM = freddo ? m.eer : m.cop;
      const nc = (x) => (x === null ? NaN : x), righe = file ? giornalieri(d, freddo) : v.dati === "contatori" ? v.contatori.map((r) => ({ E: r.el, Q: r.ter, te: nc(r.te), tw: nc(r.tw), nome: r.quando })) : v.letture.map((r) => ({ E: r.el, Q: NaN, V: r.m3, dt: r.dt, te: nc(r.te), tw: nc(r.tw), nome: r.quando }));
      if (!righe.length) return { errore: file ? "Nel file nessun giorno ha insieme elettricità e calore." : "Scrivi almeno una riga di letture." };
      const x = resaContatori(righe, { freddo, cw: v.cw, eT: v.e_sonda, eQ: v.e_port / 100, eP: v.e_el / 100, eC: v.e_cal / 100, attesa: resaM });
      if (!x) return { errore: "Servono kWh elettrici e kWh di calore o di freddo maggiori di zero. Se il salto risulta negativo, controlla di non aver scambiato mandata e ritorno o caldo e freddo." };
      const sigla = freddo ? "EER" : "COP", che = freddo ? "freddo" : "calore", basso = x.resa * (1 - x.inc), alto = x.resa * (1 + x.inc), sc = x.rapporto === null ? null : 100 * (x.rapporto - 1), largo = x.rapporto === null ? null : 100 * Math.hypot(x.inc, 0.1);
      const limite = Math.max(...x.buone.filter((r) => fin(r.te) && fin(r.tw)).map((r) => (freddo ? (r.te - r.tw > 1 ? (r.tw + K0) / (r.te - r.tw) : Infinity) : r.tw - r.te > 1 ? (r.tw + K0) / (r.tw - r.te) : Infinity)), -Infinity);
      const classi = CLASSI_T.concat(0).map(() => ({ E: 0, Q: 0, a: 0, n: 0 })); x.buone.forEach((r) => { if (!fin(r.te)) return; const c = classi[classeT(r.te)]; c.n++; c.E += r.E; c.Q += r.q; c.a += r.att ? Math.max(0, r.q) / r.att : NaN; });
      const giudizio = sc === null ? "" : Math.abs(sc) <= largo ? " È in linea con l'atteso, entro l'incertezza." : sc < 0 ? ` Rende ${il(-sc)} % meno dell'atteso.` : ` Rende ${il(sc)} % più dell'atteso: controlla gli strumenti e che cosa misura il contatore elettrico.`;
      const punti = x.buone.filter((r) => fin(r.te) && r.resa !== null && r.resa >= 0 && r.resa < 30), twm = media(punti.map((r) => r.tw).filter(fin)), t0 = Math.min(...punti.map((r) => r.te)), t1 = Math.max(...punti.map((r) => r.te)), linea = punti.length > 1 && fin(twm) && t1 > t0 ? [0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1].map((q) => t0 + q * (t1 - t0)) : [];
      const costi = v.prezzo !== null ? [{ v: (x.E * v.prezzo + (v.quota_fissa || 0)) / x.Q, dec: 3, u: "€/kWh", et: `costo del ${che}${v.quota_fissa ? " con la quota fissa" : ""}`, nota: v.quota_fissa ? `senza quota fissa ${fmt(x.E * v.prezzo / x.Q, 3)}` : undefined }, ...(v.altro > 0 ? [{ v: v.prezzo / v.altro, dec: 2, et: `${sigla} di pareggio con l'altra fonte`, nota: x.resa > v.prezzo / v.altro ? "la macchina conviene" : "la macchina non conviene" }] : [])] : [];
      return {
        frase: `${sigla} misurato: ${fmt(x.resa, 2)}, cioè fra ${fmt(basso, 2)} e ${fmt(alto, 2)} contando l'errore degli strumenti.${giudizio}`,
        cifre: [{ v: x.resa, dec: 2, et: `${sigla} del periodo`, nota: `± ${fmt(100 * x.inc, 1)} %` }, { v: x.E, u: "kWh", et: "elettrici" }, { v: x.Q, u: "kWh", et: `di ${che}`, nota: x.dtMedio ? `salto medio ${fmt(x.dtMedio, 1)} K` : undefined }, ...(x.attesa ? [{ v: x.attesa, dec: 2, et: `${sigla} atteso alle stesse temperature` }] : []), ...costi],
        avvisi: [...(x.resa > limite ? [{ testo: "La resa misurata supera il limite fisico del ciclo di Carnot a queste temperature: una misura è sbagliata, oppure il contatore elettrico non vede tutta la macchina.", grave: true }] : []),
          ...(x.dtMedio && x.dtMedio < 3 ? [{ testo: `Il salto medio è di soli ${fmt(x.dtMedio, 1)} K: gli errori delle sonde pesano ${il(100 * Math.SQRT2 * v.e_sonda / x.dtMedio)} %. Servono sonde accoppiate e più precise.`, grave: true }] : []),
          ...(x.piccoli ? [{ testo: `${fmt(x.piccoli)} ${x.piccoli === 1 ? "riga ha" : "righe hanno"} un salto sotto 1 K: restano nei totali, perché l'elettricità è stata consumata davvero, ma sono poco precise.` }] : []),
          ...(x.scartate ? [{ testo: `${fmt(x.scartate)} ${x.scartate === 1 ? "riga esclusa: manca" : "righe escluse: mancano"} l'elettricità o il calore.` }] : []), ...(x.strane ? [{ testo: `${fmt(x.strane)} ${x.strane === 1 ? "riga ha" : "righe hanno"} temperature che non vanno d'accordo con una macchina che fa ${che}: non entrano nel confronto.` }] : []), ...(sc !== null && sc < -largo ? [{ testo: "L'atteso non conta brina, accensioni ravvicinate e pompe, che insieme possono togliere il 10–15 %. Se lo scarto è più grande, guarda la temperatura dell'acqua, la portata e le accensioni." }] : []), ...(x.attesa && x.coperta < 0.95 ? [{ testo: `Il confronto con l'atteso usa solo le righe con le due temperature: ${il(100 * x.coperta)} % dell'elettricità.` }] : []), ...(!x.attesa ? [{ testo: "Aggiungi temperatura esterna e mandata per il confronto con l'atteso." }] : []), ...(file ? d.avvisi.map((testo) => ({ testo })) : [])],
        grafici: punti.length > 1 ? [{ titolo: `${sigla} ${file ? "di ogni giorno" : "di ogni riga"} e valore atteso`, tipo: "punti", x: [...punti.map((r) => r.te), ...linea], serie: [{ nome: "misurato", y: [...punti.map((r) => r.resa), ...linea.map(() => null)], colore: 1 }, ...(linea.length ? [{ nome: `atteso con mandata a ${fmt(twm)} °C`, y: [...punti.map(() => null), ...linea.map((t) => resaM(t, twm))], punti: false, colore: 2 }] : [])], assex: "temperatura esterna [°C]", assey: sigla, zero: false, decx: 1, decy: 2 }] : [],
        tabelle: [...(classi.some((c) => c.n) ? [{ titolo: "Resa per temperatura esterna", testa: ["T esterna [°C]", file ? "Giorni" : "Righe", "Elettrici [kWh]", `${freddo ? "Freddo" : "Calore"} [kWh]`, `${sigla} misurato`, `${sigla} atteso`], dec: [null, 0, 0, 0, 2, 2], righe: classi.map((c, i) => [nomeClasse(i), c.n, c.E, c.Q, c.E > 0 ? c.Q / c.E : null, c.a > 0 ? c.Q / c.a : null]).filter((r) => r[1]) }] : []),
          ...(!file ? [{ titolo: "Riga per riga", testa: ["Periodo", "Elettrici [kWh]", `${freddo ? "Freddo" : "Calore"} [kWh]`, `${sigla} misurato`, `${sigla} atteso`], dec: [null, 0, 0, 2, 2], righe: x.buone.map((r, i) => [String(r.nome || `riga ${i + 1}`), r.E, r.q, ver(r.resa), ver(r.att)]) }] : []),
          { titolo: "Da dove viene l'incertezza", testa: ["Strumento", "Errore sulla resa [%]"], dec: [null, 1], righe: [["Contatore elettrico", v.e_el], ...(x.dtMedio ? [["Due sonde sul salto medio", 100 * Math.SQRT2 * v.e_sonda / x.dtMedio], ["Portata", v.e_port]] : [["Contatore di calore o di freddo", v.e_cal]]), ["Insieme", 100 * x.inc]], nota: "Gli errori si sommano in quadratura. Quelli di calibrazione non si riducono allungando il periodo." }],
        ...(file ? { dati: { nome: "giorni", testa: ["Giorno", "kWh elettrici", `kWh di ${che}`, sigla, "T esterna media [°C]", "T mandata media [°C]"], righe: x.buone.map((r) => [r.nome, r.E, r.q, ver(r.resa), ver(r.te), ver(r.tw)]) } } : {}),
      };
    },
    metodo: ["Resa = somma dei kWh di calore o di freddo ÷ somma dei kWh elettrici. Non è la media delle rese orarie, che darebbe lo stesso peso alle ore vuote e a quelle piene.", "Con portata e salto: kWh = 1,163 · metri cubi · salto. Il calore tolto all'impianto durante gli sbrinamenti ha salto negativo e si sottrae.",
      "Incertezza = √[(√2 · errore di una sonda ÷ salto)² + portata² + elettricità²].", "L'atteso parte dal dato di targa e segue il ciclo di Carnot, con salti fissi fra i fluidi e gli scambiatori, alla temperatura esterna e alla mandata di ogni riga. Il confronto accetta, oltre all'errore degli strumenti, un 10 % di incertezza del modello (ipotesi di EuGEnio)."],
    limiti: ["Una temperatura media mensile nasconde i giorni estremi: l'atteso è più affidabile con righe giornaliere.", "L'atteso non toglie brina, accensioni ravvicinate e pompe: uno scarto fino al 10–15 % può venire da lì.", "Se i kWh elettrici sono ricavati dagli euro della bolletta e non letti sul contatore, la resa non è una misura."],
    fonti: [["Bilancio di energia e ciclo di Carnot", null]],
  };

  // ================================================================== 58 e 62. curva elettrica e temperatura
  // fflate serve solo per i fogli di calcolo: si carica dal sito quando l'utente ne sceglie uno
  const VERSIONE = nodo || !document.currentScript ? "" : new URL(document.currentScript.src, location.href).search; let zip = null;
  async function fogli(file) {
    if (radice.fflate || typeof document === "undefined" || !/\.(xlsx|ods)$/i.test(file.name || "")) return radice.fflate;
    if (!zip) zip = new Promise((ok, ko) => { const s = document.createElement("script"); s.src = `lib/fflate/fflate.js${VERSIONE}`; s.onload = () => ok(radice.fflate); s.onerror = () => { zip = null; ko(new Error("lettore dei fogli di calcolo non disponibile: salva la curva in CSV")); }; document.head.appendChild(s); });
    return zip;
  }
  async function leggiCurva(file) {
    const f = FIRMA(), c = CURVE(); if (!f) throw new Error("la pagina non ha caricato il modulo della firma energetica: ricaricala"); let guasto = null;
    if (c) try { const r = await c.leggiRighe(file, { fflate: await fogli(file) }), s = f.serieOraria(r.righe, r.passo); if (!s) throw new Error("nessun valore letto"); return { serie: s, passo: r.passo, avvisi: r.avvisi, esito: `${fmt(s.n / 24)} giorni, dal ${dataMin(s.inizio / 60000 + 60)} al ${dataMin((s.inizio + (s.n - 1) * ORA) / 60000)}, ${fmt(somma(Array.from(s.v).filter(fin)))} kWh${r.colonne.length > 1 ? `; uso la colonna «${r.colonna}»` : ""}` }; } catch (e) { guasto = e; }
    let d; try { d = leggiTabella(await testoDi(file), { ordine: ["el"], minimo: 10 }); } catch (e) { throw guasto || e; }
    if (!d.col.el) throw guasto || new Error("manca la colonna dei kWh"); if (d.passo > 1440) throw new Error("servono dati almeno giornalieri"); if (d.passo < 1440 && guasto) throw guasto;
    const righe = []; if (d.passo < 1440) for (let i = 0; i < d.n; i++) { const x = new Date(d.t[i] * 60000); righe.push({ a: x.getUTCFullYear(), mese: x.getUTCMonth() + 1, g: x.getUTCDate(), min: x.getUTCHours() * 60 + x.getUTCMinutes(), kwh: ver(d.col.el[i]) }); }
    const s = d.passo < 1440 ? f.serieOraria(righe, d.passo) : serieDaGiorni(f, Array.from(d.t, (t, i) => [Math.round(t / 1440), d.col.el[i]])); return { serie: s, passo: d.passo, avvisi: d.avvisi, esito: `${fmt(d.n)} righe, una ${passoTesto(d.passo)}, ${fmt(somma(Array.from(d.col.el).filter(fin)))} kWh` };
  }
  // [[giorno dal 1970, kWh]] → serie oraria piatta nel giorno (il passo resta segnato: niente lettura notturna)
  function serieDaGiorni(f, v) {
    const lim = (k) => { const d = new Date(k * GIORNO); return f.daCivile(d.getUTCFullYear(), d.getUTCMonth() + 1, d.getUTCDate(), 0); }, k0 = v.reduce((m, x) => Math.min(m, x[0]), Infinity), k1 = v.reduce((m, x) => Math.max(m, x[0]), -Infinity), inizio = lim(k0), n = Math.round((lim(k1 + 1) - inizio) / ORA), y = new Float64Array(n).fill(NaN);
    for (const [k, e] of v) { const a = Math.round((lim(k) - inizio) / ORA), b = Math.round((lim(k + 1) - inizio) / ORA); for (let i = a; i < b; i++) y[i] = e / (b - a); }
    return { inizio, n, v: y };
  }
  const meteoDi = (x) => ({ inizio: x.oreReali.base * ORA, t: x.serieReale.t });
  // pompa di calore nel giorno di media tm: calore, kWh, ore di marcia, COP. o = { picco, tProg, tZero, kw, cop, mandata }
  function macchinaGiorno(tm, o) {
    const q = o.picco * Math.max(0, (o.tZero - tm) / (o.tZero - o.tProg)), tw = B.curvaAcqua(tm, { mandata: o.mandata, tProgetto: o.tProg }), cop = B.pompa({ cop: o.cop, ts: 7, tw: 35 }).cop(tm, tw), cap = o.kw * B.potenzaRel(tm, tw), dato = Math.min(q, cap);
    return { calore: 24 * q, el: 24 * (dato / cop + q - dato), ore: cap > 0 ? 24 * dato / cap : 0, cop, tw };
  }
  // curva di esempio, inventata: una pompa di calore che scalda e raffresca con il meteo vero del comune; guasto = { da: 0–1, piu } per il calcolo 62
  const esempi = new WeakMap();
  function curvaEsempio(x, guasto) {
    const f = FIRMA(), M = meteoDi(x), chiave = guasto ? "g" : "n"; let c = esempi.get(M.t); if (!c) esempi.set(M.t, c = {}); if (c[chiave]) return c[chiave];
    const n = Math.min(M.t.length, 17520), i0 = M.t.length - n, v = new Float64Array(n), inizio = M.inizio + i0 * ORA; let tm = M.t[i0];
    for (let i = 0; i < n; i++) {
      const t = M.t[i0 + i]; if (fin(t)) tm += (t - tm) / 24; const ms = inizio + i * ORA, g = f.giornoLocale(ms), h = f.oraLocale(ms), r = macchinaGiorno(tm, { picco: 8, tProg: -5, tZero: 16, kw: 10, cop: 4.3, mandata: 45 });
      const p = guasto ? Math.max(0, Math.min(1, (i / n - guasto.da) * n / 720)) * guasto.piu : 0, strano = !guasto && caso(g + 500) > 0.985 ? 1.7 : 1;
      v[i] = 0.12 + (h >= 7 && h < 22 ? 0.06 : 0) + (r.el / 24 + Math.max(0, tm - 23) * 0.32) * (1 + p) * strano * (0.9 + 0.2 * caso(g)) * (0.92 + 0.16 * caso(i + 7));
    }
    return (c[chiave] = { serie: { inizio, n, v }, passo: 60, avvisi: [], esempio: true });
  }
  const AVVISO_ESEMPIO = { testo: "Stai vedendo una curva INVENTATA, costruita con il meteo del comune: serve solo da esempio. Scegli il tuo file per avere il tuo risultato.", grave: true };
  // firma giornaliera: modello a tratti di firma_energetica.js; una retta senza soglia si rilegge come caldo o freddo
  function adattaFirma(f, punti, uso) {
    const modello = { caldo: "risc", freddo: "raffr", tutto: "entrambi" }[uso] || "auto"; let F1 = f.adatta(punti, { modello });
    if (F1 && F1.modello === "retta") F1 = f.adatta(punti, { modello: F1.s < 0 ? "risc" : "raffr" }) || F1; return F1;
  }
  // serie { inizio, n, v }, meteo { inizio, t } → { gruppi: [{ g, nome, F, punti, strani }], kwh, caldo, freddo, giorni, notte [kW], scartati } oppure { errore }
  function firmaGiorni(serie, meteo, o = {}) {
    const f = FIRMA(); if (!f) return { errore: "La pagina non ha caricato il modulo della firma energetica: ricaricala." };
    const t = f.allineaMeteo(serie, meteo), sep = o.giorni === "separati", P = f.periodi(serie, t, { periodo: "giorno", giorni: sep ? "separati" : "insieme", sabato: "festivo" });
    if (P.punti.length < 30) return { errore: P.punti.length ? `Solo ${P.punti.length} ${P.punti.length === 1 ? "giorno ha" : "giorni hanno"} insieme consumi e meteo: ne servono almeno 30.` : "Le date della curva non cadono negli anni di meteo scelti: aumenta gli anni al passo 1 o usa una curva di un altro periodo." };
    const gruppi = []; for (const g of sep ? [0, 1] : [0]) {
      const punti = P.punti.filter((p) => p.g === g), F1 = punti.length > 8 ? adattaFirma(f, punti, o.uso) : null;
      if (!F1) return { errore: o.uso && o.uso !== "auto" ? "Con questi dati non si vede l'andamento che hai scelto: prova «Decidi dai dati»." : "I giorni sono troppo pochi o troppo uguali fra loro: serve una curva con giorni caldi e freddi." };
      punti.forEach((p) => { p.attesa = f.valore(F1, p.t) * p.ore; p.caldo = F1.sh !== null ? Math.max(0, F1.sh * (F1.th - p.t)) * p.ore : 0; p.freddo = F1.sc !== null ? Math.max(0, F1.sc * (p.t - F1.tc)) * p.ore : 0; });
      gruppi.push({ g, nome: sep ? (g ? "sabato e festivi" : "feriali") : "tutti i giorni", F: F1, punti, strani: f.lontani(punti, F1).map((i) => punti[i]) });
    }
    const tutti = gruppi.flatMap((g) => g.punti), F0 = gruppi[0].F, miti = new Set(tutti.filter((p) => (F0.th === null || p.t >= F0.th) && (F0.tc === null || p.t <= F0.tc)).map((p) => f.giornoLocale(p.da + 12 * ORA))), notte = [];
    if (o.passo <= 60) for (let i = 0; i < serie.n; i++) { const ms = serie.inizio + i * ORA; if (fin(serie.v[i]) && f.oraLocale(ms) < 5 && miti.has(f.giornoLocale(ms))) notte.push(serie.v[i]); }
    return { f, gruppi, tutti: tutti.sort((a, b) => a.da - b.da), giorni: tutti.length, kwh: somma(tutti.map((p) => p.e)), caldo: somma(tutti.map((p) => p.caldo)), freddo: somma(tutti.map((p) => p.freddo)), notte: notte.length >= 20 ? quant(notte, 0.5) : null, scartati: P.scartati };
  }
  const meseDi = (ms) => new Date(ms + 12 * ORA).getUTCMonth(), giornoTesto = (ms) => dataMin(ms / 60000 + 720);
  const CAMPI_CURVA = [F("curva", "Curva di carico", leggiCurva, { accetta: ".csv,.txt,.xlsx,.ods", aiuto: "Valori orari, a quarti d'ora o giornalieri." }), S("giorni", "Giorni", [["insieme", "Tutti insieme"], ["separati", "Feriali e festivi separati"]], "insieme")];
  const firma58 = {
    n: 58, id: "firma", titolo: "Consumi dalla sola curva elettrica", clima: true,
    domanda: "Quanta elettricità va nel caldo e quanta nel freddo, quanto è normale consumare con una certa temperatura e quali giorni sono fuori posto.",
    gruppi: [
      { titolo: "Curva elettrica", campi: [...CAMPI_CURVA, S("uso", "La macchina fa", [["auto", "Decidi dai dati"], ["caldo", "Solo caldo"], ["freddo", "Solo freddo"], ["tutto", "Caldo e freddo"]], "auto")], nota: "Meglio la curva del solo quadro della macchina. Con il contatore generale tutto ciò che non dipende dalla temperatura finisce nella base. Le date devono cadere negli anni di meteo scelti al passo 1. Il file non esce dal tuo computer." },
      { titolo: "Consumo normale della macchina (facoltativo)", nota: "Se scrivi quanto calore serve con il freddo di progetto (nell'esempio sono 8 kW), il conto aggiunge quanto dovrebbe consumare la macchina.", campi: [N("picco", "Calore con il freddo di progetto [kW]", null, 0.5, 5000, 1, { facoltativo: true }), N("t_prog", "T esterna di progetto [°C]", -5, -30, 10, 1), N("t_zero", "Sopra questa T non serve calore [°C]", 16, 11, 25, 1), N("kw", "Potenza di targa a 7/35 [kW]", 10, 0.5, 5000, 1), N("cop", "COP di targa a 7/35", 4.3, 1.5, 8, 2), N("mandata", "Acqua con il freddo di progetto [°C]", 45, 25, 75, 0), N("base", "Altri usi sulla stessa curva [kWh/giorno]", 3, 0, 1e6, 1)] },
      { titolo: "Freddo (facoltativo)", campi: [N("eer", "EER medio della macchina", null, 1, 12, 1, { facoltativo: true }), N("t_estate", "Media del giorno più caldo [°C]", 30, 20, 42, 1)] },
    ],
    calcola(v, x) {
      if (!FIRMA()) return { errore: "La pagina non ha caricato il modulo della firma energetica: ricaricala." };
      const d = v.curva || curvaEsempio(x), A = firmaGiorni(d.serie, meteoDi(x), { giorni: v.giorni, uso: v.uso, passo: d.passo }); if (A.errore) return { errore: A.errore };
      const { f, gruppi } = A, anno = 365.25 / A.giorni, F0 = gruppi[0].F, pc = (y) => 100 * y / A.kwh, base = A.kwh - A.caldo - A.freddo, quote = [A.caldo > 0 ? `${il(pc(A.caldo))} % va nel caldo` : "", A.freddo > 0 ? `${il(pc(A.freddo))} % nel freddo` : ""].filter(Boolean);
      const perMese = MESI.map(() => ({ n: 0, e: 0, c: 0, f: 0 })); A.tutti.forEach((p) => { const m = perMese[meseDi(p.da)]; m.n++; m.e += p.e; m.c += p.caldo; m.f += p.freddo; }); const gm = (i) => (perMese[i].n ? [31, 28.25, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][i] / perMese[i].n : NaN);
      const ts = A.tutti.map((p) => p.t), t0 = ts.reduce((a, b) => Math.min(a, b)), t1 = ts.reduce((a, b) => Math.max(a, b)), griglia = []; for (let t = Math.floor(t0); t <= Math.ceil(t1); t += 0.5) griglia.push(t);
      const mac = v.picco !== null ? (t) => macchinaGiorno(t, { picco: v.picco, tProg: v.t_prog, tZero: v.t_zero, kw: v.kw, cop: v.cop, mandata: v.mandata }) : null, atteso = (t) => mac(t).el + v.base;
      const classi = CLASSI_T.concat(0).map(() => ({ n: 0, e: 0, a: 0 })); if (mac) A.tutti.forEach((p) => { if (p.t < v.t_zero) { const c = classi[classeT(p.t)]; c.n++; c.e += p.e; c.a += atteso(p.t); } }); const mis = somma(classi.map((c) => c.e)), att = somma(classi.map((c) => c.a));
      const strani = gruppi.flatMap((g) => g.strani).sort((a, b) => Math.abs(b.e - b.attesa) - Math.abs(a.e - a.attesa)), sc = somma(gruppi.map((g) => (g.F.sc || 0) * g.punti.length)) / A.giorni, pFreddo = v.eer !== null && F0.tc !== null ? Math.max(0, sc * v.eer * (v.t_estate - F0.tc)) : null;
      const gradini = [-10, -5, 0, 5, 10, 15, 20, 25, 30, 35].filter((t) => t >= t0 - 2.5 && t <= t1 + 2.5), debole = gruppi.some((g) => g.F.r2 < 0.5);
      return {
        frase: quote.length ? `Su ${fmt(A.kwh * anno)} kWh l'anno, ${quote.join(" e ")}; il resto, ${fmt(pc(base))} %, non dipende dalla temperatura.` : `In questa curva non si vede un legame con la temperatura: i ${fmt(A.kwh * anno)} kWh l'anno sono tutti consumo di base.`,
        cifre: [{ v: A.kwh / A.giorni, dec: 1, u: "kWh/giorno", et: "in media", nota: `${fmt(A.giorni)} giorni letti` }, ...(A.caldo > 0 ? [{ v: A.caldo * anno, u: "kWh/anno", et: "per il caldo", nota: `comincia sotto ${fmt(F0.th, 1)} °C` }] : []), ...(A.freddo > 0 ? [{ v: A.freddo * anno, u: "kWh/anno", et: "per il freddo", nota: F0.tc !== null ? `comincia sopra ${fmt(F0.tc, 1)} °C` : undefined }] : []),
          ...(A.notte !== null ? [{ v: A.notte, dec: 2, u: "kW", et: "di notte, nei giorni miti", nota: `${fmt(A.notte * 8766)} kWh l'anno` }] : []), ...(mis > 0 && att > 0 ? [{ v: 100 * mis / att, u: "%", et: "del consumo normale della macchina", nota: "nei giorni in cui serve calore" }] : []), ...(pFreddo !== null ? [{ v: pFreddo, dec: 1, u: "kW", et: "di freddo nel giorno più caldo", nota: "media del giorno, non il picco" }] : [])].slice(0, 6),
        avvisi: [...(d.esempio ? [AVVISO_ESEMPIO] : []), ...(debole ? [{ testo: `La temperatura spiega solo ${il(100 * Math.min(...gruppi.map((g) => g.F.r2)))} % delle differenze fra i giorni: contano di più orari e usi. Prendi le quote come ordine di grandezza.`, grave: true }] : []),
          ...(mis > 1.3 * att && att > 0 ? [{ testo: "Il consumo è molto sopra quello normale. Guarda prima la temperatura dell'acqua, gli altri usi sulla stessa linea, la resistenza elettrica e le accensioni ravvicinate." }] : []), ...(A.notte !== null && A.notte * A.giorni * 24 > 0.25 * A.kwh ? [{ testo: "Il consumo di notte nei giorni miti è alto: qualcosa resta acceso anche senza richiesta di caldo o di freddo." }] : []),
          ...(A.giorni < 300 ? [{ testo: "La curva copre meno di un anno: i kWh l'anno sono riportati in proporzione e possono sbagliare molto." }] : []), ...d.avvisi.map((testo) => ({ testo }))],
        grafici: [{ titolo: "Consumo di ogni giorno e temperatura", tipo: "punti", x: [...ts, ...griglia], serie: [{ nome: "giorni misurati", y: [...A.tutti.map((p) => p.e), ...griglia.map(() => null)], colore: 2 }, ...gruppi.map((g, i) => ({ nome: gruppi.length > 1 ? `firma ${g.nome}` : "firma", y: [...ts.map(() => null), ...griglia.map((t) => 24 * f.valore(g.F, t))], punti: false, colore: i ? 3 : 1 })), ...(mac ? [{ nome: "normale per la macchina", y: [...ts.map(() => null), ...griglia.map((t) => (t <= v.t_zero ? atteso(t) : null))], punti: false, tratto: "6 4", colore: 5 }] : [])], assex: "temperatura media del giorno [°C]", assey: "kWh/giorno", decx: 1, decy: 1 },
          { titolo: "Dove va l'elettricità, mese per mese", tipo: "barre", x: MESI, serie: [{ nome: "base", y: perMese.map((m, i) => ver((m.e - m.c - m.f) * gm(i))), colore: 6 }, { nome: "caldo", y: perMese.map((m, i) => ver(m.c * gm(i))), colore: 1 }, { nome: "freddo", y: perMese.map((m, i) => ver(m.f * gm(i))), colore: 2 }], assey: "kWh/mese" }],
        tabelle: [{ titolo: "Quanto è normale consumare", testa: ["T media del giorno [°C]", ...gruppi.map((g) => `${gruppi.length > 1 ? `${g.nome[0].toUpperCase()}${g.nome.slice(1)}` : "Dalla tua curva"} [kWh/giorno]`), ...(mac ? ["Dalla macchina [kWh/giorno]", "Calore [kWh/giorno]", "Ore di marcia a piena potenza", "COP"] : [])], dec: [null, ...gruppi.map(() => 1), 1, 0, 1, 2], righe: gradini.map((t) => { const m = mac && t < v.t_zero ? mac(t) : null; return [fmt(t), ...gruppi.map((g) => 24 * f.valore(g.F, t)), ...(mac ? (m ? [m.el + v.base, m.calore, m.ore, m.cop] : [null, null, null, null]) : [])]; }), nota: "Scarto tipico di un giorno: " + gruppi.map((g) => `± ${fmt(24 * g.F.rmse, 1)} kWh`).join(" e ") + "." },
          ...(mac && mis > 0 ? [{ titolo: "Misurato contro normale", testa: ["T media del giorno [°C]", "Giorni", "Misurato [kWh]", "Normale [kWh]", "Rapporto [%]"], dec: [null, 0, 0, 0, 0], righe: classi.map((c, i) => [nomeClasse(i), c.n, c.e, c.a, c.a > 0 ? 100 * c.e / c.a : null]).filter((r) => r[1]), nota: "Uno scarto concentrato fra −5 e +5 °C fa pensare alla brina; uno uguale dappertutto all'acqua troppo calda o ad altri usi." }] : []),
          ...(strani.length ? [{ titolo: "Giorni fuori posto", testa: ["Giorno", "T media [°C]", "Consumo [kWh]", "Atteso [kWh]", "Scarto [%]"], dec: [null, 1, 1, 1, 0], righe: strani.slice(0, 15).map((p) => [giornoTesto(p.da), p.t, p.e, p.attesa, p.attesa > 0 ? 100 * (p.e / p.attesa - 1) : null]), nota: strani.length > 15 ? `I 15 più lontani su ${strani.length}.` : undefined }] : [])],
        dati: { nome: "giorni", testa: ["Giorno", "T media [°C]", "kWh", "kWh attesi", "di cui caldo", "di cui freddo"], righe: A.tutti.map((p) => [giornoTesto(p.da), p.t, p.e, p.attesa, p.caldo, p.freddo]) },
      };
    },
    metodo: ["Per ogni giorno completo: kWh misurati e temperatura media dello stesso giorno. La firma è una linea a tratti: base costante, più un tanto per ogni grado sotto la temperatura di inizio del caldo, più un tanto per ogni grado sopra quella di inizio del freddo. Le due temperature e le pendenze si trovano con i minimi quadrati.",
      "Caldo e freddo sono la parte sopra la base. Un giorno è fuori posto se sta oltre 3,5 volte la dispersione tipica, calcolata con la mediana.", "Consumo normale della macchina: il calore cresce in linea retta con il freddo, il COP segue il ciclo di Carnot tarato sulla targa, l'acqua segue la curva climatica; oltre la potenza della macchina lavora una resistenza.",
      "Potenza di freddo nel giorno più caldo = kW elettrici per grado · EER · gradi sopra l'inizio del freddo."],
    limiti: ["È una stima: non è una resa misurata. Ciò che è sempre acceso, per esempio il freddo di un centro di calcolo, finisce nella base.", "D'estate conta anche l'umidità dell'aria, che qui non entra.", "Il fotovoltaico che consuma sul posto, l'auto elettrica e l'acqua calda confondono la firma.", "Dai quarti d'ora non si possono contare le accensioni brevi."],
    fonti: [["Regressione a tratti e bilancio di energia", null]],
  };

  // ================================================================== 59. scheda del costruttore
  const CLIMI = { medio: -10, caldo: 2, freddo: -22 };
  const parziale = (te, tDes) => (te - 16) / (tDes - 16);          // Reg. (UE) 813/2013, allegato I
  const limiteCaldo = (te, tw) => (tw > te ? (tw + K0) / (tw - te) : Infinity), limiteFreddo = (te, tw) => (te > tw ? (tw + K0) / (te - tw) : Infinity);
  // più punti di catalogo → rendimento sul Carnot interpolato lungo il salto (acqua − sorgente) e costante fuori
  function tara(punti, fonte = "aria") {
    const p = punti.map((x) => ({ s: x.tw - x.te, eta: B.pompa({ cop: x.cop, ts: x.te, tw: x.tw, fonte }).eta })).sort((a, b) => a.s - b.s), q = []; for (const x of p) { const u = q[q.length - 1]; if (u && x.s - u.s < 1) { u.eta = (u.eta * u.n + x.eta) / (u.n + 1); u.n++; } else q.push({ ...x, n: 1 }); }
    const eta = (s) => { if (s <= q[0].s) return q[0].eta; for (let i = 1; i < q.length; i++) if (s <= q[i].s) return q[i - 1].eta + (q[i].eta - q[i - 1].eta) * (s - q[i - 1].s) / (q[i].s - q[i - 1].s); return q[q.length - 1].eta; };
    const a = fonte === "acqua" ? B.SALTI.evapAcqua : B.SALTI.evapAria; return { punti: q, eta, cop: (te, tw) => Math.max(1, Math.min(9, eta(tw - te) * B.carnotCaldo(te - a, tw + B.SALTI.condCaldo))) };
  }
  // che cos'è la potenza dichiarata in un punto a carico ridotto
  function leggiPunto(r, prated, tDes, tBiv) {
    const quota = parziale(r.te, tDes), serve = prated * quota, k = serve > 0 ? r.kw / serve : Infinity, tipo = serve <= 0 ? "fuori" : k > 1.1 ? (r.te <= tBiv ? "massima" : "minimo") : k < 0.9 ? "manca" : r.te <= tBiv ? "massima" : "ridotto";
    return { ...r, quota, serve, rapporto: k, cr: k > 1.1 && serve > 0 ? 1 / k : 1, tipo, limite: limiteCaldo(r.te, r.tw), eta: r.cop / limiteCaldo(r.te, r.tw) };
  }
  const TIPI = { massima: "potenza massima o quasi", minimo: "potenza minima: qui accende e spegne", ridotto: "carico ridotto, non è il massimo", manca: "meno di quanto serve: manca potenza", fuori: "fuori dalla stagione di prova" };
  const scheda59 = {
    n: 59, id: "scheda", titolo: "Leggi la scheda del costruttore", clima: false,
    domanda: "Che cosa vogliono dire i kW e i COP della scheda, se sono credibili e quanto rende la macchina alle tue temperature.",
    gruppi: [
      { titolo: "Dati a pieno carico", nota: "Il secondo punto corregge la stima lontano dal primo: scegline uno con aria fredda o acqua calda, per esempio −7/55.", campi: [S("fonte", "Prende il calore da", [["aria", "Aria"], ["acqua", "Acqua o terreno"]], "aria"), N("te1", "Punto 1: aria o sorgente [°C]", 7, -25, 30, 1), N("tw1", "Punto 1: acqua calda [°C]", 35, 20, 80, 1), N("kw1", "Punto 1: potenza [kW]", 8, 0.3, 5000, 2), N("cop1", "Punto 1: COP", 4.6, 1, 15, 2),
        N("te2", "Punto 2: aria o sorgente [°C]", -7, -25, 30, 1), N("tw2", "Punto 2: acqua calda [°C]", 55, 20, 80, 1), N("kw2", "Punto 2: potenza [kW]", 5.6, 0.3, 5000, 2, { facoltativo: true }), N("cop2", "Punto 2: COP", 2.05, 1, 15, 2, { facoltativo: true }), N("el1", "Elettricità assorbita al punto 1 [kW]", null, 0.05, 2000, 2, { facoltativo: true }), N("aux", "Pompe e ventilatori non compresi [kW]", null, 0, 500, 2, { facoltativo: true })] },
      { titolo: "Dati a carico ridotto (scheda ErP)", nota: "Nella scheda si chiamano Pdh e COPd. La potenza di progetto si chiama Prated o Pdesignh.", campi: [C("erp", "Ho i dati a carico ridotto", true), N("prated", "Potenza di progetto dichiarata [kW]", 7, 0.3, 5000, 2, { se: (v) => v.erp }), S("clima_prova", "Clima della prova", [["medio", "Medio (−10 °C)"], ["caldo", "Più caldo (+2 °C)"], ["freddo", "Più freddo (−22 °C)"]], "medio", { se: (v) => v.erp }), N("t_biv", "Temperatura bivalente [°C]", -7, -25, 12, 1, { se: (v) => v.erp }),
        R("punti", "Punti dichiarati", [col("te", "Aria [°C]", -25, 15, 1), col("tw", "Acqua [°C]", 18, 70, 1), col("kw", "Potenza Pdh [kW]", 0.1, 5000, 2), col("cop", "COPd", 0.8, 20, 2)], [[-7, 34, 6.2, 2.85], [2, 30, 3.8, 4.3], [7, 27, 2.5, 5.7], [12, 24, 2.7, 7.3]], { max: 10, se: (v) => v.erp })] },
      { titolo: "Freddo (facoltativo)", campi: [N("kwf", "Potenza frigorifera [kW]", 7.5, 0.3, 5000, 2, { facoltativo: true }), N("eer", "EER", 3.2, 0.5, 20, 2, { facoltativo: true }), N("tef", "con aria o acqua a [°C]", 35, 10, 50, 1), N("twf", "e acqua fredda a [°C]", 7, -15, 20, 1)] },
      { titolo: "Come la userai", campi: [N("tu", "Acqua che ti serve [°C]", 45, 25, 75, 0), C("silenzio", "I kW sono della versione silenziata", false)] },
    ],
    calcola(v) {
      if (v.tw1 <= v.te1 + 5 || (v.cop2 !== null && v.tw2 <= v.te2 + 5)) return { errore: "L'acqua calda deve superare di almeno 5 °C la sorgente, in tutti e due i punti." };
      if (v.eer !== null && v.tef <= v.twf + 5) return { errore: "Freddo: l'aria deve superare di almeno 5 °C l'acqua fredda." }; if (v.erp && !v.punti.length) return { errore: "Scrivi almeno un punto a carico ridotto, o togli la spunta." };
      const sol = [{ te: v.te1, tw: v.tw1, cop: v.cop1 }], due_ = v.cop2 !== null ? [...sol, { te: v.te2, tw: v.tw2, cop: v.cop2 }] : sol, uno = tara(sol, v.fonte), tar = tara(due_, v.fonte), tDes = CLIMI[v.clima_prova], erp = v.erp ? v.punti.map((r) => leggiPunto(r, v.prated, tDes, v.t_biv)) : [], rid = erp.length ? tara(erp.filter((r) => r.tw > r.te + 1).length ? erp.filter((r) => r.tw > r.te + 1) : sol, v.fonte) : null;
      const righe = [], metti = (che, esito, perche) => righe.push([che, esito, perche]), prova = (nome, resa, lim) => { const q = resa / lim; if (resa >= lim) metti(nome, "impossibile", `supera il limite di Carnot, che qui è ${fmt(lim, 1)}`); else if (q > 0.65) metti(nome, "sospetto", `è ${il(100 * q)} % del limite di Carnot: di solito si sta sotto il 65 %`); else metti(nome, "credibile", `è ${il(100 * q)} % del limite di Carnot (${fmt(lim, 1)})`); };
      due_.forEach((p, i) => prova(`COP ${fmt(p.cop, 2)} al punto ${i + 1}`, p.cop, limiteCaldo(p.te, p.tw))); erp.forEach((r) => { if (r.tw > r.te) prova(`COPd ${fmt(r.cop, 2)} a ${fmt(r.te)} °C`, r.cop, r.limite); }); if (v.eer !== null) prova(`EER ${fmt(v.eer, 2)}`, v.eer, limiteFreddo(v.tef, v.twf));
      if (v.cop2 !== null) { const s1 = v.tw1 - v.te1, s2 = v.tw2 - v.te2; if ((s2 > s1 + 3 && v.cop2 >= v.cop1) || (s1 > s2 + 3 && v.cop1 >= v.cop2)) metti("COP dei due punti", "sospetto", "il COP non scende dove il lavoro è più pesante: forse sono dati di prove diverse"); }
      if (v.eer !== null && v.eer > v.cop1 - 1) metti("EER e COP insieme", "da chiedere", "a parità di temperature l'EER vale circa il COP meno 1: qui è più alto, chiedi le condizioni delle due prove"); if (v.kwf !== null && v.kwf > v.kw1) metti("Potenza fredda oltre quella calda", "da chiedere", "in freddo la macchina di solito dà meno che in caldo");
      if (v.el1 !== null) { const k = v.kw1 / v.el1; metti("Potenza, COP ed elettricità", Math.abs(k / v.cop1 - 1) > 0.05 ? "sospetto" : "credibile", `${fmt(v.kw1, 2)} kW divisi per ${fmt(v.el1, 2)} kW fanno ${fmt(k, 2)}${Math.abs(k / v.cop1 - 1) > 0.05 ? ": uno dei due numeri comprende altro, per esempio pompe o ventilatori" : ""}`); }
      const netto = v.aux !== null ? v.kw1 / (v.kw1 / v.cop1 + v.aux) : null, gravi = righe.filter((r) => r[1] === "impossibile").length, sosp = righe.filter((r) => r[1] === "sospetto").length, parz = erp.filter((r) => r.tipo === "ridotto" || r.tipo === "minimo"), min = erp.filter((r) => r.tipo === "minimo"), c7 = tar.cop(-7, v.tu), ch = uno.cop(-7, v.tu);
      const domande = [v.kw2 === null && "Quanti kW massimi dà a −7 °C, con l'acqua che mi serve?", "Potenze e COP comprendono gli sbrinamenti?", "Il circolatore è compreso nell'elettricità?", "Qual è la potenza minima a 2 e a 7 °C?", erp.length && !erp.some((r) => r.tw >= 50) && v.tu >= 50 && "Quali sono i dati con acqua a 55 °C?", v.erp && v.t_biv > -5 && v.clima_prova === "medio" && `Sotto ${fmt(v.t_biv)} °C serve una resistenza: di quanti kW?`, v.silenzio && "Quali sono i kW e i decibel della versione normale?"].filter(Boolean);
      const T_ = [-15, -10, -7, -2, 2, 7, 12].filter((t) => t < v.tu - 5), pot = (t) => { if (v.kw2 === null || Math.abs(v.te2 - v.te1) < 3) return null; return Math.max(0, v.kw1 + (v.kw2 - v.kw1) * (t - v.te1) / (v.te2 - v.te1)); }, xs = [...erp].sort((a, b) => a.te - b.te);
      return {
        frase: gravi ? `${gravi === 1 ? "Un dato è fisicamente impossibile" : `${gravi} dati sono fisicamente impossibili`}: non usare la scheda prima di un chiarimento.` : parz.length ? `${parz.length} ${parz.length === 1 ? "potenza" : "potenze"} su ${erp.length} della scheda ErP ${parz.length === 1 ? "è" : "sono"} a carico ridotto: non ${parz.length === 1 ? "è la potenza massima" : "sono le potenze massime"} della macchina.` : sosp ? "La scheda ha dati sospetti: chiedi un chiarimento prima di usarla." : "I dati della scheda stanno insieme.",
        cifre: [{ v: c7, dec: 2, et: `COP stimato a −7 °C con acqua a ${fmt(v.tu)} °C`, nota: v.cop2 !== null ? `con il solo punto 1 sarebbe ${fmt(ch, 2)}` : "da un solo punto" }, { v: tar.cop(7, v.tu), dec: 2, et: `COP stimato a 7 °C con acqua a ${fmt(v.tu)} °C` }, { v: gravi + sosp, et: "dati da chiarire", nota: `su ${righe.length} controlli` }, ...(netto !== null ? [{ v: netto, dec: 2, et: "COP al punto 1 con pompe e ventilatori", nota: `contro ${fmt(v.cop1, 2)} dichiarato` }] : []), ...(min.length ? [{ v: Math.min(...min.map((r) => r.kw)), dec: 1, u: "kW", et: "potenza minima che si legge dalla scheda" }] : [])],
        avvisi: [...(parz.length ? [{ testo: "Le potenze a carico ridotto calano quando fuori è più caldo perché la prova chiede meno calore, non perché la macchina sia più debole. Per la taglia servono le potenze massime.", grave: true }] : []), ...(min.length ? [{ testo: `A ${min.map((r) => `${fmt(r.te)} °C`).join(", ")} la macchina dà più di quanto chiede la prova: è già al minimo e accende e spegne.` }] : []), ...(erp.some((r) => r.tipo === "manca") ? [{ testo: "In almeno un punto la macchina dà meno del calore richiesto dalla prova: il resto lo copre una resistenza." }] : []), ...(v.silenzio ? [{ testo: "La versione silenziata di solito dà meno kW: non mescolare i suoi dati con quelli della versione normale." }] : []), ...(v.cop2 === null ? [{ testo: "Con un solo punto la stima lontano da lì può sbagliare di molto: cerca nella scheda un punto a −7 °C." }] : [])],
        grafici: [{ titolo: `COP con acqua a ${fmt(v.tu)} °C`, tipo: "linee", x: T_, serie: [{ nome: due_.length > 1 ? "tarato su due punti" : "tarato su un punto", y: T_.map((t) => tar.cop(t, v.tu)), colore: 1 }, ...(due_.length > 1 ? [{ nome: "con il solo punto 1", y: T_.map((t) => uno.cop(t, v.tu)), colore: 2, tratto: "6 4" }] : [])], assex: "temperatura esterna [°C]", assey: "COP", decy: 1 }, ...(xs.length > 1 ? [{ titolo: "Potenza dichiarata e potenza chiesta dalla prova", tipo: "barre", x: xs.map((r) => `${fmt(r.te)} °C`), serie: [{ nome: "dichiarata", y: xs.map((r) => r.kw), colore: 1 }, { nome: "chiesta dalla prova", y: xs.map((r) => Math.max(0, r.serve)), colore: 6 }], assey: "kW" }] : [])],
        tabelle: [...(erp.length ? [{ titolo: "Che cosa sono i kW della scheda ErP", testa: ["Aria [°C]", "Dichiarati [kW]", "Chiesti dalla prova [kW]", "Carico [%]", "Che cosa sono", "Quota di tempo accesa [%]"], dec: [null, 2, 2, 0, null, 0], righe: erp.map((r) => [fmt(r.te), r.kw, Math.max(0, r.serve), 100 * Math.max(0, r.quota), TIPI[r.tipo], 100 * r.cr]) }] : []), { titolo: "Controlli", testa: ["Dato", "Esito", "Perché"], righe },
          { titolo: `Stima con acqua a ${fmt(v.tu)} °C`, testa: ["Aria o sorgente [°C]", "COP a pieno carico", ...(rid ? ["COP a carico ridotto"] : []), ...(pot(0) !== null ? ["Potenza massima [kW]"] : [])], dec: [null, 2, ...(rid ? [2] : []), 1], righe: T_.map((t) => [fmt(t), tar.cop(t, v.tu), ...(rid ? [rid.cop(t, v.tu)] : []), ...(pot(0) !== null ? [pot(t)] : [])]), nota: pot(0) !== null ? "La potenza è una retta fra i due punti: se l'acqua dei due punti è diversa, è solo indicativa." : undefined }, { titolo: "Domande da fare al costruttore", testa: ["N.", "Domanda"], dec: [0], righe: domande.map((x, i) => [String(i + 1), x]) }],
      };
    },
    metodo: ["Carico chiesto dalla prova = potenza di progetto · (T esterna − 16) ÷ (T di progetto − 16). Se i kW dichiarati coincidono entro il 10 %, sono a carico ridotto; se sono di più, la macchina è al minimo; sotto la temperatura bivalente è la potenza massima.",
      "Limite di Carnot: caldo = (T acqua + 273,15) ÷ (T acqua − T sorgente); freddo = (T acqua fredda + 273,15) ÷ (T aria − T acqua fredda). Nessuna macchina può superarlo. La soglia di sospetto al 65 % è un'ipotesi di EuGEnio.", "Taratura: per ogni punto si ricava il rendimento rispetto al ciclo di Carnot, con salti fissi agli scambiatori. Fra un punto e l'altro il rendimento cambia in linea retta con la differenza fra acqua e sorgente; fuori resta costante. Passa esattamente per i punti dati."],
    limiti: ["I dati a pieno carico e a carico ridotto non si mescolano: danno due stime separate.", "La taratura non conosce brina, sbrinamenti e limiti di funzionamento della macchina.", "I controlli trovano i dati incoerenti, non quelli ottimisti."],
    fonti: [["Regolamento (UE) 813/2013, allegato I: definizione del carico parziale (testo in inglese, legislation.gov.uk)", "https://legislation.gov.uk/eur/2013/813/annexes/adopted/data.pdf"], ["Prove a carico ridotto: EN 14825; prove a pieno carico: EN 14511", null]],
  };

  // ================================================================== 60. verbale di collaudo
  // misura m ± u (relativa) contro il valore dichiarato g con tolleranza (relativa)
  function esitoProva(m, u, g, toll) { const s = g * (1 - toll); return m * (1 - u) >= s ? "conforme" : m * (1 + u) < s ? "non conforme" : "non decidibile"; }
  // macchina: portata gp [m³/h], mandata e ritorno tm, tr; impianto tmi, tri (facoltative). freddo = salti rovesciati
  function collaudo(o) {
    const verso = o.freddo ? -1 : 1, dt = verso * (o.tm - o.tr), lorda = B.potenza(o.gp, dt, o.cw), ore = o.minuti / 60, oreS = (o.minutiS || 0) / 60, netta = (lorda * ore - (o.kwhS || 0)) / (ore + oreS), resa = netta / o.el, inc = B.incertezza(dt, o.eT, o.eQ, 0), incR = B.incertezza(dt, o.eT, o.eQ, o.eP);
    let gs = null, persi = null, quota = null; if (fin(o.tmi) && fin(o.tri)) { persi = verso * (o.tm - o.tmi); const sal = verso * (o.tmi - o.tri); if (sal > 0.5) { gs = o.gp * (o.tm - o.tri) / (o.tmi - o.tri); quota = verso * (o.tm - o.tri) > 0.5 ? (o.tm - o.tmi) / (o.tm - o.tri) : null; } }
    return { dt, lorda, netta, resa, inc, incR, persi, gs, quota };
  }
  const vuota = "______________________";
  const verbale60 = {
    n: 60, id: "verbale", titolo: "Verbale di collaudo", clima: false,
    domanda: "Potenza e resa misurate in una prova, con l'incertezza degli strumenti: la macchina rispetta quanto dichiarato?",
    gruppi: [
      { titolo: "Dati del verbale", campi: [T("impianto", "Impianto e luogo", "", { facoltativo: true, personale: true }), T("macchina", "Macchina e matricola", "", { facoltativo: true, personale: true }), T("giorno", "Data della prova", "", { facoltativo: true, personale: true }), T("presenti", "Presenti", "", { facoltativo: true, personale: true }), T("strumenti", "Strumenti usati e scadenza della taratura", "", { facoltativo: true, personale: true })], nota: "Questi testi restano nel tuo browser e non entrano nel collegamento da condividere. Vanno al server solo se chiedi il PDF, per prepararlo." },
      { titolo: "Misure", campi: [S("modo", "Prova in", [["caldo", "Caldo"], ["freddo", "Freddo"]], "caldo"), N("tm", "Mandata della macchina [°C]", 40, -15, 90, 1), N("tr", "Ritorno alla macchina [°C]", 35, -15, 90, 1), N("tmi", "Mandata all'impianto [°C]", 39, -15, 90, 1, { facoltativo: true }), N("tri", "Ritorno dall'impianto [°C]", 35, -15, 90, 1, { facoltativo: true }), N("portata", "Portata della macchina [m³/h]", 1.72, 0.01, 10000, 2), N("el", "Potenza elettrica media [kW]", 2.9, 0.01, 5000, 2), N("te", "Aria esterna o acqua di sorgente [°C]", 5, -25, 50, 1), N("minuti", "Durata della prova [minuti]", 60, 1, 10000, 0),
        N("min_sb", "Minuti di sbrinamento", 0, 0, 10000, 0, { se: (v) => v.modo === "caldo", aiuto: "In più rispetto alla durata della prova." }), N("kwh_sb", "Calore tolto all'acqua per sbrinare [kWh]", 0, 0, 1e6, 2, { se: (v) => v.modo === "caldo" }), N("cw", "Calore del fluido [kWh/(m³·K)]", 1.163, 0.8, 1.2, 3, { aiuto: "1,163 per l'acqua; con il glicole prendilo dalla sua scheda." })], nota: "La potenza elettrica è la media su tutta la prova, sbrinamenti compresi." },
      { titolo: "Valori dichiarati", campi: [S("fonte", "La macchina scambia con", [["aria", "Aria esterna"], ["acqua", "Acqua o terreno"]], "aria"), N("g_kw", "Potenza dichiarata [kW]", 10, 0.1, 50000, 2), N("g_resa", "COP o EER dichiarato", 3.6, 0.5, 15, 2), N("g_te", "con aria o sorgente a [°C]", 7, -25, 50, 1), N("g_tw", "e mandata a [°C]", 40, -15, 90, 1), N("toll", "Tolleranza del contratto [%]", 0, 0, 30, 1, { aiuto: "Scrivi quella del capitolato; 0 se non c'è." }), C("porta", "Riporta la misura alle condizioni dichiarate", true)] },
      { titolo: "Precisione degli strumenti", campi: [N("e_sonda", "Ciascuna sonda ± [K]", 0.2, 0, 5, 2), N("e_port", "Portata ± [%]", 3, 0, 50, 1), N("e_el", "Potenza elettrica ± [%]", 1, 0, 50, 1)] },
      { titolo: "Gas refrigerante (facoltativo)", campi: [N("gas_kg", "Gas nella macchina [kg]", null, 0, 10000, 2, { facoltativo: true }), N("gwp", "GWP del gas", null, 0, 25000, 0, { facoltativo: true, aiuto: "È scritto sulla targa o sulla scheda." })] },
    ],
    calcola(v) {
      const fr = v.modo === "freddo", tmi = v.tmi === null ? NaN : v.tmi, tri = v.tri === null ? NaN : v.tri, x = collaudo({ freddo: fr, tm: v.tm, tr: v.tr, tmi, tri, gp: v.portata, el: v.el, minuti: v.minuti, minutiS: fr ? 0 : v.min_sb, kwhS: fr ? 0 : v.kwh_sb, cw: v.cw, eT: v.e_sonda, eQ: v.e_port / 100, eP: v.e_el / 100 });
      if (!(x.dt > 0.2)) return { errore: fr ? "In freddo la mandata deve essere più fredda del ritorno di almeno 0,2 °C." : "In caldo la mandata deve essere più calda del ritorno di almeno 0,2 °C." }; if (!(x.netta > 0)) return { errore: "Gli sbrinamenti tolgono più calore di quanto la macchina ne ha dato: controlla durata e kWh." };
      if (fr ? v.g_te < v.g_tw + 3 || v.te < v.tm + 3 : v.g_tw < v.g_te + 3 || v.tm < v.te + 3) return { errore: fr ? "L'acqua fredda deve stare almeno 3 °C sotto l'aria o la sorgente, nella prova e nei dati dichiarati." : "L'acqua calda deve superare di almeno 3 °C l'aria o la sorgente, nella prova e nei dati dichiarati." };
      const rif = fr ? B.frigo({ eer: v.g_resa, ts: v.g_te, tw: v.g_tw, fonte: v.fonte, tetto: 99 }) : B.pompa({ cop: v.g_resa, ts: v.g_te, tw: v.g_tw, fonte: v.fonte, tetto: 99 }), fx = fr ? rif.eer : rif.cop, kr = v.porta ? fx(v.g_te, v.g_tw) / fx(v.te, v.tm) : 1, kp = v.porta && !fr && v.fonte === "aria" ? B.potenzaRel(v.g_te, v.g_tw) / B.potenzaRel(v.te, v.tm) : 1;
      const kw = x.netta * kp, resa = x.resa * kr, uk = Math.hypot(x.inc, 0.3 * (kp - 1)), ur = Math.hypot(x.incR, 0.3 * (kr - 1)), e1 = esitoProva(kw, uk, v.g_kw, v.toll / 100), e2 = esitoProva(resa, ur, v.g_resa, v.toll / 100), esiti = [e1, e2], esito = esiti.includes("non conforme") ? "non conforme" : esiti.includes("non decidibile") ? "non decidibile" : "conforme", sg = fr ? "EER" : "COP";
      const lim = fr ? limiteFreddo(v.te, v.tm) : limiteCaldo(v.te, v.tm), lontano = Math.max(Math.abs(v.te - v.g_te), Math.abs(v.tm - v.g_tw)), rs = Math.abs(1 - v.g_kw * (1 - v.toll / 100) / kw), rr = Math.abs(1 - v.g_resa * (1 - v.toll / 100) / resa), scarto = Math.min(e1 === "non decidibile" ? rs : Infinity, e2 === "non decidibile" ? rr : Infinity),
        // incertezza ammessa meno quella che non viene dalle sonde (portata, elettricità solo per la resa, correzione): il resto è per il salto
        resto = Math.min(e1 === "non decidibile" ? rs ** 2 - (v.e_port / 100) ** 2 - (0.3 * (kp - 1)) ** 2 : Infinity, e2 === "non decidibile" ? rr ** 2 - (v.e_port / 100) ** 2 - (v.e_el / 100) ** 2 - (0.3 * (kr - 1)) ** 2 : Infinity), sonda = resto > 0 ? Math.sqrt(resto) * x.dt / Math.SQRT2 : 0, tco = v.gas_kg !== null && v.gwp !== null ? v.gas_kg * v.gwp / 1000 : null;
      const riga = (n, m, u, rip, g, e, dec) => [n, fmt(m, dec), `± ${fmt(100 * u, 1)} %`, fmt(rip, dec), fmt(g, dec), fmt(g * (1 - v.toll / 100), dec), e], txt = (s) => String(s || "").trim() || vuota;
      return {
        frase: { conforme: "Conforme: potenza e resa rispettano il dichiarato anche contando l'errore degli strumenti.", "non conforme": `Non conforme: ${e1 === "non conforme" && e2 === "non conforme" ? "potenza e resa stanno" : e1 === "non conforme" ? "la potenza sta" : "la resa sta"} sotto il dichiarato anche contando l'errore degli strumenti.`, "non decidibile": "Non decidibile: lo scarto è più piccolo dell'errore degli strumenti. Serve una misura più precisa." }[esito],
        cifre: [{ v: esito, et: "esito della prova" }, { v: x.netta, dec: 2, u: "kW", et: "potenza misurata", nota: `± ${fmt(100 * x.inc, 1)} %${v.min_sb > 0 && !fr ? ", sbrinamenti compresi" : ""}` }, { v: x.resa, dec: 2, et: `${sg} misurato`, nota: `± ${fmt(100 * x.incR, 1)} %` }, { v: x.dt, dec: 1, u: "K", et: "salto della macchina" }, ...(x.persi !== null ? [{ v: x.persi, dec: 1, u: "K", et: "persi fra macchina e impianto" }] : []), ...(tco !== null ? [{ v: tco, dec: 2, u: "t CO₂eq", et: "di gas nella macchina" }] : [])],
        avvisi: [...(x.resa > lim ? [{ testo: `La resa supera il limite fisico di Carnot (${fmt(lim, 1)}): una misura è sbagliata.`, grave: true }] : []), ...(esito === "non decidibile" ? [{ testo: scarto < 0.01 ? "La misura coincide quasi con la soglia: nessuno strumento da campo può decidere. Serve un accordo, o una tolleranza scritta nel contratto." : sonda > 0.05 ? `Per decidere, con lo stesso salto e gli stessi strumenti di portata ed elettricità, servono sonde da circa ± ${fmt(sonda, 2)} K o migliori.` : "Per decidere servono anche un misuratore di portata e un contatore elettrico più precisi.", grave: true }] : []), ...(lontano > 5 && v.porta ? [{ testo: `La prova è lontana dalle condizioni dichiarate (fino a ${fmt(lontano)} °C): la correzione è una stima. Ripeti la prova più vicino, se puoi.`, grave: true }] : []), ...(!v.porta && lontano > 1 ? [{ testo: "Le condizioni della prova sono diverse da quelle dichiarate e la misura non è stata corretta: il confronto non è alla pari.", grave: true }] : []),
          ...(v.porta && kp === 1 && (fr || v.fonte === "acqua") && lontano > 1 ? [{ testo: "La correzione vale per la resa; la potenza resta quella misurata, perché come cambia lo dice solo la tabella del costruttore." }] : []), ...(v.minuti < 30 ? [{ testo: "Prova breve: una media di almeno 30–60 minuti a regime è molto più solida." }] : []), ...(x.persi !== null && x.persi > 2 ? [{ testo: `Fra macchina e impianto si perdono ${fmt(x.persi, 1)} K: l'acqua si mescola nel separatore o nell'accumulo.` }] : []), ...(x.persi !== null && x.persi < -2 * v.e_sonda - 0.3 ? [{ testo: "L'impianto risulta servito meglio della mandata della macchina: controlla le sonde o un'altra fonte di calore o di freddo." }] : []), ...(x.resa < 1 ? [{ testo: "La resa è sotto 1: controlla le misure e l'eventuale resistenza elettrica." }] : [])],
        grafici: [],
        tabelle: [{ titolo: "Esito", testa: ["Grandezza", "Misurato", "Incertezza", "Alle condizioni dichiarate", "Dichiarato", "Soglia con tolleranza", "Esito"], righe: [riga("Potenza [kW]", x.netta, uk, kw, v.g_kw, e1, 2), riga(sg, x.resa, ur, resa, v.g_resa, e2, 2)], nota: "Conforme: anche il valore più basso possibile supera la soglia. Non conforme: anche il più alto resta sotto." },
          { titolo: "Dati della prova", testa: ["Voce", "Valore"], righe: [["Impianto e luogo", txt(v.impianto)], ["Macchina e matricola", txt(v.macchina)], ["Data", txt(v.giorno)], ["Presenti", txt(v.presenti)], ["Strumenti e taratura", txt(v.strumenti)], ["Condizioni della prova", `sorgente ${fmt(v.te, 1)} °C, mandata ${fmt(v.tm, 1)} °C`], ["Condizioni dichiarate", `sorgente ${fmt(v.g_te, 1)} °C, mandata ${fmt(v.g_tw, 1)} °C`], ...(x.gs !== null && x.gs > 0 ? [["Portata dell'impianto, dal bilancio", `${fmt(x.gs, 2)} m³/h`]] : []), ...(x.quota !== null && x.quota > 0.01 ? [["Acqua di ritorno mescolata nella mandata", `${fmt(100 * x.quota)} %`]] : []), ...(v.gas_kg !== null ? [["Gas refrigerante", `${fmt(v.gas_kg, 2)} kg${tco !== null ? `, ${fmt(tco, 2)} t CO₂eq` : ""}`]] : [])] },
          { titolo: "Firme", testa: ["Chi", "Nome", "Firma"], righe: [["Per l'impresa", vuota, vuota], ["Per il committente", vuota, vuota], ["Chi ha misurato", vuota, vuota]] }],
      };
    },
    metodo: ["Potenza = 1,163 · portata · salto. Con gli sbrinamenti: (calore dato − calore tolto) ÷ (tempo di prova + tempo di sbrinamento). Resa = potenza ÷ elettricità media.", "Incertezza = √[(√2 · errore di una sonda ÷ salto)² + portata² + elettricità²]. Se la misura è riportata ad altre condizioni si aggiunge il 30 % della correzione (ipotesi di EuGEnio).",
      "La resa si riporta alle condizioni dichiarate con il ciclo di Carnot; la potenza in caldo ad aria con −2,2 % per ogni grado d'aria in meno e −0,5 % per ogni grado d'acqua in più.", "Portata dell'impianto = portata della macchina · (mandata macchina − ritorno impianto) ÷ (mandata impianto − ritorno impianto)."],
    limiti: ["Non sostituisce la prova di laboratorio né il collaudo di legge: è una misura sul posto.", "Una prova istantanea non dice come va la macchina in tutta la stagione. Uno scarto può venire dall'impianto e non dalla macchina.", "La tolleranza la decide il contratto: qui parte da zero."],
    fonti: [["Bilancio di energia; prova a pieno carico in laboratorio: EN 14511", null]],
  };

  // ================================================================== 61. diagnosi guidata
  const CAUSE = {
    portata: ["Poca acqua in circolo", "Pulisci il filtro dell'acqua, apri tutti i terminali e rimisura il salto: se scende, era la portata.", "Idraulico"], aria: ["Aria nei tubi o pressione bassa", "Leggi il manometro a freddo e sfiata i punti alti. Se la pressione cala di nuovo, c'è una perdita d'acqua.", "Tu, poi l'idraulico"],
    miscela: ["Acqua calda mescolata con il ritorno nel separatore o nell'accumulo", "Misura insieme le quattro temperature: la mandata dell'impianto dovrebbe essere uguale a quella della macchina.", "Idraulico"], attacchi: ["Attacchi dell'accumulo scambiati o acqua che prende una scorciatoia", "Segui i tubi e confrontali con lo schema dell'accumulo; controlla le valvole di non ritorno.", "Idraulico"],
    richiesta: ["Temperatura richiesta troppo bassa", "Alza la curva climatica di 2 °C, aspetta un giorno e riguarda la temperatura in casa.", "Tu o il conduttore"], taglia: ["Potenza insufficiente con questo freddo", "Leggi per un giorno intero se la macchina lavora senza fermarsi e di quanto resta sotto la temperatura richiesta.", "Progettista"],
    brina: ["Brina o sbrinamenti che non finiscono", "Guarda la batteria esterna dopo uno sbrinamento: deve restare pulita e l'acqua deve scolare.", "Assistenza"], ariaEsterna: ["Batteria esterna sporca o aria che torna indietro", "Controlla foglie, sporco e distanze dai muri; misura l'aria all'ingresso della batteria e confrontala con quella esterna.", "Tu, poi l'assistenza"],
    minimo: ["L'impianto chiede meno della potenza minima", "Apri tutti i terminali: se le accensioni calano, la macchina è troppo grande per quel momento.", "Progettista"], litri: ["Poca acqua sempre in circolo", "Conta i litri che restano in circolo con le valvole chiuse e confrontali con il minimo del manuale.", "Idraulico"],
    consensi: ["Termostati, consensi o valvola a tre vie", "Annota a che ora si ferma e che cosa è successo prima: termostato, acqua calda, orario. Poi prova con la richiesta sempre attiva.", "Elettricista o assistenza"], sonda: ["Sonda staccata, mal messa o non adatta", "Confronta la temperatura letta dalla macchina con un termometro messo nello stesso punto.", "Assistenza"],
    gas: ["Circuito del gas da far controllare", "Chiedi la misura di pressioni, surriscaldamento e carica. Non aprire il circuito da solo.", "Tecnico abilitato ai gas refrigeranti"], calda: ["Acqua richiesta troppo calda per la macchina", "Abbassa di 5 °C la mandata richiesta e guarda se il blocco torna.", "Assistenza"], elettrico: ["Alimentazione elettrica o protezioni", "Annota se scatta un interruttore e quale. Non riarmarlo più volte.", "Elettricista"], programma: ["Impostazioni interne o programma della macchina", "Chiedi se ci sono aggiornamenti e com'è impostata la potenza minima.", "Assistenza"],
  };
  // v = risposte; → { salto, kw, gs, persi, cause: [{ id, punti, perche: [] }] }
  function diagnosi(v) {
    const P = {}, piu = (id, n, t) => { const c = P[id] || (P[id] = { id, punti: 0, perche: [] }); c.punti += n; if (t) c.perche.push(t); }, h = (x) => x !== null && fin(x), salto = h(v.tm) && h(v.tr) ? v.tm - v.tr : null, kw = salto !== null && h(v.portata) ? B.potenza(v.portata, salto) : null, persi = h(v.tm) && h(v.tmi) ? v.tm - v.tmi : null, gs = persi !== null && h(v.tri) && h(v.portata) && v.tmi - v.tri > 0.5 && v.tm > v.tri ? v.portata * (v.tm - v.tri) / (v.tmi - v.tri) : null;
    // persi dal solo bilancio se sono note la portata dell'impianto e quella della macchina
    const attesi = h(v.portata_imp) && h(v.portata) && h(v.tm) && h(v.tri) ? Math.max(0, v.tm - B.miscela(v.portata, v.portata_imp, v.tm, v.tri).mandata) : null;
    const partenza = { scalda: { richiesta: 2, portata: 2, miscela: 1, taglia: 1, brina: 1, consensi: 1, aria: 1, sonda: 1, gas: 0.5 }, blocco: { portata: 2, aria: 1, calda: 1, ariaEsterna: 1, brina: 1, gas: 1, elettrico: 1, sonda: 0.5 }, cicli: { minimo: 2, litri: 2, portata: 1, consensi: 1, programma: 1, sonda: 0.5 } }[v.sintomo]; Object.entries(partenza).forEach(([k, n]) => piu(k, n));
    if (salto !== null) { if (salto > 8) piu("portata", 3, `salto di ${fmt(salto, 1)} K: l'acqua passa lentamente`); else if (salto < 3 && salto >= 0.3 && v.sintomo === "cicli") piu("minimo", 2, `salto di soli ${fmt(salto, 1)} K: l'impianto assorbe poco`); else if (Math.abs(salto) < 0.3) { piu("consensi", 2, "mandata e ritorno uguali: il compressore è fermo o la macchina non riceve la richiesta"); piu("gas", 1, "nessun salto: se il compressore gira, il circuito va controllato"); } if (salto <= -0.3) piu("sonda", 3, "la mandata è più fredda del ritorno: sonde scambiate o sbrinamento in corso"); }
    if (kw !== null && salto > 0) { const q = kw / v.targa; if (q < 0.5 && v.sintomo === "scalda") { piu("gas", 1.5, `dà ${fmt(kw, 1)} kW contro ${fmt(v.targa, 1)} di targa`); piu("brina", v.te < 7 ? 1 : 0, v.te < 7 ? "con questo freddo la brina toglie potenza" : ""); } if (q > 0.8 && v.sintomo === "scalda") piu("taglia", 3, `lavora già a ${fmt(kw, 1)} kW su ${fmt(v.targa, 1)}`); if (h(v.minima) && kw < 1.1 * v.minima && v.sintomo === "cicli") piu("minimo", 2, `dà ${fmt(kw, 1)} kW, al limite del minimo di ${fmt(v.minima, 1)}`); }
    if (h(v.portata) && v.portata < 0.6 * B.portata(v.targa, 5)) piu("portata", 2, `${fmt(v.portata, 2)} m³/h: a piena potenza con 5 K ne servono ${fmt(B.portata(v.targa, 5), 2)}`);
    if (persi !== null && persi > 1) { const oltre = attesi !== null && persi > attesi + 2; piu("miscela", persi > 3 && !oltre ? 4 : 2, `si perdono ${fmt(persi, 1)} K fra macchina e impianto`); if (oltre || persi > 8) piu("attacchi", 5, attesi !== null ? `il solo bilancio delle portate ne spiega ${fmt(attesi, 1)}` : "sono troppi per un semplice rimescolamento"); }
    if (h(v.pressione) && v.pressione < 1) { piu("aria", 4, `pressione di ${fmt(v.pressione, 1)} bar: è bassa per quasi tutti gli impianti`); piu("portata", 1, "con poca pressione entra aria e la portata cala"); } if (v.rumori) piu("aria", 3, "si sentono gorgoglii o rumore d'acqua"); if (v.filtro === "no") piu("portata", 3, "filtro non pulito"); if (v.filtro === "si") piu("portata", -1);
    if (h(v.richiesta_t) && h(v.tm)) { const arriva = h(v.tmi) ? v.tmi : v.tm; if (v.sintomo === "scalda" && arriva >= v.richiesta_t - 1) piu("richiesta", 3, `l'acqua arriva già ai ${fmt(v.richiesta_t)} °C richiesti`); if (v.sintomo === "scalda" && v.tm < v.richiesta_t - 3) { piu("taglia", 1.5, `mandata ${fmt(v.richiesta_t - v.tm, 1)} °C sotto la richiesta`); piu("richiesta", -2); } if (v.richiesta_t >= 55 && v.sintomo === "blocco") piu("calda", 3, `chiede acqua a ${fmt(v.richiesta_t)} °C`); }
    if (v.te < -5 && v.sintomo === "scalda") piu("taglia", 1.5, `fuori ci sono ${fmt(v.te)} °C`);
    ({ flusso: () => { piu("portata", 4, "il codice d'errore parla di flusso d'acqua"); piu("aria", 1.5, "anche l'aria nei tubi fa scattare il flussostato"); }, alta: () => { piu("portata", 2.5, "alta pressione: il calore non riesce a uscire"); piu("calda", 3, "alta pressione: l'acqua è troppo calda"); }, bassa: () => { piu("gas", 4, "bassa pressione: può mancare gas"); piu("brina", 2, "bassa pressione: anche una batteria ghiacciata la provoca"); piu("ariaEsterna", 2, "bassa pressione: passa poca aria"); }, sonda: () => piu("sonda", 4, "il codice d'errore parla di una sonda"), corrente: () => piu("elettrico", 4, "scatta una protezione elettrica"), nessuno: () => {} })[v.errore]();
    if (v.ghiaccio === "spesso") { piu("brina", 4, "ghiaccio spesso sulla batteria"); piu("gas", 1, "il ghiaccio che resta può nascere da poca carica"); } if (v.ghiaccio === "parziale") { piu("gas", 3, "ghiaccio solo su una parte della batteria"); piu("ariaEsterna", 1); }
    if (v.aperti < 40) { piu("litri", v.sintomo === "cicli" ? 2 : 0.5, `solo ${il(v.aperti)} % dei terminali è aperto`); piu("minimo", v.sintomo === "cicli" ? 1.5 : 0, v.sintomo === "cicli" ? "con pochi terminali aperti la richiesta è piccola" : ""); if (salto > 6) piu("portata", 1, "molte valvole chiuse frenano l'acqua"); } else if (v.aperti >= 80 && salto !== null && salto > 7) piu("portata", 1.5, "il salto è alto anche con quasi tutto aperto");
    if (h(v.litri) && h(v.minima)) { const l = v.litri / v.minima; if (l < 15 && v.sintomo === "cicli") piu("litri", 3, `${fmt(l)} litri per ogni kW di potenza minima`); } if (v.acs === "si") piu("consensi", 3, "succede durante l'acqua calda: guarda la valvola a tre vie"); if (v.intervento) { piu("attacchi", 2, "è comparso dopo un intervento"); piu("aria", 1, "dopo un intervento resta spesso aria"); piu("sonda", 1, "dopo un intervento una sonda può restare staccata"); }
    return { salto, kw, persi, gs, attesi, cause: Object.values(P).filter((c) => c.punti >= 1).sort((a, b) => b.punti - a.punti) };
  }
  const diagnosi61 = {
    n: 61, id: "diagnosi", titolo: "Che cosa non va?", clima: false,
    domanda: "Dal sintomo e da poche misure, le cause più probabili in ordine e la prova da fare per ciascuna.",
    gruppi: [
      { titolo: "Sintomo", campi: [S("sintomo", "Che cosa succede", [["scalda", "Non scalda abbastanza"], ["blocco", "Va in blocco"], ["cicli", "Si accende e si spegne spesso"]], "scalda"), S("errore", "Codice d'errore", [["nessuno", "Nessuno o non so"], ["flusso", "Flusso o portata d'acqua"], ["alta", "Alta pressione"], ["bassa", "Bassa pressione"], ["sonda", "Sonda"], ["corrente", "Corrente o protezione elettrica"]], "nessuno"), N("te", "Temperatura esterna [°C]", 4, -30, 30, 1), C("intervento", "È comparso dopo un lavoro sull'impianto", false)] },
      { titolo: "Temperature dell'acqua", nota: "Misurale insieme, con la macchina accesa da almeno 15 minuti. Le due dell'impianto servono solo se c'è un separatore o un accumulo in mezzo.", campi: [N("tm", "Mandata della macchina [°C]", 42, 5, 90, 1, { facoltativo: true }), N("tr", "Ritorno alla macchina [°C]", 33, 5, 90, 1, { facoltativo: true }), N("tmi", "Mandata all'impianto [°C]", null, 5, 90, 1, { facoltativo: true }), N("tri", "Ritorno dall'impianto [°C]", null, 5, 90, 1, { facoltativo: true }), N("richiesta_t", "Mandata richiesta [°C]", 45, 20, 90, 0, { facoltativo: true })] },
      { titolo: "Acqua e macchina", campi: [N("portata", "Portata della macchina [m³/h]", null, 0.01, 10000, 2, { facoltativo: true }), N("portata_imp", "Portata dell'impianto [m³/h]", null, 0.01, 10000, 2, { facoltativo: true }), N("pressione_imp", "Pressione dell'impianto [bar]", 1.4, 0, 10, 1, { facoltativo: true }), N("targa", "Potenza di targa [kW]", 10, 0.5, 10000, 1), N("minima", "Potenza minima [kW]", null, 0.1, 10000, 1, { facoltativo: true }), N("litri", "Acqua sempre in circolo [litri]", null, 1, 1e6, 0, { facoltativo: true }), N("aperti", "Terminali aperti [%]", 70, 0, 100, 0)] },
      { titolo: "Che cosa vedi", campi: [S("filtro", "Il filtro dell'acqua è pulito?", SI, "non_so"), S("ghiaccio", "Ghiaccio sulla batteria esterna", [["no", "No o poco"], ["spesso", "Spesso, non va via"], ["parziale", "Solo su una parte"]], "no"), S("acs", "Succede mentre fa acqua calda?", SI, "non_so"), C("rumori", "Si sentono gorgoglii nei tubi", false)] },
    ],
    calcola(v) {
      const r = diagnosi({ ...v, pressione: v.pressione_imp }), prime = r.cause.slice(0, 6), forte = (p) => (p >= 5 ? "forte" : p >= 3 ? "medio" : "debole"), c0 = prime[0], misure = [v.tm === null || v.tr === null ? "mandata e ritorno della macchina" : "", v.portata === null ? "la portata" : "", v.sintomo === "cicli" && v.minima === null ? "la potenza minima, dal manuale" : "", v.sintomo === "cicli" && v.litri === null ? "i litri sempre in circolo" : ""].filter(Boolean);
      return {
        frase: c0.punti >= 3 ? `Comincia da qui: ${CAUSE[c0.id][0][0].toLowerCase()}${CAUSE[c0.id][0].slice(1)}. ${CAUSE[c0.id][1]}` : "Gli indizi sono pochi: nessuna causa spicca. Aggiungi le misure indicate sotto.",
        cifre: [{ v: r.salto === null ? NaN : r.salto, dec: 1, u: "K", et: "salto della macchina", nota: "spesso fra 4 e 6 K" }, ...(r.kw !== null ? [{ v: r.kw, dec: 1, u: "kW", et: "calore dato adesso", nota: `${fmt(100 * r.kw / v.targa)} % della targa` }] : []), ...(r.persi !== null ? [{ v: r.persi, dec: 1, u: "K", et: "persi fra macchina e impianto" }] : []), ...(r.gs !== null ? [{ v: r.gs, dec: 2, u: "m³/h", et: "portata dell'impianto, dal bilancio" }] : [])].map((x) => (Number.isNaN(x.v) ? { ...x, v: "—" } : x)),
        avvisi: [{ testo: "Sono indizi, non una diagnosi. Non aprire il circuito del gas e non toccare le parti elettriche: lo fa solo un tecnico abilitato." }, ...(misure.length ? [{ testo: `Per essere più sicuri misura: ${misure.join("; ")}.` }] : []), ...(v.errore === "corrente" ? [{ testo: "Se scatta una protezione elettrica non riarmarla più volte: chiama un elettricista.", grave: true }] : []), ...(r.gs !== null && r.gs <= v.portata && r.persi > 0.5 ? [{ testo: "Le quattro temperature non tornano con un semplice rimescolamento: ripeti le misure nello stesso momento." }] : [])],
        grafici: [], tabelle: [{ titolo: "Cause in ordine di probabilità", testa: ["Causa", "Indizio", "Perché", "Prova da fare", "Chi chiamare"], righe: prime.map((c) => [CAUSE[c.id][0], forte(c.punti), c.perche.filter(Boolean).join("; ") || "frequente con questo sintomo", CAUSE[c.id][1], CAUSE[c.id][2]]), nota: "L'ordine nasce da un punteggio di EuGEnio: ogni misura o risposta ne aggiunge alle cause che la spiegano." }],
      };
    },
    metodo: ["Dalle misure: salto = mandata − ritorno; calore dato = 1,163 · portata · salto; gradi persi = mandata della macchina − mandata dell'impianto; portata dell'impianto dal bilancio fra le quattro temperature.", "Ogni sintomo parte con le sue cause più frequenti. Ogni misura aggiunge punti alle cause che la spiegano: per esempio un salto oltre 8 K indica poca acqua; un salto sotto 3 K con accensioni continue indica che l'impianto assorbe poco."],
    limiti: ["Punteggi e soglie sono ipotesi di EuGEnio, non statistiche di guasti.", "Più cause possono essere presenti insieme: dopo ogni correzione ripeti le misure.", "I pavimenti radianti e i grandi impianti possono avere salti diversi da quelli indicati: vale il progetto."],
    fonti: [["Bilancio di energia e di massa", null]],
  };

  // ================================================================== 62. sospetta perdita di gas
  const FINESTRA = 14, QUOTA_ATTIVA = 0.3;
  // punti giornalieri in ordine di tempo; i primi nRif fanno da riferimento → scostamenti, media mobile su 14 giorni, data del cambio
  function deriva(punti, nRif, sogliaMin) {
    const f = FIRMA(), rif = punti.slice(0, nRif), F1 = adattaFirma(f, rif, "auto"); if (!F1) return { errore: "Il periodo sano ha giorni troppo simili fra loro: allungalo." }; if (F1.modello === "costante") return { errore: "Nel periodo sano il consumo non dipende dalla temperatura: con questa curva non si può giudicare la macchina." };
    const a = rif.reduce((m, p) => Math.min(m, p.t), 99), b = rif.reduce((m, p) => Math.max(m, p.t), -99), base = F1.modello === "retta" ? 0 : F1.base; let fuori = 0;
    const g = []; punti.forEach((p, i) => { if (p.t < a - 1 || p.t > b + 1) { fuori++; return; } const at = f.valore(F1, p.t) * p.ore, dip = at - base * p.ore; g.push({ ...p, att: at, dip, attivo: dip > QUOTA_ATTIVA * at, rif: i < nRif, lato: F1.tc !== null && p.t > F1.tc ? "freddo" : "caldo" }); });
    const att = g.filter((p) => p.attivo), miti = g.filter((p) => !p.attivo && !p.rif); att.forEach((p, i) => { const w = att.slice(Math.max(0, i - FINESTRA + 1), i + 1).filter((q) => q.rif === p.rif); p.mob = w.length === FINESTRA ? 100 * (somma(w.map((q) => q.e)) / somma(w.map((q) => q.att)) - 1) : null; });
    const mr = att.filter((p) => p.rif && p.mob !== null).map((p) => p.mob), es = att.filter((p) => !p.rif), sd = mr.length ? Math.sqrt(media(mr.map((x) => x * x))) : 100 * 2 * F1.cv, soglia = Math.max(sogliaMin, 2 * sd); if (es.length < FINESTRA) return { errore: `Dopo il periodo sano ci sono solo ${es.length} giorni con la macchina davvero al lavoro e temperature già viste: ne servono almeno ${FINESTRA}. Accorcia il periodo sano o usa una curva più lunga.` };
    const oltre = es.filter((p) => p.mob !== null && p.mob > soglia), ultimo = es[es.length - 1].mob; let cambio = null;
    if (oltre.length) { const e = att.map((p) => p.e / p.att - 1), tot = somma(e), n = e.length; let s = 0, m = 0; for (let k = 1; k < n; k++) { s += e[k - 1]; const d = ((tot - s) / (n - k) - s / k) * Math.sqrt(k * (n - k) / n); if (!att[k].rif && n - k >= 7 && d > m) { m = d; cambio = att[k]; } } }
    const dopo = cambio ? att.filter((p) => p.da >= cambio.da) : es, pr = somma(dopo.map((p) => p.e - p.att)), dip = somma(dopo.map((p) => p.dip)), calo = dip > 0 ? 1 - dip / Math.max(1e-9, dip + pr) : 0, mit = miti.length >= 10 ? 100 * (somma(miti.map((p) => p.e)) / somma(miti.map((p) => p.att)) - 1) : null, c = f.confronta([{ F: F1, punti: dopo }]);
    const allarme = !!cambio && !!c && c.percento > sogliaMin && (c.incertezza_percento === null || c.percento > c.incertezza_percento);
    const lato = (l) => { const w = dopo.filter((p) => p.lato === l); return w.length >= 7 ? 100 * (somma(w.map((p) => p.e)) / somma(w.map((p) => p.att)) - 1) : null; };
    return { F: F1, g, att, soglia, sd, allarme, passeggero: !allarme && oltre.length > 0, ancora: ultimo !== null && ultimo > sogliaMin, cambio, piu: pr, piuInc: c ? c.incertezza : null, percento: c ? c.percento : null, calo, miti: mit, caldo: lato("caldo"), freddo: lato("freddo"), giorni: dopo.length, fuori };
  }
  // misure prima e dopo: { quando: "prima"|"dopo", te, tw, kwt, kwe } → rendimento sul Carnot medio dei due gruppi
  function caloMisure(righe, freddo, u) {
    const e = righe.map((r) => ({ ...r, resa: r.kwt / r.kwe, eta: freddo ? r.kwt / r.kwe / B.carnotFreddo(r.tw - B.SALTI.ariaFredda, r.te + B.SALTI.condAria) : r.kwt / r.kwe / B.carnotCaldo(r.te - B.SALTI.evapAria, r.tw + B.SALTI.condCaldo) })), a = media(e.filter((r) => r.quando === "prima").map((r) => r.eta)), b = media(e.filter((r) => r.quando === "dopo").map((r) => r.eta));
    return fin(a) && fin(b) ? { righe: e, prima: a, dopo: b, calo: 1 - b / a, inc: Math.SQRT2 * u * b / a } : null;
  }
  const perdita62 = {
    n: 62, id: "gas-perso", titolo: "Sospetta perdita di gas", clima: true,
    domanda: "La macchina consuma di più a parità di temperatura? Da quando, e quali indizi fanno pensare a una perdita di gas.",
    gruppi: [
      { titolo: "Dati", campi: [S("dati", "Da dove parti", [["curva", "Curva elettrica"], ["misure", "Poche misure, prima e adesso"]], "curva"), { ...CAMPI_CURVA[0], se: (v) => v.dati === "curva" }, N("sano", "Giorni sani all'inizio della curva", null, 30, 3650, 0, { facoltativo: true, se: (v) => v.dati === "curva", aiuto: "Vuoto = la prima metà. Meglio un anno intero." }), N("soglia", "Aumento da segnalare, almeno [%]", 10, 3, 100, 0, { se: (v) => v.dati === "curva" })], nota: "Serve la curva della sola macchina o della centrale: con il contatore generale un aumento può venire da qualsiasi cosa. Il file non esce dal tuo computer." },
      { titolo: "Misure", se: (v) => v.dati === "misure", campi: [S("modo", "La macchina fa", [["caldo", "Caldo"], ["freddo", "Freddo"]], "caldo"), R("misure", "Misure a regime", [{ k: "quando", et: "Quando", tipo: "scelta", voci: [["prima", "Quando andava bene"], ["dopo", "Adesso"]] }, col("te", "T esterna [°C]", -30, 50, 1), col("tw", "T mandata [°C]", -15, 90, 1), col("kwt", "Calore o freddo [kW]", 0.05, 1e5, 2), col("kwe", "Elettrici [kW]", 0.02, 1e5, 2)], [["prima", 5, 40, 9.1, 2.5], ["dopo", 6, 40, 7.2, 2.5]], { max: 20 }), N("e_resa", "Incertezza di ogni resa ± [%]", 7, 0, 50, 1)] },
      { titolo: "Altri indizi", campi: [S("fissi", "Sbrina a intervalli sempre uguali, anche con aria secca?", SI, "non_so"), S("parziale", "Ghiaccio solo su una parte della batteria?", SI, "non_so"), S("olio", "Macchie d'olio su tubi o attacchi?", SI, "non_so"), S("fatica", "Lavora più a lungo per lo stesso risultato?", SI, "non_so"), S("sporco", "Batterie e filtri sono puliti?", SI, "non_so"), S("cambiato", "Sono cambiati orari, temperature o uso?", SI, "non_so")] },
    ],
    calcola(v, x) {
      const curva = v.dati === "curva", ind = []; let forza = 0; const dai = (n, t, f) => { forza += n; ind.push([t, f]); };
      let D = null, M = null, d = null; if (curva) {
        const f = FIRMA(); if (!f) return { errore: "La pagina non ha caricato il modulo della firma energetica: ricaricala." }; d = v.curva || curvaEsempio(x, { da: 0.72, piu: 0.35 }); const P = f.periodi(d.serie, f.allineaMeteo(d.serie, meteoDi(x)), { periodo: "giorno" }).punti.filter((p) => p.y > 0); if (!P.length) return { errore: "Le date della curva non cadono negli anni di meteo scelti: aumenta gli anni al passo 1." };
        const n = v.sano === null ? Math.floor(P.length / 2) : P.filter((p) => p.da < P[0].da + v.sano * GIORNO).length; if (n < 30 || P.length - n < FINESTRA) return { errore: `Servono almeno 30 giorni sani e ${FINESTRA} da controllare: la curva ne ha ${P.length} con il meteo.` }; D = deriva(P, n, v.soglia); if (D.errore) return { errore: D.errore };
        if (D.allarme) { dai(D.ancora ? 3 : 1, `Consuma ${il(D.percento)} % in più a parità di temperatura${D.ancora ? "" : ", ma negli ultimi giorni è rientrato"}`, "a favore"); if (D.miti !== null && D.miti > D.percento / 2 && D.miti > 5) dai(-2, `L'aumento c'è anche nei giorni miti (${fmt(D.miti)} %): può essere un altro uso`, "contro"); if (D.caldo !== null && D.freddo !== null && (D.caldo > D.soglia / 2) !== (D.freddo > D.soglia / 2)) dai(-1, "L'aumento riguarda solo il caldo o solo il freddo: guarda prima le regolazioni di quella stagione", "contro"); } else dai(-2, "Il consumo a parità di temperatura non è cresciuto oltre la soglia", "contro");
      } else {
        const fr = v.modo === "freddo"; if (v.misure.some((r) => (fr ? r.te < r.tw + 3 : r.tw < r.te + 3))) return { errore: fr ? "In freddo la mandata deve stare almeno 3 °C sotto la temperatura esterna." : "In caldo la mandata deve superare di almeno 3 °C la temperatura esterna." }; M = caloMisure(v.misure, fr, v.e_resa / 100); if (!M) return { errore: "Serve almeno una misura di quando andava bene e una di adesso." };
        if (M.calo > Math.max(0.1, M.inc)) dai(3, `A parità di temperature rende ${il(100 * M.calo)} % in meno`, "a favore"); else if (M.calo > 0.05) dai(0.5, `Rende ${il(100 * M.calo)} % in meno, ma è dentro l'errore di misura`, "incerto"); else dai(-2, "La resa a parità di temperature non è scesa", "contro");
      }
      const r = (k, n, si, no) => { if (v[k] === "si" && si) dai(n, si, n > 0 ? "a favore" : "contro"); if (v[k] === "no" && no) dai(-n / 2, no, n > 0 ? "contro" : "a favore"); };
      r("fissi", 1.5, "Sbrina a intervalli fissi anche con aria secca", "Gli sbrinamenti seguono il tempo che fa"); r("parziale", 2, "Ghiaccio solo su una parte della batteria", "Ghiaccio uniforme o assente"); r("olio", 3, "Macchie d'olio sugli attacchi: con il gas esce anche olio", "Nessuna macchia d'olio"); r("fatica", 1, "Lavora più a lungo per lo stesso risultato", "I tempi di lavoro non sono cambiati"); if (v.sporco === "no") dai(-1.5, "Batterie o filtri sporchi: bastano da soli a far salire i consumi", "contro"); if (v.sporco === "si") dai(0.5, "Batterie e filtri puliti: non sono loro la causa", "a favore"); if (v.cambiato === "si") dai(-1.5, "Uso, orari o temperature sono cambiati", "contro"); if (v.cambiato === "no") dai(0.5, "Uso e regolazioni sono gli stessi", "a favore");
      const livello = forza >= 5 ? "forte" : forza >= 2.5 ? "medio" : forza >= 1 ? "debole" : "nessuno", chiama = livello !== "nessuno", righe = ind.map((a) => [a[0], a[1]]), cause = [["Gas in meno nella macchina", "Misura della carica e prova di tenuta", "Tecnico abilitato ai gas refrigeranti"], ["Batterie, filtri o ventilatori sporchi", "Pulizia, poi due settimane di confronto", "Manutentore"], ["Temperatura richiesta cambiata", "Confronto con le regolazioni di prima", "Conduttore"], ["Uso o carico diverso", "Orari, locali aperti, altri apparecchi sulla linea", "Conduttore"], ["Portata d'acqua calata", "Salto fra mandata e ritorno", "Idraulico"], ["Resistenza elettrica che lavora", "Ore di funzionamento nel menu della macchina", "Assistenza"]];
      const sopra = curva && D.allarme, al = curva ? D.att.filter((p) => p.mob !== null) : [], t0 = curva ? D.g[0].da : 0;
      return {
        frase: chiama ? `Sospetto ${livello}: ${sopra ? `dal ${giornoTesto(D.cambio ? D.cambio.da : D.att[D.att.length - 1].da)} circa la macchina consuma ${il(D.percento)} % in più a parità di temperatura` : !curva && M.calo > 0.05 ? `la resa è scesa del ${fmt(100 * M.calo)} %` : "gli indizi osservati bastano per un controllo"}. Fai verificare la carica: da qui non si può dire se è il gas.` : sopra ? `Il consumo è salito del ${fmt(D.percento)} %, ma gli altri indizi portano altrove: guarda prima uso, pulizia e regolazioni.` : "Nessun segno di perdita in questi dati. Non esclude una perdita piccola o lenta.",
        cifre: [{ v: livello, et: "sospetto di perdita" }, ...(curva ? [{ v: D.percento, u: "%", et: sopra ? "in più dalla data del cambio" : "di scarto dopo il periodo sano", nota: `da segnalare oltre ${fmt(v.soglia)} %` }, { v: D.piu, u: "kWh", et: sopra ? "consumati in più" : "di differenza", nota: D.piuInc !== null ? `± ${fmt(D.piuInc)}, in ${fmt(D.giorni)} giorni di lavoro` : undefined }, ...(sopra ? [{ v: 100 * D.calo, u: "%", et: "calo apparente della resa", nota: "se il calore chiesto è rimasto lo stesso" }] : [])] : [{ v: 100 * M.calo, u: "%", et: "calo della resa a parità di temperature", nota: `± ${fmt(100 * M.inc)}` }, { v: 100 * M.prima, u: "%", et: "rendimento sul Carnot, prima" }, { v: 100 * M.dopo, u: "%", et: "rendimento sul Carnot, adesso" }])],
        avvisi: [...(curva && d.esempio ? [{ ...AVVISO_ESEMPIO, testo: `${AVVISO_ESEMPIO.testo} Nell'esempio il consumo è fatto crescere apposta.` }] : []), { testo: "È un indizio, non una prova: solo un tecnico abilitato ai gas refrigeranti può misurare la carica e cercare la perdita." }, ...(chiama && v.olio === "si" ? [{ testo: "Con macchie d'olio sugli attacchi non aspettare: chiama l'assistenza.", grave: true }] : []), ...(curva && D.passeggero ? [{ testo: `Per qualche periodo il consumo ha superato l'oscillazione normale (${fmt(D.soglia)} %), ma l'aumento non è rimasto: può essere l'uso o qualche giorno insolito.` }] : []), ...(curva && D.fuori ? [{ testo: `${fmt(D.fuori)} giorni hanno temperature mai viste nel periodo sano e non sono stati giudicati.` }] : []), ...(curva ? d.avvisi.map((testo) => ({ testo })) : [])],
        grafici: curva && al.length ? [{ titolo: "Consumo in più o in meno a parità di temperatura", tipo: "punti", x: al.map((p) => (p.da - t0) / GIORNO), serie: [{ nome: "media di 14 giorni di lavoro", y: al.map((p) => p.mob), colore: 1 }, { nome: "oscillazione normale", y: al.map(() => D.soglia), punti: false, tratto: "6 4", colore: 6 }], assex: `giorni dal ${giornoTesto(t0)}`, assey: "%", decx: 0, decy: 0 }] : [],
        tabelle: [{ titolo: "Indizi raccolti", testa: ["Indizio", "Verso il gas"], righe }, ...(curva && (D.caldo !== null || D.freddo !== null || D.miti !== null) ? [{ titolo: "Dove si vede l'aumento", testa: ["Giorni", "Scarto [%]"], dec: [null, 0], righe: [["Con caldo acceso", D.caldo], ["Con freddo acceso", D.freddo], ["Miti, macchina quasi ferma", D.miti]].filter((y) => y[1] !== null) }] : []), ...(M ? [{ titolo: "Misure", testa: ["Quando", "T esterna [°C]", "T mandata [°C]", "Resa", "Rendimento sul Carnot [%]"], dec: [null, 1, 1, 2, 0], righe: M.righe.map((y) => [y.quando === "prima" ? "Quando andava bene" : "Adesso", y.te, y.tw, y.resa, 100 * y.eta]) }] : []), { titolo: "Cause possibili e prova da fare", testa: ["Causa", "Prova", "Chi"], righe: cause }],
        ...(curva ? { dati: { nome: "giorni", testa: ["Giorno", "T media [°C]", "kWh", "kWh attesi", "Scarto mobile [%]", "Periodo"], righe: D.g.map((p) => [giornoTesto(p.da), p.t, p.e, p.att, p.mob === undefined ? null : p.mob, p.rif ? "sano" : "da controllare"]) } } : {}),
      };
    },
    metodo: ["Dal periodo sano si ricava il consumo atteso per ogni temperatura media del giorno. Poi si confrontano i giorni successivi, solo quelli in cui almeno il 30 % del consumo atteso dipende dalla temperatura e la temperatura è già stata vista.", "Primo segnale: la media di 14 giorni di lavoro supera la soglia scritta e due volte l'oscillazione tipica del periodo sano. Poi si cerca la data che divide meglio i giorni in un prima e un dopo: il sospetto resta solo se da quella data l'aumento medio supera la soglia e la sua incertezza.",
      "Calo apparente della resa = 1 − consumo atteso sopra la base ÷ consumo reale sopra la base. Con le misure: resa divisa per quella di Carnot alle stesse temperature, così giorni diversi si confrontano alla pari.", "Il livello del sospetto somma gli indizi a favore e contro; i pesi sono un'ipotesi di EuGEnio."],
    limiti: ["Molte macchine nascondono una perdita lavorando più a lungo: il consumo può crescere tardi.", "Un consumo in più può venire da sporco, regolazioni, acqua più calda, più persone o altri apparecchi.", "Il surriscaldamento misurato dal tecnico aiuta, ma da solo non basta."],
    fonti: [["Regressione a tratti, bilancio di energia e ciclo di Carnot", null]],
  };

  // ================================================================== 63. accensioni e sbrinamenti
  // registrazione d'esempio, inventata: 3 giorni al minuto
  function minutiEsempio() {
    const n = 4320, t = new Float64Array(n), el = new Float64Array(n), tm = new Float64Array(n), tr = new Float64Array(n), portata = new Float64Array(n), te = new Float64Array(n), ur = new Float64Array(n), t0 = Date.UTC(2026, 0, 12) / 60000; let ciclo = 0, daSb = 0, sb = 0;
    for (let i = 0; i < n; i++) {
      const h = (i / 60) % 24; t[i] = t0 + i; te[i] = 3.5 + 4.5 * Math.sin(2 * Math.PI * (h - 9) / 24) + 0.8 * Math.sin(i / 700); ur[i] = Math.min(98, 86 - 9 * Math.sin(2 * Math.PI * (h - 9) / 24)); const fredda = te[i] < 3.5; portata[i] = 1.5; let on = true;
      if (sb > 0) { sb--; el[i] = 1.6; tr[i] = 33; tm[i] = 29 + 0.5 * caso(i); daSb = 0; if (!sb) ciclo = 0; continue; }
      if (fredda) ciclo = 0; else { ciclo++; const giro = 22 + Math.round(4 * caso(Math.floor(i / 25))); if (ciclo > giro) ciclo = 1; on = ciclo <= 10; }
      if (on) { daSb++; el[i] = (fredda ? 2.3 : 1.5) + 0.15 * caso(i + 99); tr[i] = 33 + 0.3 * caso(i + 3); tm[i] = tr[i] + (fredda ? 3.6 : 3.1); if (te[i] < 4 && daSb > 62 + 25 * caso(Math.floor(i / 60))) sb = 5; } else { el[i] = 0.06; tr[i] = 32.5; tm[i] = 32.6; }
    }
    return { t, n, passo: 1, col: { el: el.map((x) => x / 60), tm, tr, portata, te, ur }, avvisi: [], esempio: true };
  }
  // d = tabella letta; o = { soglia [kW] o null, portata [m³/h] o null, freddo } → avvii, durate, sbrinamenti
  function cicli(d, o = {}) {
    const c = d.col, kw = c.el.map((x) => x * 60 / d.passo), p05 = quant(kw, 0.05), p95 = quant(kw, 0.95), soglia = fin(o.soglia) ? o.soglia : p05 + Math.max(0.05, 0.2 * (p95 - p05)), giu = 0.8 * soglia, dT = (i) => (c.tm && c.tr ? c.tm[i] - c.tr[i] : c.dt ? c.dt[i] : NaN), port = (i) => (c.portata && fin(c.portata[i]) ? c.portata[i] : fin(o.portata) ? o.portata : NaN);
    const avvii = [], marce = [], soste = [], sbr = []; let acceso = null, da = null, minOn = 0, minTot = 0, E = 0, Q = 0, conQ = false, s = null, fineSb = -Infinity, inizioVero = false, EQ = 0;
    const chiudiSb = (i) => { if (s) { s.minuti = s.n * d.passo; sbr.push(s); fineSb = d.t[i]; s = null; } };
    for (let i = 0; i < d.n; i++) {
      if (!fin(kw[i])) continue; const salto = i ? d.t[i] - d.t[i - 1] : 0; if (i && (salto > 5 * d.passo || salto < 0)) { chiudiSb(i - 1); acceso = null; da = null; }
      minTot += d.passo; E += kw[i] * d.passo / 60; const on = acceso ? kw[i] >= giu : kw[i] >= soglia;
      if (acceso === null) { acceso = on; da = d.t[i]; inizioVero = false; } else if (on !== acceso) { const dur = d.t[i] - da; if (inizioVero) (acceso ? marce : soste).push(dur); if (on) avvii.push({ t: d.t[i], dopoSb: d.t[i] - fineSb <= 15, te: c.te ? c.te[i] : NaN }); acceso = on; da = d.t[i]; inizioVero = true; }
      if (on) minOn += d.passo; const x = dT(i), g = port(i); if (fin(x) && fin(g)) { const q = B.potenza(g, x) * d.passo / 60 * (o.freddo ? -1 : 1); if (on || x < 0) { Q += q; conQ = true; } EQ += kw[i] * d.passo / 60; }
      if (!o.freddo && fin(x) && x < -0.5 && (on || s)) { if (!s) s = { t: d.t[i], n: 0, kwh: 0, te: c.te ? c.te[i] : NaN, ur: c.ur ? c.ur[i] : NaN }; s.n++; if (fin(g)) s.kwh -= B.potenza(g, x) * d.passo / 60; } else if (s) chiudiSb(i);
    }
    chiudiSb(d.n - 1); const fra = []; for (let i = 1; i < sbr.length; i++) { const x = sbr[i].t - sbr[i - 1].t; if (x < 360) fra.push(x); } const m = media(fra), cv = fra.length >= 4 ? Math.sqrt(media(fra.map((x) => (x - m) ** 2))) / m : null, umidi = sbr.filter((x) => fin(x.te) && fin(x.ur)), secchi = umidi.filter((x) => B.brina(x.te, x.ur).kgPerKwh === 0).length;
    const perOra = new Map(); avvii.forEach((a) => { const k = Math.floor(a.t / 60); perOra.set(k, (perOra.get(k) || 0) + 1); });
    return { soglia, riposo: p05, avvii, marce, soste, sbr, minOn, minTot, giorni: minTot / 1440, E, Q: conQ ? Q : null, cop: conQ && EQ > 0 ? Q / EQ : null, fra, cv, secchi, umidi: umidi.length, maxOra: Math.max(0, ...perOra.values()), vedeSb: !o.freddo && !!((c.tm && c.tr) || c.dt) };
  }
  const cicli63 = {
    n: 63, id: "cicli", titolo: "Accensioni e sbrinamenti", clima: false,
    domanda: "Quante volte si accende la macchina, quanto durano le marce e quanto costano gli sbrinamenti, da una registrazione al minuto.",
    gruppi: [
      { titolo: "Registrazione", campi: [F("minuti", "File al minuto (CSV)", leggiMinuti, { accetta: ".csv,.txt", aiuto: "Data e ora, potenza elettrica e, se ci sono, mandata, ritorno, portata, temperatura esterna e umidità." }), S("modo", "In questi giorni la macchina fa", [["caldo", "Caldo"], ["freddo", "Freddo"]], "caldo"), N("soglia", "È accesa sopra [kW]", null, 0.01, 1000, 2, { facoltativo: true, aiuto: "Vuoto = la trova da sola." }), N("portata", "Portata, se non è nel file [m³/h]", null, 0.01, 10000, 2, { facoltativo: true })], nota: "Servono dati ogni minuto o poco più. Con dati ogni 15 minuti le accensioni brevi non si vedono. Il file non esce dal tuo computer." },
      { titolo: "Limiti della macchina", nota: "Prendili dal manuale: i valori di partenza sono esempi.", campi: [N("max_ora", "Accensioni l'ora al massimo", 6, 1, 60, 0), N("vita_avvii", "Accensioni in tutta la vita", 100000, 1000, 1e7, 0), N("vita_ore", "Ore di marcia in tutta la vita", 50000, 1000, 1e6, 0), N("mesi", "Mesi l'anno come questi", 5, 1, 12, 0)] },
    ],
    calcola(v) {
      const d = v.minuti || minutiEsempio(), r = cicli(d, { soglia: v.soglia, portata: v.portata, freddo: v.modo === "freddo" }); if (!(r.minTot > 0) || r.giorni < 0.04) return { errore: "La registrazione è troppo corta: serve almeno un'ora." };
      if (!r.minOn) return { errore: `La potenza non supera mai ${fmt(r.soglia, 2)} kW: abbassa la soglia di accensione.` }; const veri = r.avvii.filter((a) => !a.dopoSb).length, alG = r.avvii.length / r.giorni, oreM = r.minOn / 60, anno = alG * 30.4 * v.mesi, oreAnno = oreM / r.giorni * 30.4 * v.mesi, mm = r.marce.length ? quant(r.marce, 0.5) : NaN, minSb = somma(r.sbr.map((x) => x.minuti)), kwhSb = somma(r.sbr.map((x) => x.kwh)), fitti = d.passo > 2;
      const fasce = [5, 10, 15, 20, 30, 60, 120, Infinity], conta = fasce.map((a, i) => r.marce.filter((x) => x <= a && (i === 0 || x > fasce[i - 1])).length), etF = fasce.map((a, i) => (i === 0 ? "fino a 5" : a === Infinity ? "oltre 120" : `${fasce[i - 1]}–${a}`)), perG = new Map(); for (let k = Math.floor(d.t[0] / 1440); k <= Math.floor(d.t[d.n - 1] / 1440) && perG.size < 400; k++) perG.set(k, { a: 0, s: 0 }); r.avvii.forEach((a) => { const g = perG.get(Math.floor(a.t / 1440)); if (g) g.a++; }); r.sbr.forEach((a) => { const g = perG.get(Math.floor(a.t / 1440)); if (g) g.s++; });
      const cl = CLASSI_T.concat(0).map(() => ({ a: 0, m: 0, s: 0 })); if (d.col.te) { for (let i = 0; i < d.n; i++) if (fin(d.col.te[i])) cl[classeT(d.col.te[i])].m += d.passo; r.avvii.forEach((a) => { if (fin(a.te)) cl[classeT(a.te)].a++; }); r.sbr.forEach((a) => { if (fin(a.te)) cl[classeT(a.te)].s++; }); } const giorni = [...perG]; const regolari = r.cv !== null && r.cv < 0.08;
      return {
        frase: `In ${fmt(r.giorni, 1)} giorni la macchina si è accesa ${fmt(r.avvii.length)} volte, ${fmt(alG, 1)} al giorno${fin(mm) ? `, con marce di solito di ${fmt(mm)} minuti` : ""}.${r.sbr.length ? ` Ha sbrinato ${fmt(r.sbr.length)} ${r.sbr.length === 1 ? "volta" : "volte"}.` : ""}`,
        cifre: [{ v: alG, dec: 1, et: "accensioni al giorno", nota: veri < r.avvii.length ? `${fmt(r.avvii.length - veri)} subito dopo uno sbrinamento` : undefined }, { v: r.maxOra, et: "accensioni nell'ora peggiore", nota: `limite scritto: ${fmt(v.max_ora)}` }, { v: mm, dec: 0, u: "minuti", et: "durata tipica di una marcia" }, { v: 100 * r.minOn / r.minTot, u: "%", et: "del tempo accesa" }, ...(r.vedeSb ? [{ v: minSb / r.giorni, dec: 0, u: "minuti/giorno", et: "di sbrinamento", nota: kwhSb > 0 ? `${fmt(kwhSb / r.giorni, 1)} kWh al giorno tolti all'impianto` : undefined }] : []), ...(r.cop !== null && r.cop > 0 ? [{ v: r.cop, dec: 2, et: v.modo === "freddo" ? "EER del periodo" : "COP del periodo", nota: "attese e sbrinamenti compresi" }] : [])].map((x) => (Number.isNaN(x.v) ? { ...x, v: "—", u: undefined } : x)),
        avvisi: [...(d.esempio ? [{ testo: "Stai vedendo una registrazione INVENTATA di tre giorni: serve solo da esempio. Scegli il tuo file per avere il tuo risultato.", grave: true }] : []), ...(fitti ? [{ testo: `C'è un dato ${passoTesto(d.passo)}: le marce e le soste più brevi di ${fmt(2 * d.passo)} minuti non si vedono. ${d.passo >= 10 ? "Il conto delle accensioni NON è affidabile: serve una registrazione al minuto." : "Le accensioni vere possono essere di più."}`, grave: d.passo >= 10 }] : []), ...(r.maxOra > v.max_ora ? [{ testo: `Nell'ora peggiore si è accesa ${fmt(r.maxOra)} volte, oltre il limite scritto. Guarda potenza minima, litri in circolo e terminali aperti.`, grave: true }] : []),
          ...(regolari ? [{ testo: `Gli sbrinamenti arrivano quasi sempre ogni ${fmt(media(r.fra))} minuti. Se succede anche con aria secca, la macchina non guarda la brina vera: fai controllare sonde, batteria e carica del gas.` }] : []), ...(r.secchi ? [{ testo: `${fmt(r.secchi)} sbrinamenti su ${fmt(r.umidi)} sono avvenuti con aria che non dovrebbe dare brina: fai controllare sonde, batteria e carica del gas. È un indizio, non una prova.`, grave: r.secchi > r.umidi / 3 }] : []), ...(!r.vedeSb && v.modo === "caldo" ? [{ testo: "Senza mandata e ritorno gli sbrinamenti non si possono riconoscere." }] : []), ...(r.giorni < 2 ? [{ testo: "Meno di due giorni: troppo poco per stimare l'anno." }] : []), ...d.avvisi.map((testo) => ({ testo }))],
        grafici: [{ titolo: "Quanto durano le marce", tipo: "barre", x: etF, serie: [{ nome: "marce", y: conta, colore: 1 }], assex: "minuti", assey: "numero di marce", decy: 0 }, ...(giorni.length > 1 ? [{ titolo: "Accensioni e sbrinamenti di ogni giorno", tipo: "barre", x: giorni.map(([k]) => dataMin(k * 1440).slice(0, 5)), serie: [{ nome: "accensioni", y: giorni.map(([, g]) => g.a), colore: 1 }, ...(r.vedeSb ? [{ nome: "sbrinamenti", y: giorni.map(([, g]) => g.s), colore: 2 }] : [])], assey: "al giorno", decy: 0 }] : [])],
        tabelle: [...(cl.some((c) => c.m) ? [{ titolo: "Accensioni per temperatura esterna", testa: ["T esterna [°C]", "Ore registrate", "Accensioni l'ora", "Sbrinamenti l'ora"], dec: [null, 1, 2, 2], righe: cl.map((c, i) => [nomeClasse(i), c.m / 60, c.m ? 60 * c.a / c.m : null, c.m ? 60 * c.s / c.m : null]).filter((y) => y[1] > 0) }] : []),
          { titolo: "Se fosse così ogni giorno", testa: ["Voce", "Valore"], dec: [null, 0], righe: [["Accensioni l'anno", anno], ["Ore di marcia l'anno", oreAnno], ["Anni per consumare le accensioni", anno > 0 ? v.vita_avvii / anno : Infinity], ["Anni per consumare le ore", v.vita_ore / oreAnno], ["Elettricità a macchina ferma [kWh/anno]", Math.max(0, r.riposo) * (8766 - oreAnno)]], nota: `Calcolato su ${fmt(v.mesi)} mesi l'anno uguali ai giorni registrati. Macchina accesa sopra ${fmt(r.soglia, 2)} kW.` },
          ...(r.sbr.length ? [{ titolo: "Sbrinamenti", testa: ["Inizio", "Durata [minuti]", "Calore tolto [kWh]", "T esterna [°C]", "Umidità [%]"], dec: [null, 0, 2, 1, 0], righe: r.sbr.slice(0, 20).map((x) => [`${dataMin(x.t)} ${due(Math.floor(x.t / 60) % 24)}:${due(Math.floor(x.t % 60))}`, x.minuti, x.kwh > 0 ? x.kwh : null, ver(x.te), ver(x.ur)]), nota: r.sbr.length > 20 ? `I primi 20 su ${r.sbr.length}.` : undefined }] : [])],
      };
    },
    metodo: ["Accensione = la potenza passa da sotto a sopra la soglia; si spegne quando scende sotto l'80 % della soglia, così le piccole oscillazioni non contano. Senza soglia scritta: consumo a riposo più un quinto della differenza fra marcia e riposo.", "Sbrinamento = acqua di mandata più fredda del ritorno di oltre 0,5 K con la macchina accesa. Calore tolto = 1,163 · portata · salto.", "Un'aria che non dà brina: con la superficie della batteria 8 K sotto l'aria, l'acqua contenuta non basta a depositarsi come ghiaccio.", "COP del periodo = calore dato meno calore tolto, diviso tutta l'elettricità."],
    limiti: ["Le marce tagliate dall'inizio o dalla fine della registrazione non entrano nelle durate.", "Alcune macchine sbrinano fermando il circolatore: in quel caso lo sbrinamento non si vede dall'acqua.", "Gli anni di vita sono una proporzione semplice, non una previsione di guasto."],
    fonti: [["Bilancio di energia", null], ["Equazioni dell'aria umida: ASHRAE Handbook Fundamentals 2017, cap. 1", null]],
  };

  const API = { strumenti: [resa57, firma58, scheda59, verbale60, diagnosi61, perdita62, cicli63], istante, colonna, dividi, leggiTabella, leggiMisure, leggiMinuti, leggiCurva, serieDaGiorni, giornalieri, resaContatori, firmaGiorni, macchinaGiorno, curvaEsempio, parziale, leggiPunto, tara, limiteCaldo, limiteFreddo, esitoProva, collaudo, diagnosi, deriva, caloMisure, minutiEsempio, cicli };
  (radice.EUGENIO_PDC_STRUMENTI = radice.EUGENIO_PDC_STRUMENTI || []).push(...API.strumenti);
  if (typeof module !== "undefined" && module.exports) module.exports = API;
})(typeof self !== "undefined" ? self : globalThis);
