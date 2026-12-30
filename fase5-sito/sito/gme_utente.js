"use strict";
// Prezzi del mercato elettrico e del gas che l'utente ha scaricato da solo (30/12/2026). Il file si legge SOLO nel browser:
// nessuna richiesta di rete, nessuna copia nel sito, nel collegamento o nei report. EuGEnio non contiene e non distribuisce prezzi di borsa.
//
//  await EUGENIO_GME.leggi(file | [file, …] | testo, { zona, anno, tipo, fflate })
//     file   = File del browser, oppure { name, byte: Uint8Array }; testo = contenuto CSV o XML; fflate serve solo per .xlsx e .zip
//   → { tipo: "elettricita" | "gas", anno, anni: [{ anno, copertura }], zona, zone: [nomi], passoMinuti, serie, copertura, mancanti, formato, avvisi }
//     serie: elettricità = 8.784 valori in €/MWh, posto = giorno dell'anno × 24 + ora civile d'inizio (come chp_calcolo.js; negli anni di 365
//            giorni le ultime 24 restano null); gas = 366 valori in €/MWh, uno per giorno. null = manca.
//     Se il file ha più zone (o più colonne di prezzo) e non si dice quale, zona e serie sono null: si sceglie con scegli().
//  EUGENIO_GME.scegli(letto, zona) → lo stesso risultato con zona, serie, copertura e avvisi di quella zona
//  EUGENIO_GME.nomeZona("CNOR") → "Centro-Nord"
//
//  Formati (struttura descritta nei documenti pubblici del gestore): cartella di lavoro annuale .xlsx con Data (AAAAMMGG), Ora da 1 a 24/25, PUN e zone;
//  XML del giorno con <Prezzi><Data/><Ora/>… e, a quarti d'ora, Periodo (1-92/96/100) e Granularity; zip di questi file; CSV data;ora;prezzo
//  o data;ora;zona;prezzo; gas data;prezzo. Ai quarti d'ora si fa la media semplice dell'ora.
//  Cambio d'ora: a marzo il giorno ha 23 ore (l'ora 3 comincia alle 3:00) e l'ora che manca vale la media delle due vicine; a ottobre
//  ne ha 25 e le due ore delle 2:00 si mediano. Così ogni giorno ha 24 valori, come nelle curve di carico.
(function (radice) {
  const ORE = 8784, GIORNO = 864e5, MAX_BYTE = 80e6;
  const NOMI = { PUN: "PUN (indice nazionale)", NAT: "Mercato nazionale", NORD: "Nord", CNOR: "Centro-Nord", CSUD: "Centro-Sud", SUD: "Sud", CALA: "Calabria", SICI: "Sicilia", SARD: "Sardegna",
    ROSN: "Rossano", FOGN: "Foggia", BRNN: "Brindisi", PRGP: "Priolo Gargallo" };
  const ITALIA = Object.keys(NOMI);
  const eNum = (x) => typeof x === "number" && Number.isFinite(x);
  const norm = (c) => String(c === null || c === undefined ? "" : c).normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9€]+/g, " ").trim();
  const giorniAnno = (a) => ((a % 4 === 0 && a % 100 !== 0) || a % 400 === 0 ? 366 : 365);
  // giorno dell'anno (da 0) del cambio d'ora: ultima domenica di marzo o di ottobre
  function cambio(a, mese) { const f = new Date(Date.UTC(a, mese, 0)); return Math.round((+f - f.getUTCDay() * GIORNO - Date.UTC(a, 0, 1)) / GIORNO); }
  const nomeZona = (z) => NOMI[z] || z;

  // ------------------------------------------------------------------ dal file alle tabelle { nome, righe }
  const xml = (s) => s.replace(/<[^>]*>/g, "").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, '"').replace(/&apos;/g, "'")
    .replace(/&#x([0-9a-f]+);/gi, (_, x) => String.fromCodePoint(parseInt(x, 16))).replace(/&#(\d+);/g, (_, x) => String.fromCodePoint(+x)).replace(/&amp;/g, "&");
  function decodifica(b) { try { return new TextDecoder("utf-8", { fatal: true }).decode(b); } catch (e) { return new TextDecoder("windows-1252").decode(b); } }
  function daCsv(testo) {
    const linee = testo.replace(/^\uFEFF/, "").split(/\r\n|\n|\r/).filter((r) => r.trim() && !r.startsWith("#"));
    const conta = (c) => Math.max(0, ...linee.slice(0, 40).map((r) => r.split(c).length - 1)), sep = conta(";") ? ";" : conta("\t") ? "\t" : ",";
    const righe = linee.map((r) => {
      if (!r.includes('"')) return r.split(sep).map((x) => x.trim());
      const out = []; let c = "", dentro = false;
      for (const ch of r) { if (ch === '"') dentro = !dentro; else if (ch === sep && !dentro) { out.push(c.trim()); c = ""; } else c += ch; }
      out.push(c.trim()); return out;
    });
    return [{ nome: "", righe, sep, formato: "CSV" }];
  }
  // XML del gestore: gli elementi ripetuti con un <Data> sono le righe, i figli le colonne; lo schema xs: in testa si salta
  function daXml(testo) {
    const t = testo.replace(/<xs:schema[\s\S]*?<\/xs:schema>/g, ""), gruppi = new Map();
    for (const m of t.matchAll(/<([A-Za-z_][\w.-]*)(?:\s[^>]*)?>((?:\s*<([A-Za-z_][\w.-]*)(?:\s[^>]*)?(?:\/>|>[^<]*<\/\3>))+\s*)<\/\1>/g)) {
      const riga = new Map([...m[2].matchAll(/<([A-Za-z_][\w.-]*)(?:\s[^>]*)?(?:\/>|>([^<]*)<\/\1>)/g)].map((x) => [x[1], xml(x[2] || "").trim()]));
      if (![...riga.keys()].some((k) => /^(data|date|giorno|gasday|gas_day)/i.test(k))) continue;
      if (!gruppi.has(m[1])) gruppi.set(m[1], []);
      gruppi.get(m[1]).push(riga);
    }
    if (!gruppi.size) throw new Error("nel file XML non ci sono righe con una data");
    return [...gruppi].map(([nome, r]) => { const col = [...new Set(r.flatMap((x) => [...x.keys()]))]; return { nome, formato: "XML", righe: [col, ...r.map((x) => col.map((c) => (x.has(c) ? x.get(c) : "")))] }; });
  }
  const attr = (s, n) => { const m = s.match(new RegExp(`(?:^|\\s)${n}="([^"]*)"`)); return m ? m[1] : null; };
  function daXlsx(ff, f) {
    const t = (n) => (f[n] ? ff.strFromU8(f[n]) : ""), wb = t("xl/workbook.xml"), rels = t("xl/_rels/workbook.xml.rels");
    const testi = [...t("xl/sharedStrings.xml").matchAll(/<(?:\w+:)?si\b[^>]*>([\s\S]*?)<\/(?:\w+:)?si>/g)].map((m) => [...m[1].matchAll(/<(?:\w+:)?t\b[^>]*>([\s\S]*?)<\/(?:\w+:)?t>/g)].map((x) => xml(x[1])).join(""));
    const dove = new Map([...rels.matchAll(/<(?:\w+:)?Relationship\b([^>]*)>/g)].map((m) => [attr(m[1], "Id"), attr(m[1], "Target")]));
    const col = (r) => { let c = 0; for (const ch of r) { const k = ch.charCodeAt(0); if (k < 65) break; c = c * 26 + k - 64; } return c - 1; };
    return [...wb.matchAll(/<(?:\w+:)?sheet\b([^>]*)>/g)].map((m) => {
      const x = t((dove.get(attr(m[1], "r:id")) || "").replace(/^\/?(xl\/)?/, "xl/")), righe = [];
      for (const r of x.matchAll(/<(?:\w+:)?row\b[^>]*?(?:\/>|>([\s\S]*?)<\/(?:\w+:)?row>)/g)) {
        const riga = []; let pros = 0;
        for (const c of (r[1] || "").matchAll(/<(?:\w+:)?c\b([^>]*?)(?:\/>|>([\s\S]*?)<\/(?:\w+:)?c>)/g)) {
          const rif = attr(c[1], "r"), tipo = attr(c[1], "t"), i = rif ? col(rif) : pros; pros = i + 1;
          if (i > 200) continue;
          const v = ((c[2] || "").match(/<(?:\w+:)?v\b[^>]*>([\s\S]*?)<\/(?:\w+:)?v>/) || [])[1];
          riga[i] = tipo === "s" ? testi[+v] || "" : tipo === "inlineStr" ? xml(c[2] || "") : tipo === "str" || tipo === "d" ? xml(v || "") : tipo === "e" || tipo === "b" || v === undefined || v === "" ? "" : Number(v);
        }
        for (let i = 0; i < riga.length; i++) if (riga[i] === undefined) riga[i] = "";
        if (riga.some((y) => y !== "")) righe.push(riga);
      }
      return { nome: xml(attr(m[1], "name") || ""), righe, formato: "Excel" };
    });
  }
  async function tabelle(x, opz) {
    if (typeof x === "string") return /^\s*(<\?xml|<\w)/.test(x.replace(/^\uFEFF/, "")) ? daXml(x) : daCsv(x);
    if (x.size > MAX_BYTE) throw new Error("il file supera 80 MB");
    const b = x.byte ? (x.byte instanceof Uint8Array ? x.byte : new Uint8Array(x.byte)) : new Uint8Array(await x.arrayBuffer());
    if (!b.length) throw new Error("il file è vuoto");
    if (b[0] === 0xd0 && b[1] === 0xcf) throw new Error("il vecchio formato .xls non si legge: aprilo e salvalo come .xlsx o .csv");
    if (b[0] !== 0x50 || b[1] !== 0x4b) return tabelle(decodifica(b), opz);
    const ff = opz.fflate || radice.fflate;
    if (!ff) throw new Error("lettore dei file compressi non disponibile: usa il file CSV o XML");
    let tot = 0;
    const f = ff.unzipSync(b, { filter: (y) => { if (!/^xl\/(workbook\.xml|_rels\/workbook\.xml\.rels|sharedStrings\.xml|worksheets\/[^/]+\.xml)$|\.(xml|csv|txt|xlsx)$/i.test(y.name)) return false; tot += y.originalSize || 0; if (tot > 500e6) throw new Error("il file compresso è troppo grande"); return true; } });
    if (f["xl/workbook.xml"]) return daXlsx(ff, f);
    const dentro = Object.keys(f).filter((n) => /\.(xml|csv|txt|xlsx)$/i.test(n)).sort(), out = [];
    if (!dentro.length) throw new Error("nel file compresso non ci sono file XML, CSV o Excel");
    for (const n of dentro) out.push(...await tabelle({ name: n, byte: f[n] }, opz));
    return out;
  }

  // ------------------------------------------------------------------ date, ore, numeri
  // 20240131 (testo o numero), 2024-01-31, 31/01/2024, numero di serie di Excel; ora facoltativa → { a, g: giorno dell'anno, min | null }
  function data(x) {
    let a, m, g, min = null;
    if (eNum(x) && x > 20000 && x < 80000) { const d = new Date(Date.UTC(1899, 11, 30) + Math.round(x * 1440) * 60000); [a, m, g] = [d.getUTCFullYear(), d.getUTCMonth() + 1, d.getUTCDate()]; const k = d.getUTCHours() * 60 + d.getUTCMinutes(); if (x % 1) min = k; } else {
      const t = String(x === null || x === undefined ? "" : x).trim(), ORA = "(?:[T ]+(\\d{1,2})[:.](\\d{2})(?::\\d{2})?)?$";
      let r = t.match(new RegExp(`^(\\d{4})[-/.]?(\\d{2})[-/.]?(\\d{2})${ORA}`));
      if (r) [a, m, g] = [+r[1], +r[2], +r[3]]; else { r = t.match(new RegExp(`^(\\d{1,2})[-/.](\\d{1,2})[-/.](\\d{4})${ORA}`)); if (!r) return null; [a, m, g] = [+r[3], +r[2], +r[1]]; }
      if (r[4] !== undefined) min = +r[4] * 60 + +r[5];
    }
    if (a < 2000 || a > 2100 || m < 1 || m > 12 || g < 1 || g > new Date(Date.UTC(a, m, 0)).getUTCDate() || min > 1440) return null;
    return { a, g: Math.round((Date.UTC(a, m - 1, g) - Date.UTC(a, 0, 1)) / GIORNO), min };
  }
  // segno decimale deciso sull'insieme dei testi: se c'è una virgola dopo le migliaia, o da sola, è decimale
  function lettore(campione, sep) {
    let v = 0, p = 0;
    for (const x of campione) { if (typeof x !== "string") continue; const i = x.lastIndexOf(","), j = x.lastIndexOf("."); if (i > j) v++; else if (i >= 0) p++; }
    const virgola = sep !== "," && v > p;
    return (x) => {
      if (eNum(x)) return x;
      let t = String(x === null || x === undefined ? "" : x).replace(/[\s\u00a0"'€]/g, "").replace(/−/g, "-");
      if (!t) return null;
      t = virgola ? t.replace(/\./g, "").replace(",", ".") : t.replace(/,/g, "");
      return /^[-+]?(\d+\.?\d*|\.\d+)(e[-+]?\d+)?$/i.test(t) ? Number(t) : null;
    };
  }
  const E_DATA = /^(data|date|giorno|gas ?day|day)( |$)/, E_ORA = /^(ora|hour|h|orario|time)( |$)/, E_PERIODO = /^(periodo|period|intervallo|interval|quarto|qh)( |$)/, E_ZONA = /^(zona|zone|macrozona)( |$)/;
  const E_ALTRO = /^(mercato|market|granular|sessione|session|prodotto|product|valuta|currency|note|id$|volum|quantit|abbinament|n |numero|mwh|variaz)|volum|quantit|liquid|\bvar\b/;
  const E_PREZZO = /prezz|price|€|eur|\bmgp\b|\big\b|\bigi\b|index|indice|valore|media/, E_ESTREMO = /\b(min|minimo|max|massimo|minimum|maximum|apertura|chiusura|ultimo|open|close|last)\b/;

  // tabella → { colonne, righe: [{ d, ora, valori }] } o null se non è una tabella di prezzi
  function interpreta(T) {
    let i0 = -1;
    for (let i = 0; i < Math.min(30, T.righe.length) && i0 < 0; i++) if (T.righe[i].some((c) => E_DATA.test(norm(c))) && T.righe[i].filter((c) => c !== "").length > 1) i0 = i;
    let testa, corpo;
    if (i0 >= 0) { testa = T.righe[i0]; corpo = T.righe.slice(i0 + 1); } else {                         // senza titoli: data;ora;prezzo oppure data;prezzo
      const r = T.righe.find((x) => data(x[0])); if (!r) return null;
      testa = r.length === 2 ? ["data", "prezzo"] : r.length === 3 ? ["data", "ora", "prezzo"] : null; corpo = T.righe; if (!testa) return null;
    }
    const n = testa.map(norm), trova = (re, no = []) => n.findIndex((x, i) => re.test(x) && !no.includes(i));
    const iD = trova(E_DATA), iO = trova(E_ORA, [iD]), iP = trova(E_PERIODO, [iD, iO]), iZ = trova(E_ZONA), righe = corpo.filter((r) => data(r[iD]));
    if (!righe.length) return null;
    const altre = n.map((_, i) => i).filter((i) => ![iD, iO, iP, iZ].includes(i) && n[i] !== "" && !E_ALTRO.test(n[i]));
    return { testa, n, righe, iD, iO, iP, iZ, altre, sep: T.sep, formato: T.formato, nome: T.nome, conOra: iO >= 0 || iP >= 0 || righe.slice(0, 200).some((r) => data(r[iD]).min > 0) };
  }
  const codice = (t) => { const x = String(t).trim(), u = x.toUpperCase().replace(/[^A-Z]/g, ""); const c = { CENTRONORD: "CNOR", CENTRONORTH: "CNOR", CENTROSUD: "CSUD", CENTROSOUTH: "CSUD", CALABRIA: "CALA", SICILIA: "SICI", SARDEGNA: "SARD", NORTH: "NORD", SOUTH: "SUD", PUNINDEXGME: "PUN", PUNINDEX: "PUN" }[u];
    return c || (ITALIA.includes(u) ? u : x.replace(/\s+/g, " ")); };

  async function leggi(ingresso, opz = {}) {
    const elenco = Array.isArray(ingresso) ? ingresso : [ingresso];
    if (!elenco.length) throw new Error("nessun file scelto");
    let tab = [];
    for (const x of elenco) tab.push(...await tabelle(x, opz));
    const lette = tab.map(interpreta).filter(Boolean);
    if (!lette.length) throw new Error("non trovo una tabella con la data e il prezzo: controlla i formati accettati");
    // la cartella annuale ha anche acquisti, vendite e quantità con le stesse colonne: servono i prezzi
    const quantita = (t) => /acquist|purchas|vendit|sales|quantit|volum|liquidit|fabbisogn|transit|limit|domanda|offert/i.test(t.nome) && !/prezz|price/i.test(t.nome);
    let buone = lette.filter((t) => !quantita(t));
    if (!buone.length) throw new Error("il file contiene quantità, non prezzi: scarica quello dei prezzi");
    const prezzi = buone.filter((t) => /prezz|price/i.test(t.nome)); if (prezzi.length) buone = prezzi;
    const tipo = opz.tipo || (buone[0].conOra ? "elettricita" : "gas"), stesse = buone.filter((t) => t.conOra === (tipo === "elettricita"));
    if (!stesse.length) throw new Error(tipo === "gas" ? "questo file ha prezzi ora per ora: sembra quello dell'elettricità" : "questo file ha un prezzo al giorno: sembra quello del gas");
    // un foglio per volta nelle cartelle Excel; i file XML e CSV di più giorni si sommano
    const usa = stesse[0].formato === "Excel" && elenco.length === 1 ? stesse.slice(0, 1) : stesse;
    const avvisi = [], valori = new Map(), passi = new Set(); let lontani = 0;
    for (const t of usa) (tipo === "gas" ? raccogliGas : raccogliOre)(t, valori, passi, avvisi);
    if (!valori.size) throw new Error("nessun prezzo letto: controlla le colonne e il segno dei decimali");
    // anno: quello chiesto, altrimenti il più completo
    const pieno = (a) => (tipo === "gas" ? giorniAnno(a) : giorniAnno(a) * 24), conta = new Map();
    for (const m of valori.values()) for (const [a, s] of m) { let n = 0; for (const x of s.n) if (x) n++; conta.set(a, Math.max(conta.get(a) || 0, n)); }
    const anni = [...conta].sort((x, y) => x[0] - y[0]).map(([anno, n]) => ({ anno, copertura: Math.min(1, n / pieno(anno)) }));
    const anno = opz.anno || [...anni].sort((x, y) => y.copertura - x.copertura || y.anno - x.anno)[0].anno;
    if (!conta.has(anno)) throw new Error(`il file non ha prezzi del ${anno} (anni presenti: ${anni.map((x) => x.anno).join(", ")})`);
    if (anni.length > 1) avvisi.push(`Il file copre più anni: si usa il ${anno}.`);
    const passoMinuti = tipo === "gas" ? 1440 : Math.min(...passi);
    if (passi.size > 1) avvisi.push("Una parte dell'anno è a ore e una parte a passi più brevi: tutto è riportato all'ora.");
    else if (tipo !== "gas" && passoMinuti < 60) avvisi.push(`Prezzi ogni ${passoMinuti} minuti: per ogni ora vale la media.`);
    const perZona = {};
    for (const [z, m] of valori) { const s = m.get(anno); if (!s) continue; perZona[z] = chiudi(s, tipo, anno); for (const x of perZona[z]) if (x !== null && (x > 4000 || x < -600)) lontani++; }
    if (lontani) avvisi.push(`${lontani} valori fuori da −600…4.000 €/MWh: controlla unità e segno dei decimali.`);
    // prima le zone d'Italia nell'ordine consueto, poi le altre colonne
    const zone = Object.keys(perZona).sort((a, b) => (ITALIA.includes(a) ? ITALIA.indexOf(a) : 99) - (ITALIA.includes(b) ? ITALIA.indexOf(b) : 99));
    if (!zone.length) throw new Error(`nessun prezzo del ${anno}`);
    const base = { tipo, anno, anni, zone, zona: null, passoMinuti, serie: null, copertura: null, mancanti: null, formato: usa[0].formato, avvisi, _perZona: perZona, _avvisi: avvisi };
    if (opz.zona) return scegli(base, opz.zona);
    return zone.length === 1 ? scegli(base, zone[0]) : base;
  }
  function scegli(letto, zona) {
    const z = letto._perZona[zona] ? zona : codice(zona), serie = letto._perZona[z];
    if (!serie) throw new Error(`zona non trovata: «${zona}» (nel file: ${letto.zone.join(", ")})`);
    const n = letto.tipo === "gas" ? giorniAnno(letto.anno) : giorniAnno(letto.anno) * 24, presenti = serie.reduce((k, x) => k + (x === null ? 0 : 1), 0), avvisi = [...letto._avvisi];
    const NUM = radice.EUGENIO_NUMERI || (typeof require === "function" ? require("./numeri.js") : { formato: String });
    if (presenti < n) avvisi.push(`Mancano ${NUM.formato(n - presenti)} ${letto.tipo === "gas" ? "giorni" : "ore"} su ${NUM.formato(n)}: le medie contano solo i valori presenti.`);
    const med = [...serie].filter((x) => x !== null).sort((a, b) => a - b)[presenti >> 1];
    if (med > 0 && med < 2) avvisi.push("I valori sembrano in €/kWh o €/Sm³: servono in €/MWh.");
    return { ...letto, zona: z, serie, copertura: presenti / n, mancanti: n - presenti, avvisi };
  }
  const posto = (valori, z, a, n) => { if (!valori.has(z)) valori.set(z, new Map()); const m = valori.get(z); if (!m.has(a)) m.set(a, { s: new Float64Array(n), n: new Uint16Array(n) }); return m.get(a); };

  function raccogliOre(t, valori, passi, avvisi) {
    const { righe, iD, iO, iP, iZ, altre, n } = t, num = lettore(righe.slice(0, 3000).flatMap((r) => altre.map((i) => r[i])), t.sep);
    let col = altre;
    if (iZ >= 0) { col = altre.filter((i) => E_PREZZO.test(n[i])).slice(0, 1); if (!col.length) col = altre.slice(0, 1); }
    if (!col.length) throw new Error("manca la colonna del prezzo");
    const fatt = (i) => (/kwh/.test(n[i]) && !/mwh/.test(n[i]) ? 1000 : 1);
    // quale numerazione: Periodo (1-100) se dice qualcosa in più dell'ora; altrimenti Ora 1-24/25, 0-23 oppure hh:mm
    const intero = (x) => { const m = String(x).trim().match(/^(\d{1,3})(?:\.0+)?$/); return m ? +m[1] : null; };
    const maxP = iP >= 0 ? Math.max(...righe.map((r) => intero(r[iP]) || 0).reduce((a, x) => [Math.max(a[0], x)], [0])) : 0;
    const usaP = iP >= 0 && (iO < 0 || maxP > 4), quarti = iP >= 0 && iO >= 0 && maxP > 0 && maxP <= 4 && !usaP;
    const iK = usaP ? iP : iO, passo = usaP ? (maxP > 50 ? 15 : maxP > 25 ? 30 : 60) : quarti ? 60 / maxP : null;
    const numerata = iK >= 0 && righe.slice(0, 500).every((r) => intero(r[iK]) !== null), daZero = numerata && !usaP && righe.some((r) => intero(r[iK]) === 0);
    const massimi = new Map(), date = righe.map((r) => data(r[iD]));
    if (numerata) righe.forEach((r, i) => { const k = date[i].a * 1000 + date[i].g; massimi.set(k, Math.max(massimi.get(k) || 0, intero(r[iK]) || 0)); });
    const minuti = new Set(); let scartate = 0;
    righe.forEach((r, i) => {
      const { a, g, min } = date[i]; let h;
      if (numerata) {
        const k = intero(r[iK]); if (k === null) { scartate++; return; }
        const o = usaP ? Math.floor((k - 1) / (60 / passo)) + 1 : k, ultimo = usaP ? Math.ceil(massimi.get(a * 1000 + g) / (60 / passo)) : massimi.get(a * 1000 + g);
        if (daZero) h = o;
        else if (g === cambio(a, 3) && ultimo === 23) h = o <= 2 ? o - 1 : o;                // 23 ore: la terza comincia alle 3
        else if (g === cambio(a, 10) && ultimo === 25) h = o <= 3 ? o - 1 : o - 2;           // 25 ore: la terza e la quarta sono le due delle 2
        else h = o - 1;
      } else if (iK >= 0) { const m = String(r[iK]).trim().match(/^(\d{1,2})[:.](\d{2})/), f = eNum(r[iK]) && r[iK] < 1 ? Math.round(r[iK] * 1440) : null; if (!m && f === null) { scartate++; return; } h = m ? +m[1] : Math.floor(f / 60); minuti.add(m ? +m[2] : f % 60); } else { h = Math.floor(min / 60); minuti.add(min % 60); }
      if (!(h >= 0 && h < 24)) { scartate++; return; }
      for (const c of col) {
        const x = num(r[c]); if (x === null) continue;
        const p = posto(valori, iZ >= 0 ? codice(r[iZ]) : codice(t.testa[c]), a, ORE), k = g * 24 + h; p.s[k] += x * fatt(c); p.n[k]++;
      }
    });
    passi.add(passo || (minuti.size > 1 ? (minuti.size >= 4 ? 15 : 30) : 60));
    if (scartate) avvisi.push(`${scartate} righe con un'ora non riconosciuta: saltate.`);
  }
  function raccogliGas(t, valori, passi, avvisi) {
    const { righe, iD, altre, n } = t, num = lettore(righe.slice(0, 3000).flatMap((r) => altre.map((i) => r[i])), t.sep);
    let col = altre.filter((i) => E_PREZZO.test(n[i]) && !E_ESTREMO.test(n[i]));
    if (!col.length) col = altre.filter((i) => righe.slice(0, 50).some((r) => num(r[i]) !== null)).slice(0, 1);
    if (!col.length) throw new Error("manca la colonna del prezzo");
    const visti = new Set(); let doppi = 0;
    for (const r of righe) { const { a, g } = data(r[iD]); if (visti.has(a * 1000 + g)) doppi++; visti.add(a * 1000 + g);
      for (const c of col) { const x = num(r[c]); if (x === null) continue; const p = posto(valori, codice(t.testa[c]), a, 366); p.s[g] += x; p.n[g]++; } }
    passi.add(1440);
    if (doppi) avvisi.push(`${doppi} giorni con più prezzi: vale la media.`);
  }
  function chiudi({ s, n }, tipo, anno) {
    const v = Array.from(s, (x, i) => (n[i] ? x / n[i] : null));
    if (tipo !== "gas") { const k = cambio(anno, 3) * 24 + 2; if (v[k] === null && v[k - 1] !== null && v[k + 1] !== null) v[k] = (v[k - 1] + v[k + 1]) / 2; }
    return v;
  }

  const API = { leggi, scegli, nomeZona, cambio, ORE };
  radice.EUGENIO_GME = API;
  if (typeof module !== "undefined" && module.exports) module.exports = API;
})(typeof self !== "undefined" ? self : globalThis);
