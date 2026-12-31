"use strict";
// Curve di carico e file meteo letti SOLO nel browser (26/12/2026, «Calcolo FV in autoconsumo»): CSV/TXT, .xlsx e .ods,
// questi ultimi con fflate (già in lib/). Nessuna richiesta di rete: il file dell'utente non esce dal computer.
//
//  await EUGENIO_CURVE.leggi(file, { fflate, anno, colonna, fuso })
//     file   = File del browser (oppure { nome, byte: Uint8Array })     fuso = "civile" (predefinito) | "solare" | "utc":
//                                                                       vale solo per gli orari senza fuso scritto
//   → { anno, anni: [{ anno, copertura }], passoMinuti, ore: [8760] (kWh per ora civile, null = mancante), copertura (0-1),
//       quarti: null | [4 × [8760]] (kWh di ogni quarto d'ora, dai file con passo fino a 30 minuti), misurate, mancanti, kwh, formato, colonna, colonne: [nomi], composta, avvisi: [testi] }
//  await EUGENIO_CURVE.leggiRighe(file, { fflate, colonna, fuso })        i valori come stanno nel file, senza calendario di
//     8.760 ore: tutti gli anni, doppioni e negativi compresi (per chi controlla i dati, firma_energetica.js)
//   → { passo, formato, righe: [{ a, mese, g, min, kwh|null, ms?, piega? }], colonna, colonne, avvisi, foglio }
//  await EUGENIO_CURVE.leggiMeteo(file, { fflate })
//   → { ghi, dhi, t: [8760] (ora d'inizio), riferimento: "solare" | "utc" | null, copertura, formato, avvisi }
//
//  Formati delle curve (separatore ; tabulazione o ,), con le righe di titolo e i commenti (#) saltati:
//   ora      data;ORA;kWh                     file orario della skill load-curve (ORA da 1 a 24 = fine dell'ora) e il suo .xlsx
//   giorno   Giorno;00:00-00:15;…             file quartorario del portale e-distribuzione (24/25 o 96/100 valori per riga); il
//                                             giorno del ritorno all'ora solare può avere due righe: si sommano
//   righe    data_ora;kWh    id;data;ora;kWh  un valore per riga, ora d'inizio o di fine (riconosciuta), anche con Z o +02:00
//   colonne  data_ora;<nome1>;<nome2>…        una colonna per utenza: si sceglie quale
//  Calendario: 8.760 ore civili italiane, 29 febbraio tolto; l'ora che manca a marzo vale 0, la doppia di ottobre è sommata.
//  Un'ora a cui manca un quarto d'ora è mancante: vuoto non è zero. Più anni nel file → l'anno più completo.
(function (radice) {
  const ORE = 8760, MAX_BYTE = 60e6, MAX_XML = 400e6;
  const GIORNI = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
  const INIZIO = GIORNI.map((_, i) => GIORNI.slice(0, i).reduce((a, b) => a + b, 0));
  const NUM = () => radice.EUGENIO_NUMERI || (typeof require === "function" ? require("./numeri.js") : null);
  const F = (v) => { const n = NUM(); return n ? n.formato(v) : String(v); };
  const bisestile = (a) => (a % 4 === 0 && a % 100 !== 0) || a % 400 === 0;
  const giorniDi = (a, m) => (m === 2 && bisestile(a) ? 29 : GIORNI[m - 1]);
  const ultimaDomenica = (a, m0) => { const d = new Date(Date.UTC(a, m0 + 1, 0)); return d.getUTCDate() - d.getUTCDay(); };
  const cambioMarzo = (d) => d.mese === 3 && d.g === ultimaDomenica(d.a, 2);
  const cambioOttobre = (d) => d.mese === 10 && d.g === ultimaDomenica(d.a, 9);
  const slot = (mese, g, h) => (mese === 2 && g === 29 ? -1 : (INIZIO[mese - 1] + g - 1) * 24 + h);
  const scarto = (ms) => { const a = new Date(ms).getUTCFullYear();       // ore da UTC all'ora italiana
    return ms >= Date.UTC(a, 2, ultimaDomenica(a, 2), 1) && ms < Date.UTC(a, 9, ultimaDomenica(a, 9), 1) ? 2 : 1; };
  const daUtc = (ms, ore = scarto(ms)) => { const x = new Date(ms + ore * 3600000);
    return { a: x.getUTCFullYear(), mese: x.getUTCMonth() + 1, g: x.getUTCDate(), min: x.getUTCHours() * 60 + x.getUTCMinutes() }; };
  const inUtc = (d) => Date.UTC(d.a, d.mese - 1, d.g, 0, d.min);

  // ------------------------------------------------------------------ dal file alle righe
  function decodifica(b) {
    try { return new TextDecoder("utf-8", { fatal: true }).decode(b); } catch (e) { return new TextDecoder("windows-1252").decode(b); }
  }
  // CSV: separatore dalla prima riga di dati; le virgolette proteggono il separatore
  function righeCsv(testo) {
    const linee = testo.replace(/^\uFEFF/, "").split(/\r\n|\n|\r/).filter((r) => r.trim() && !r.startsWith("#"));
    const conta = (c) => Math.max(0, ...linee.slice(0, 40).map((r) => r.split(c).length - 1));
    const sep = conta(";") ? ";" : conta("\t") ? "\t" : ",";
    const taglia = (r) => {
      if (!r.includes('"')) return r.split(sep).map((x) => x.trim());
      const out = []; let c = "", dentro = false;
      for (const ch of r) { if (ch === '"') dentro = !dentro; else if (ch === sep && !dentro) { out.push(c.trim()); c = ""; } else c += ch; }
      out.push(c.trim());
      return out;
    };
    return { righe: linee.map(taglia), sep };
  }
  const xmlTesto = (s) => s.replace(/<[^>]*>/g, "").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, '"').replace(/&apos;/g, "'")
    .replace(/&#x([0-9a-f]+);/gi, (_, x) => String.fromCodePoint(parseInt(x, 16))).replace(/&#(\d+);/g, (_, x) => String.fromCodePoint(+x)).replace(/&amp;/g, "&");
  const attr = (s, n) => { const m = s.match(new RegExp(`(?:^|\\s)${n}="([^"]*)"`)); return m ? m[1] : null; };
  const due = (n) => String(n).padStart(2, "0");
  function dataExcel(v, d1904) {                  // numero di serie → «2025-01-31 13:15» (o la sola ora se è < 1)
    const minuti = Math.round((v % 1) * 1440), giorni = Math.floor(v), ora = `${due(Math.floor(minuti / 60) % 24)}:${due(minuti % 60)}`;
    if (v < 1) return ora;
    const d = new Date(Date.UTC(1899, 11, 30) + (giorni + (d1904 ? 1462 : 0) + (minuti === 1440 ? 1 : 0)) * 86400000);
    return `${d.getUTCFullYear()}-${due(d.getUTCMonth() + 1)}-${due(d.getUTCDate())} ${ora}`;
  }
  function apri(ff, byte, serve) {
    let tot = 0;
    return ff.unzipSync(byte, { filter: (f) => { if (!serve(f.name)) return false; tot += f.originalSize || 0;
      if (tot > MAX_XML) throw new Error("il foglio di calcolo è troppo grande: salva la curva in CSV"); return true; } });
  }
  function fogliXlsx(ff, byte) {
    const f = apri(ff, byte, (n) => /^xl\/(workbook\.xml|_rels\/workbook\.xml\.rels|sharedStrings\.xml|styles\.xml|worksheets\/[^/]+\.xml)$/i.test(n));
    const t = (n) => (f[n] ? ff.strFromU8(f[n]) : "");
    const wb = t("xl/workbook.xml"), rels = t("xl/_rels/workbook.xml.rels"), stili = t("xl/styles.xml"), d1904 = /date1904="(1|true)"/.test(wb);
    if (!wb) throw new Error("il file non è un foglio Excel leggibile");
    const testi = [...t("xl/sharedStrings.xml").matchAll(/<(?:\w+:)?si\b[^>]*>([\s\S]*?)<\/(?:\w+:)?si>/g)]
      .map((m) => [...m[1].replace(/<(?:\w+:)?rPh\b[\s\S]*?<\/(?:\w+:)?rPh>/g, "").matchAll(/<(?:\w+:)?t\b[^>]*>([\s\S]*?)<\/(?:\w+:)?t>/g)].map((x) => xmlTesto(x[1])).join(""));
    const formati = new Map([...stili.matchAll(/<(?:\w+:)?numFmt\b([^>]*)>/g)].map((m) => [attr(m[1], "numFmtId"), xmlTesto(attr(m[1], "formatCode") || "")]));
    const xf = (stili.match(/<(?:\w+:)?cellXfs\b[\s\S]*?<\/(?:\w+:)?cellXfs>/) || [""])[0];
    const data = [...xf.matchAll(/<(?:\w+:)?xf\b([^>]*)>/g)].map((m) => { const id = attr(m[1], "numFmtId") || "0", n = +id;
      return (n >= 14 && n <= 22) || (n >= 45 && n <= 47) || /[ymdhs]/i.test((formati.get(id) || "").replace(/"[^"]*"|\\.|\[(?!h|m|s)[^\]]*\]|General|Standard/gi, "")); });
    const dove = new Map([...rels.matchAll(/<(?:\w+:)?Relationship\b([^>]*)>/g)].map((m) => [attr(m[1], "Id"), attr(m[1], "Target")]));
    const colonna = (r) => { let c = 0; for (const ch of r) { const k = ch.charCodeAt(0); if (k < 65) break; c = c * 26 + k - 64; } return c - 1; };
    return [...wb.matchAll(/<(?:\w+:)?sheet\b([^>]*)>/g)].map((m) => ({ nome: xmlTesto(attr(m[1], "name") || ""), righe: () => {
      const tg = (dove.get(attr(m[1], "r:id")) || "").replace(/^\/?(xl\/)?/, "xl/"), xml = t(tg), out = [];
      for (const r of xml.matchAll(/<(?:\w+:)?row\b[^>]*?(?:\/>|>([\s\S]*?)<\/(?:\w+:)?row>)/g)) {
        const riga = []; let pros = 0;
        for (const c of (r[1] || "").matchAll(/<(?:\w+:)?c\b([^>]*?)(?:\/>|>([\s\S]*?)<\/(?:\w+:)?c>)/g)) {
          const rif = attr(c[1], "r"), tipo = attr(c[1], "t"), i = rif ? colonna(rif) : pros; pros = i + 1;
          if (i > 400) continue;
          const v = ((c[2] || "").match(/<(?:\w+:)?v\b[^>]*>([\s\S]*?)<\/(?:\w+:)?v>/) || [])[1];
          let x = "";
          if (tipo === "s") x = testi[+v] || "";
          else if (tipo === "inlineStr") x = [...(c[2] || "").matchAll(/<(?:\w+:)?t\b[^>]*>([\s\S]*?)<\/(?:\w+:)?t>/g)].map((y) => xmlTesto(y[1])).join("");
          else if (tipo === "str" || tipo === "d") x = xmlTesto(v || "");
          else if (tipo !== "e" && tipo !== "b" && v !== undefined && v !== "") { x = Number(v); if (data[+(attr(c[1], "s") || 0)]) x = dataExcel(x, d1904); }
          riga[i] = x;
        }
        for (let i = 0; i < riga.length; i++) if (riga[i] === undefined) riga[i] = "";
        if (riga.some((x) => x !== "")) out.push(riga);
      }
      return out;
    } }));
  }
  function fogliOds(ff, byte) {
    const f = apri(ff, byte, (n) => n === "content.xml");
    if (!f["content.xml"]) throw new Error("il file non è un foglio ODS leggibile");
    const xml = ff.strFromU8(f["content.xml"]);
    return [...xml.matchAll(/<table:table\s([^>]*)>([\s\S]*?)<\/table:table>/g)].map((m) => ({ nome: xmlTesto(attr(m[1], "table:name") || ""), righe: () => {
      const out = [];
      for (const r of m[2].matchAll(/<table:table-row\b([^>]*?)(?:\/>|>([\s\S]*?)<\/table:table-row>)/g)) {
        const riga = [];
        for (const c of (r[2] || "").matchAll(/<table:(?:covered-)?table-cell\b([^>]*?)(?:\/>|>([\s\S]*?)<\/table:(?:covered-)?table-cell>)/g)) {
          const tipo = attr(c[1], "office:value-type"), n = Math.min(+(attr(c[1], "table:number-columns-repeated") || 1), 400 - riga.length);
          let x = "";
          if (tipo === "float" || tipo === "currency" || tipo === "percentage") x = Number(attr(c[1], "office:value"));
          else if (tipo === "date") x = attr(c[1], "office:date-value") || "";
          else if (tipo === "time") { const h = (attr(c[1], "office:time-value") || "").match(/PT(\d+)H(\d+)M/); x = h ? `${due(+h[1])}:${due(+h[2])}` : ""; }
          else if (c[2]) x = [...c[2].matchAll(/<text:p\b[^>]*>([\s\S]*?)<\/text:p>/g)].map((y) => xmlTesto(y[1])).join(" ").trim();
          for (let i = 0; i < n; i++) riga.push(x);
        }
        while (riga.length && riga[riga.length - 1] === "") riga.pop();
        const ripeti = riga.length ? Math.min(+(attr(r[1], "table:number-rows-repeated") || 1), 40000) : 0;
        for (let i = 0; i < ripeti; i++) out.push(riga);
      }
      return out;
    } }));
  }
  async function byteDi(file) {
    if (file.byte) return file.byte instanceof Uint8Array ? file.byte : new Uint8Array(file.byte);
    if (file.size > MAX_BYTE) throw new Error("il file supera 60 MB");
    return new Uint8Array(await file.arrayBuffer());
  }
  // → [{ nome, righe(), foglio: true|false }]
  async function apriFile(file, ff) {
    const b = await byteDi(file), nome = (file.name || file.nome || "").toLowerCase();
    if (!b.length) throw new Error("il file è vuoto");
    if (b[0] === 0xd0 && b[1] === 0xcf) throw new Error("il vecchio formato .xls non si legge: salvalo come .xlsx, .ods o .csv");
    if (b[0] === 0x50 && b[1] === 0x4b) {
      if (!ff) throw new Error("lettore dei fogli di calcolo non disponibile: salva la curva in CSV");
      const testa = decodifica(b.slice(0, 200));
      return (nome.endsWith(".ods") || testa.includes("opendocument.spreadsheet") ? fogliOds(ff, b) : fogliXlsx(ff, b)).map((x) => ({ ...x, foglio: true }));
    }
    const { righe, sep } = righeCsv(decodifica(b));
    return [{ nome: "", righe: () => righe, foglio: false, sep }];
  }

  // ------------------------------------------------------------------ date, ore, numeri
  // «2025-01-31 13:15», «31/01/2025 13.15», «20250131», «20250131:1310», con secondi e fuso facoltativi → { a, mese, g, min|null, fuso|null }
  function leggiData(s) {
    s = String(s === null || s === undefined ? "" : s).trim();
    const CODA = "(?:[ T:]+(\\d{1,2})[:.]?(\\d{2})(?:[:.]\\d{2}(?:[.,]\\d+)?)?)?\\s*(Z|UTC|[+-]\\d{2}:?\\d{2})?$";
    let m = s.match(new RegExp(`^(\\d{4})[-/.]?(\\d{2})[-/.]?(\\d{2})${CODA}`)), d = null;
    if (m) d = { a: +m[1], mese: +m[2], g: +m[3] };
    else { m = s.match(new RegExp(`^(\\d{1,2})[/.-](\\d{1,2})[/.-](\\d{4}|\\d{2})${CODA}`)); if (m) d = { a: +m[3] < 100 ? 2000 + +m[3] : +m[3], mese: +m[2], g: +m[1] }; }
    if (!d || d.a < 1990 || d.a > 2100 || d.mese < 1 || d.mese > 12 || d.g < 1 || d.g > giorniDi(d.a, d.mese)) return null;
    d.min = m[4] === undefined ? null : +m[4] * 60 + +m[5];
    if (d.min !== null && (d.min > 1440 || +m[5] > 59)) return null;
    const z = m[6];
    d.fuso = !z ? null : /^(Z|UTC)$/.test(z) ? 0 : (z[0] === "-" ? -1 : 1) * (+z.slice(1, 3) * 60 + +z.slice(-2));
    return d;
  }
  // «13», «13:15», «13.15», «00:00-00:15» (vale l'inizio), «24:00» → { min, intera } o null
  function leggiOra(v) {
    const s = String(v).trim(), m = s.match(/^(\d{1,2})(?:[:.](\d{2}))?(?::\d{2})?(?:\s*[-–]\s*\d{1,2}[:.]\d{2}(?::\d{2})?)?$/);
    if (!m || +m[1] > 25 || +(m[2] || 0) > 59) return null;
    return { h: +m[1], min: +m[1] * 60 + +(m[2] || 0), intera: m[2] === undefined, intervallo: /[-–]/.test(s) };
  }
  // separatore decimale deciso su tutti i valori del file, non sui primi: senza virgole il punto è decimale («1.234» = 1,234 kWh);
  // se il file li mescola valgono tutti e due come decimali, con un avviso (31/12/2026)
  function lettoreNumeri(campione, sep, avvisi) {
    const N = NUM();
    if (N && N.mescolati(campione)) { if (avvisi) avvisi.push(N.AVVISO_MESCOLATI); return (x) => (typeof x === "number" ? (Number.isFinite(x) ? x : null) : N.daMescolato(x)); }
    let virgole = 0, puntoDopo = 0, virgolaDopo = 0;
    for (const x of campione) { if (typeof x !== "string") continue; const v = x.lastIndexOf(","), p = x.lastIndexOf("."); if (v >= 0) virgole++; if (v >= 0 && p > v) puntoDopo++; if (p >= 0 && v > p) virgolaDopo++; }
    const virgola = virgole > 0 && puntoDopo <= virgolaDopo && sep !== ",";
    return (x) => {
      if (typeof x === "number") return Number.isFinite(x) ? x : null;
      let t = String(x === null || x === undefined ? "" : x).replace(/[\s\u00a0'"]/g, "");
      if (!t) return null;
      if (virgola) t = t.replace(/\./g, "").replace(",", "."); else t = t.replace(/,/g, "");
      if ((t.match(/\./g) || []).length > 1) t = t.replace(/\./g, "");
      return /^[-+]?(\d+\.?\d*|\.\d+)(e[-+]?\d+)?$/i.test(t) ? Number(t) : null;
    };
  }
  const norm = (c) => String(c === null || c === undefined ? "" : c).normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
  // unità dal titolo della colonna: fattore verso kWh dell'intervallo (kW medi → × ore del passo)
  function unita(titolo) {
    const t = String(titolo || "").toLowerCase();
    if (/\bmwh\b/.test(t)) return { f: 1000 };
    if (/\bkwh\b/.test(t)) return { f: 1 };
    if (/\bwh\b/.test(t)) return { f: 0.001 };
    if (/\bmw\b/.test(t)) return { f: 1000, potenza: true };
    if (/\bkw\b/.test(t)) return { f: 1, potenza: true };
    if (/\bw\b/.test(t)) return { f: 0.001, potenza: true };
    return { f: 1 };
  }

  // ------------------------------------------------------------------ dalle righe ai valori di ogni utenza
  // → { formato, passo, colonne, serie: Map(nome → [{ a, mese, g, min, kwh|null }]) , avvisi }
  function tabella(righe, sep) {
    let i0 = -1, iD = -1;
    for (let i = 0; i < Math.min(righe.length, 60) && i0 < 0; i++) for (let c = 0; c < Math.min(6, righe[i].length); c++) if (leggiData(righe[i][c])) { i0 = i; iD = c; break; }
    if (i0 < 0) return null;
    let testa = i0 > 0 ? righe[i0 - 1] : [];
    if (testa.filter((x) => x !== "").length < 2) testa = [];
    const nomi = testa.map(norm), corpo = righe.slice(i0).filter((r) => leggiData(r[iD]));
    const largo = Math.max(...corpo.slice(0, 50).map((r) => r.length)), col = [...Array(largo).keys()].filter((c) => c !== iD);
    const iId = col.find((c) => /^(id|pod|codice|cod|codice pod|edificio|sede|utenza|matricola)$/.test(nomi[c] || "") || corpo.slice(0, 5).every((r) => /^IT\d{3}E\w{8,9}$/i.test(String(r[c] || ""))));
    const dopo = col.filter((c) => c !== iId);
    return { testa, nomi, corpo, iD, iId, dopo, sep };
  }
  function interpreta(righe, sep, { fuso = "civile" } = {}) {
    const T = tabella(righe, sep);
    if (!T) throw new Error("non trovo una colonna con le date: controlla i formati accettati");
    const { testa, nomi, corpo, iD, iId, dopo } = T, avvisi = [];
    const idDi = (r) => (iId === undefined ? "" : String(r[iId]));
    // colonne con intestazioni a orario (00:00-00:15, 1, 2 … 24) o 23-25 / 92-100 valori per riga → una riga per giorno
    const valori = dopo.filter((c) => leggiOra(testa[c] === undefined ? "" : testa[c]) || /^(h|ora|q)? ?\d{1,3}$/.test(nomi[c] || ""));
    let gc = valori.length >= 23 ? valori : [];
    if (!gc.length) { const n = dopo.filter((c) => corpo.slice(0, 20).some((r) => r[c] !== "" && r[c] !== undefined)); if ([23, 24, 25, 92, 96, 100].includes(n.length)) gc = n; }
    const grezzi = new Map(), metti = (id, x) => { if (!grezzi.has(id)) grezzi.set(id, []); grezzi.get(id).push(x); };
    let formato, passo = 0, numero;

    if (gc.length) {
      formato = "giorno"; passo = gc.length > 30 ? 15 : 60;
      const per = 1440 / passo, u = unita(testa[iD]);
      numero = lettoreNumeri(corpo.flatMap((r) => gc.map((c) => r[c])), sep, avvisi);
      for (const r of corpo) {
        const d = leggiData(r[iD]), v = gc.map((c) => numero(r[c]));
        let n = v.length; while (n > per - 60 / passo && v[n - 1] === null) n--;
        // 25 ore a ottobre: dalla quarta in poi si torna indietro di una; 23 a marzo: si salta quella che manca
        const g25 = n > per && cambioOttobre(d), g23 = n === per - 60 / passo && cambioMarzo(d), k3 = 180 / passo, k2 = 120 / passo;
        if (n > per && !g25) n = per;
        for (let k = 0; k < Math.max(n, g25 || g23 ? 0 : per); k++) {
          const q = g25 && k >= k3 ? k - 60 / passo : g23 && k >= k2 ? k + 60 / passo : k;
          metti(idDi(r), { a: d.a, mese: d.mese, g: d.g, min: q * passo, kwh: k < v.length && v[k] !== null ? v[k] * u.f : null, piega: g25 && k >= k3 && k < k3 + 60 / passo, riga: true });
        }
      }
    } else {
      // colonna dell'ora separata dalla data
      const conOra = corpo.slice(0, 200).some((r) => { const d = leggiData(r[iD]); return d.min !== null && d.min > 0; });
      let iO = conOra ? undefined : dopo.find((c) => /^(ora|hour|h|ore|orario|ora inizio|ora fine|hh|quarto|interval+o)$/.test(nomi[c] || "") && corpo.slice(0, 30).every((r) => leggiOra(r[c])));
      if (iO === undefined && !conOra) iO = dopo.find((c) => c === iD + 1 && corpo.slice(0, 60).every((r) => leggiOra(r[c])) && new Set(corpo.slice(0, 24).map((r) => String(r[c]))).size > 12);
      if (!conOra && iO === undefined) throw new Error("il file ha un valore al giorno o meno: serve una curva oraria o quartoraria");
      let vc = dopo.filter((c) => c !== iO), scelta = vc.filter((c) => /\b[mk]?wh?\b|energia|consumo|prelievo|valore|value|import|attiva/.test(nomi[c] || "") && !/immiss|reattiv|export|costo|prezzo/.test(nomi[c] || ""));
      numero = lettoreNumeri(corpo.flatMap((r) => (scelta.length ? scelta : vc).map((c) => r[c])), sep, avvisi);
      vc = vc.filter((c) => corpo.slice(0, 400).some((r) => numero(r[c]) !== null));
      if (scelta.length === 1 && iId === undefined && vc.length > 1 && vc.length <= 4) vc = scelta;
      if (iId !== undefined) vc = (scelta.length ? scelta : vc).slice(0, 1);
      if (!vc.length) throw new Error("non trovo una colonna con i consumi in kWh");
      formato = iO !== undefined && testa.length ? "ora" : vc.length > 1 ? "colonne" : "righe";
      const ore = iO === undefined ? [] : corpo.slice(0, 3000).map((r) => leggiOra(r[iO])), interaFine = ore.length && ore.every((o) => o && o.intera) && !ore.some((o) => o.h === 0);
      const letti = corpo.map((r) => { const d = leggiData(r[iD]); let min = d.min || 0;
        if (iO !== undefined) { const o = leggiOra(r[iO]); if (!o) return null; min = interaFine ? (o.h - 1) * 60 : o.min; }
        return { d, min, r }; }).filter(Boolean);
      // passo: differenza più frequente tra righe vicine della stessa utenza
      const conta = new Map(); let prec = null;
      for (const x of letti.slice(0, 5000)) { const t = Date.UTC(x.d.a, x.d.mese - 1, x.d.g, 0, x.min), id = idDi(x.r); if (prec && prec.id === id && t > prec.t) { const k = (t - prec.t) / 60000; conta.set(k, (conta.get(k) || 0) + 1); } prec = { t, id }; }
      passo = [...conta.entries()].sort((a, b) => b[1] - a[1])[0]; passo = passo ? passo[0] : 60;
      if (passo > 60) throw new Error("il passo dei dati è più lungo di un'ora: serve una curva oraria o quartoraria");
      if (60 % passo) throw new Error(`passo dei dati di ${passo} minuti: servono 60, 30, 15, 10 o 5 minuti`);
      // orari di fine intervallo: 24:00, titolo «fine», oppure ogni utenza comincia da 00:<passo> e finisce a 00:00
      const primo = letti[0], ultimo = letti[letti.length - 1];
      const fine = !interaFine && !(iO !== undefined && ore.some((o) => o && o.intervallo)) && (letti.some((x) => x.min === 1440) || /\bfine\b|\bend\b/.test(`${nomi[iD] || ""} ${iO === undefined ? "" : nomi[iO]}`)
        || (primo.min === passo && ultimo.min === 0 && primo.d.g === 1));
      if (fine) avvisi.push("Gli orari del file sono quelli di fine intervallo: li ho riportati all'inizio.");
      const conFuso = letti.some((x) => x.d.fuso !== null);
      for (const { d, min, r } of letti) {
        let x;
        if (d.fuso !== null || fuso !== "civile") { const ms = Date.UTC(d.a, d.mese - 1, d.g, 0, min - (fine ? passo : 0)) - (d.fuso !== null ? d.fuso : fuso === "solare" ? 60 : 0) * 60000; x = daUtc(ms); x.ms = ms; }
        else if (interaFine && min >= 1440) x = { a: d.a, mese: d.mese, g: d.g, min: 1380, piega: true };                       // ora 25 di ottobre
        else { const y = new Date(Date.UTC(d.a, d.mese - 1, d.g, 0, min - (fine ? passo : 0))); x = { a: y.getUTCFullYear(), mese: y.getUTCMonth() + 1, g: y.getUTCDate(), min: y.getUTCHours() * 60 + y.getUTCMinutes() }; }
        for (const c of vc) { const u = unita(testa[c]), v = numero(r[c]);
          metti(iId !== undefined ? idDi(r) : vc.length > 1 ? String(testa[c] || `colonna ${c + 1}`) : "", { ...x, kwh: v === null ? null : v * u.f * (u.potenza ? passo / 60 : 1) }); }
      }
      if (vc.some((c) => unita(testa[c]).potenza)) avvisi.push("I valori sono potenze: li ho moltiplicati per la durata dell'intervallo.");
      if (conFuso) avvisi.push("Gli orari hanno il fuso scritto: li ho riportati all'ora italiana.");
    }
    if (passo < 60) avvisi.push(passo <= 30 ? `Dati ogni ${passo} minuti: usati a quarti d'ora.` : `Dati ogni ${passo} minuti: sommati nelle ore.`);
    return { formato, passo, grezzi, avvisi, conFuso: fuso !== "civile" };
  }

  // valori di una utenza → anno → { v: [8760], n: letti per ora }
  function inOre(lista, passo, avvisi) {
    const per = 60 / passo, visti = new Map();
    let doppi = 0, diversi = 0, negativi = 0;
    for (const x of lista) {
      if (x.kwh !== null && x.kwh < 0) { negativi++; x.kwh = null; }
      const k = inUtc(x), y = visti.get(k);
      if (!y) { visti.set(k, { ...x, volte: 1 }); continue; }
      if (x.ms !== undefined && y.ms === x.ms) { doppi++; if (x.kwh !== null) y.kwh = x.kwh; continue; }
      // ora doppia, o seconda riga del portale (dove una delle due vale zero)
      if (cambioOttobre(x) && ((x.min >= 120 && x.min < 180) || !x.kwh || !y.kwh)) { if (x.kwh !== null) y.kwh = (y.kwh || 0) + x.kwh; y.volte++; continue; }
      doppi++; if (x.kwh !== null && y.kwh !== null && Math.abs(x.kwh - y.kwh) > 1e-9) diversi++;
      if (x.kwh !== null) y.kwh = x.kwh;
    }
    if (doppi) avvisi.push(`${F(doppi)} valori ripetuti per lo stesso orario${diversi ? `, ${diversi} diversi` : ""}: vale l'ultimo.`);
    if (negativi) avvisi.push(`${F(negativi)} valori negativi scartati: sono contati come mancanti.`);
    const anni = new Map();
    for (const x of visti.values()) {
      const s = slot(x.mese, x.g, Math.floor(x.min / 60));
      if (s < 0) continue;
      let a = anni.get(x.a);
      if (!a) { a = { v: new Float64Array(ORE), n: new Uint8Array(ORE), q: passo <= 30 ? new Float64Array(4 * ORE) : null }; anni.set(x.a, a); }
      if (x.kwh !== null) { a.v[s] += x.kwh; a.n[s]++; if (a.q) { const j = 4 * s + Math.floor((x.min % 60) / 15); if (passo > 15) { a.q[j] += x.kwh / 2; a.q[j + 1] += x.kwh / 2; } else a.q[j] += x.kwh; } }
    }
    const out = new Map(); let parziali = 0;
    for (const [anno, a] of anni) {
      const ore = new Array(ORE).fill(null), m = slot(3, ultimaDomenica(anno, 2), 2);
      for (let s = 0; s < ORE; s++) if (a.n[s] >= per) ore[s] = a.v[s]; else if (a.n[s]) parziali++;
      if (ore[m - 1] !== null || ore[m + 1] !== null) { if (ore[m] === null) ore[m] = 0; }                       // l'ora che non esiste
      const n = ore.reduce((k, x) => k + (x !== null), 0);
      if (n) out.set(anno, { ore, n, quarti: a.q ? [0, 1, 2, 3].map((j) => ore.map((x, s) => (x === null ? null : a.q[4 * s + j]))) : null });
    }
    if (parziali) avvisi.push(`${F(parziali)} ore incomplete (manca qualche intervallo): contate come mancanti.`);
    return out;
  }
  function scegliAnno(anni, voluto, avvisi) {
    const elenco = [...anni.keys()].sort((a, b) => a - b);
    if (voluto && anni.has(+voluto)) return { anno: +voluto, ore: anni.get(+voluto).ore, quarti: anni.get(+voluto).quarti, composta: false };
    const migliore = elenco.reduce((m, a) => (m === null || anni.get(a).n >= anni.get(m).n ? a : m), null), A = anni.get(migliore);
    if (A.n < 0.95 * ORE && elenco.length > 1) {           // dodici mesi a cavallo di due anni
      const ore = new Array(ORE).fill(null), quarti = A.quarti ? [0, 1, 2, 3].map(() => new Array(ORE).fill(null)) : null;
      for (const a of elenco) { const y = anni.get(a); y.ore.forEach((x, s) => { if (x !== null) { ore[s] = x; if (quarti) quarti.forEach((q, j) => { q[s] = y.quarti[j][s]; }); } }); }
      const n = ore.reduce((k, x) => k + (x !== null), 0);
      if (n > A.n + 200) {
        avvisi.push(`Nessun anno è completo: ho unito ${elenco.join(", ")}, tenendo per ogni ora il valore più recente. I giorni della settimana seguono il ${migliore}: negli altri mesi possono spostarsi di un giorno.`);
        return { anno: migliore, ore, quarti, composta: true };
      }
    }
    return { anno: migliore, ore: A.ore, quarti: A.quarti, composta: false };
  }
  function prova(fogli, fai) {
    let primo = null;
    for (const f of fogli) { try { return fai(f); } catch (e) { primo = primo || e; } }
    throw primo || new Error("il file non contiene fogli");
  }
  async function leggi(file, opz = {}) {
    const fogli = await apriFile(file, opz.fflate || radice.fflate);
    return prova(fogli, (f) => {
      const I = interpreta(f.righe(), f.foglio ? "" : f.sep, opz), avvisi = [...I.avvisi];
      const kwh = (l) => l.reduce((s, x) => s + (x.kwh || 0), 0), colonne = [...I.grezzi.keys()];
      if (!colonne.length) throw new Error("nessun valore letto: controlla le colonne della data e dei consumi");
      const colonna = opz.colonna !== undefined && I.grezzi.has(opz.colonna) ? opz.colonna : colonne.reduce((m, c) => (kwh(I.grezzi.get(c)) > kwh(I.grezzi.get(m)) ? c : m), colonne[0]);
      if (colonne.length > 1) avvisi.push(`Il file ha ${colonne.length} utenze: uso «${colonna}». L'autoconsumo si calcola su una fornitura alla volta.`);
      const anni = inOre(I.grezzi.get(colonna), I.passo, avvisi);
      if (!anni.size) throw new Error("nessuna ora completa nel file");
      const { anno, ore, quarti, composta } = scegliAnno(anni, opz.anno, avvisi), misurate = ore.reduce((n, x) => n + (x !== null), 0);
      const m = slot(3, ultimaDomenica(anno, 2), 2), o = slot(10, ultimaDomenica(anno, 9), 2);
      if (!I.conFuso && ore[m] > 0 && ore[o] !== null && ore[o] < 1.5 * Math.max(ore[o - 1] || 0, ore[o + 1] || 0))
        avvisi.push("L'ora del cambio di marzo ha un consumo e quella di ottobre non è doppia: il file sembra in ora solare tutto l'anno. Se è così, scegli «ora solare».");
      if (misurate < ORE) avvisi.push(`Mancano ${F(ORE - misurate)} ore su ${F(ORE)}: vuoto non vale zero, si ricostruiscono.`);
      return { anno, anni: [...anni].map(([a, x]) => ({ anno: a, copertura: x.n / ORE })).sort((a, b) => a.anno - b.anno), passoMinuti: I.passo, ore, quarti, copertura: misurate / ORE, misurate,
        mancanti: ORE - misurate, kwh: ore.reduce((s, x) => s + (x || 0), 0), formato: I.formato, foglio: f.nome || null, colonna, colonne, composta, avvisi };
    });
  }

  async function leggiRighe(file, opz = {}) {
    const fogli = await apriFile(file, opz.fflate || radice.fflate);
    return prova(fogli, (f) => {
      const I = interpreta(f.righe(), f.foglio ? "" : f.sep, opz), colonne = [...I.grezzi.keys()];
      const kwh = (l) => l.reduce((s, x) => s + (x.kwh || 0), 0);
      if (!colonne.length) throw new Error("nessun valore letto: controlla le colonne della data e dei consumi");
      const colonna = opz.colonna !== undefined && I.grezzi.has(opz.colonna) ? opz.colonna : colonne.reduce((m, c) => (kwh(I.grezzi.get(c)) > kwh(I.grezzi.get(m)) ? c : m), colonne[0]);
      return { passo: I.passo, formato: I.formato, righe: I.grezzi.get(colonna), colonna, colonne, avvisi: [...I.avvisi], foglio: f.nome || null };
    });
  }

  // ------------------------------------------------------------------ file meteo dell'utente
  // CSV di EuGEnio (anno tipo), PVGIS (serie o TMY), EPW, oppure una tabella con data e ora e i titoli GHI, DHI, T
  async function leggiMeteo(file, opz = {}) {
    const fogli = await apriFile(file, opz.fflate || radice.fflate);
    return prova(fogli, (f) => {
      const righe = f.righe(), avvisi = [], out = { ghi: new Array(ORE).fill(null), dhi: new Array(ORE).fill(null), t: new Array(ORE).fill(null) };
      let formato, riferimento = null, leggi1, corpo;
      if (String(righe[0][0]).toUpperCase() === "LOCATION") {
        formato = "EPW"; riferimento = "solare"; corpo = righe.filter((r) => r.length > 30 && /^\d{4}$/.test(r[0]));
        leggi1 = (r) => ({ s: slot(+r[1], +r[2], +r[3] - 1), ghi: +r[13], dhi: +r[15], t: +r[6] });
      } else {
        const NOMI = { ghi: /^(ghi|g h|globale|globale orizzontale|global|radiazione globale|irradianza|irradianza globale|shortwave radiation)\b/, dhi: /^(dhi|gd h|diffusa|diffuse|radiazione diffusa|irradianza diffusa)\b/,
          t: /^(t|t2m|temp|temperatura|temp air|temperature|ta|t aria)\b/ };
        const it = righe.findIndex((r) => r.map(norm).some((x) => NOMI.ghi.test(x)));
        if (it < 0) throw new Error("non trovo la colonna della radiazione globale: titola le colonne GHI, DHI e T");
        const n = righe[it].map(norm), c = (re) => n.findIndex((x) => re.test(x)), iG = c(NOMI.ghi), iF = c(NOMI.dhi), iT = c(NOMI.t);
        corpo = righe.slice(it + 1).filter((r) => r.length > iG);
        const num = lettoreNumeri(corpo.flatMap((r) => [iG, iF, iT].filter((k) => k >= 0).map((k) => r[k])), f.foglio ? "" : f.sep, avvisi);
        const vals = (r) => ({ ghi: num(r[iG]), dhi: iF < 0 ? null : num(r[iF]), t: iT < 0 ? null : num(r[iT]) });
        const iM = c(/^(mese|month)$/), iGi = c(/^(giorno|day)$/), iO = c(/^(ora|hour)\b/), iD = (corpo[0] || []).findIndex((x) => leggiData(x));
        if (iF < 0) avvisi.push("Manca la radiazione diffusa: il calcolo la stima dalla globale.");
        if (iT < 0) avvisi.push("Manca la temperatura: valgono quelle mensili.");
        if (iM >= 0 && iGi >= 0 && iO >= 0) {
          formato = "mese, giorno e ora"; const max = Math.max(...corpo.slice(0, 48).map((r) => +r[iO] || 0)), d = max === 24 ? 1 : 0; if (/fine|end/.test(n[iO]) || d) riferimento = "solare";
          leggi1 = (r) => ({ s: slot(+r[iM], +r[iGi], +r[iO] - d), ...vals(r) });
        } else if (iD >= 0) {
          const utc = /utc/i.test(String(righe[it][iD])) || leggiData(corpo[0][iD]).fuso === 0; formato = "data e ora"; if (utc) riferimento = "utc";
          leggi1 = (r) => { const d = leggiData(r[iD]); return d && d.min !== null ? { s: slot(d.mese, d.g, Math.floor(d.min / 60) % 24), ...vals(r) } : { s: -1 }; };
        } else {
          const b = corpo.filter((r) => num(r[iG]) !== null); if (b.length !== ORE) throw new Error(`senza le date servono ${F(ORE)} righe, una per ora: ce ne sono ${F(b.length)}`);
          formato = "8.760 righe"; let k = 0; corpo = b; leggi1 = (r) => ({ s: k++, ...vals(r) });
        }
      }
      const n = new Uint16Array(ORE);
      for (const r of corpo) { const x = leggi1(r); if (!(x.s >= 0 && x.s < ORE) || !Number.isFinite(x.ghi) || x.ghi === null || x.ghi > 9000) continue;
        n[x.s]++; for (const k of ["ghi", "dhi", "t"]) if (Number.isFinite(x[k]) && x[k] !== null) out[k][x.s] = (out[k][x.s] || 0) + x[k]; }
      let anni = 1; for (let s = 0; s < ORE; s++) if (n[s] > 1) { anni = Math.max(anni, n[s]); for (const k of ["ghi", "dhi", "t"]) if (out[k][s] !== null) out[k][s] /= n[s]; }
      if (anni > 1) throw new Error("il file ha più anni o più valori per ora: servono 8.760 ore di un solo anno (la media di più anni toglierebbe i giorni nuvolosi)");
      const presenti = n.reduce((a, x) => a + (x > 0), 0);
      if (presenti < 0.98 * ORE) throw new Error(`il file copre ${F(presenti)} ore su ${F(ORE)}: serve un anno intero`);
      let max = 0, tot = 0; for (const x of out.ghi) { max = Math.max(max, x || 0); tot += x || 0; }
      if (max < 5) throw new Error("la radiazione sembra in kWh/m²: servono valori orari in W/m²");
      if (tot / 1000 < 700 || tot / 1000 > 2300) avvisi.push(`La radiazione dell'anno è ${F(tot / 1000)} kWh/m², fuori dai valori italiani (1.100–1.900): controlla unità e colonne.`);
      if (presenti < ORE) { avvisi.push(`${F(ORE - presenti)} ore mancanti: riempite con la stessa ora del giorno prima.`); for (const k of ["ghi", "dhi", "t"]) if (out[k].some((x) => x !== null)) riempi(out[k]); }
      return { ...out, dhi: out.dhi.some((x) => x !== null) ? out.dhi : null, t: out.t.some((x) => x !== null) ? out.t : null, riferimento, copertura: presenti / ORE, formato, avvisi };
    });
  }
  // buchi di una serie meteo: stessa ora del giorno più vicino con il dato
  function riempi(v) {
    let n = 0;
    for (let s = 0; s < v.length; s++) if (v[s] === null || v[s] === undefined || !Number.isFinite(v[s])) {
      v[s] = null; for (let k = 1; k < 365 && v[s] === null; k++) for (const j of [s - 24 * k, s + 24 * k]) if (v[s] === null && j >= 0 && j < v.length && Number.isFinite(v[j]) && v[j] !== null) v[s] = v[j];
      n++;
    }
    return n;
  }

  // curva di esempio SINTETICA (ufficio con frigoriferi), nel formato orario della skill load-curve
  function esempio(anno = 2025, kwhAnno = 120000) {
    const v = [], rumore = (s) => { const x = Math.sin(s * 12.9898) * 43758.5453; return x - Math.floor(x); };
    let tot = 0;
    for (let m = 1; m <= 12; m++) for (let g = 1; g <= giorniDi(anno, m); g++) {
      const w = new Date(Date.UTC(anno, m - 1, g)).getUTCDay(), d = { a: anno, mese: m, g };
      for (let h = 0; h < 24; h++) {
        const lavoro = w > 0 && w < 6 ? Math.max(0, Math.sin(Math.PI * (h - 6) / 13)) : 0.08, estate = Math.max(0, Math.cos(2 * Math.PI * (m - 7) / 12));
        let k = 0.35 + lavoro * (1 + 0.6 * estate) + 0.1 * rumore(v.length);
        if (cambioMarzo(d) && h === 2) k = 0; if (cambioOttobre(d) && h === 2) k *= 2;
        v.push([`${due(g)}/${due(m)}/${anno} 00:00`, h + 1, k]); tot += k;
      }
    }
    return "data;ORA;kWh\n" + v.map(([d, h, k]) => `${d};${h};${(k * kwhAnno / tot).toFixed(3).replace(".", ",")}`).join("\n") + "\n";
  }

  const api = { leggi, leggiRighe, leggiMeteo, riempi, esempio, slot, ORE, _prove: { righeCsv, leggiData, leggiOra, lettoreNumeri, dataExcel, scarto, ultimaDomenica } };
  radice.EUGENIO_CURVE = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})(typeof self !== "undefined" ? self : globalThis);
