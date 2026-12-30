"use strict";
// Rinnovabili › «CER – Sviluppo impianti FV» (fv-cer.html, 24/11/2026, richiesta di Paolo; proposta in
// documenti/PROPOSTA_TERRENI_CER_2026-11-24.md del Project). Calcoli senza DOM, usati da fv_cer.js e dalle prove con Node.
//
//  Anno tipo: 8.760 ore in ora locale italiana (CET/CEST), indice = giorno dell'anno non bisestile × 24 + ora; il 29
//  febbraio si scarta. Le curve di carico e la produzione si allineano su questo calendario.
//
//  leggiCurve(testo, { decimalePunto, nome }) oppure leggiCurve([{ testo, decimalePunto, nome }, …])
//     → { serie: Map(id → Float64Array(8760) kWh), copertura, alias: Map(id → altri nomi), passoMinuti, anni, formato, avvisi }
//     formati accettati (separatore ; , o tabulazione):
//       lungo   id;data_ora;kwh            (anche pod/codice, timestamp/data, energia/consumo/valore)
//       largo   data_ora;<id1>;<id2>…      una colonna per edificio
//       giorno  id;data;v1;…;v24 (o v1…v96) una riga per giorno, valori in kWh dell'ora o del quarto d'ora
//     (26/12/2026) file della skill load-curve (e del portale di e-distribuzione), un POD per file, POD dal nome del file:
//       CODICE_POD.csv e .xlsx   data;ORA;kWh           ORA da 1 a 24 = fine dell'ora (1 = 00:00-01:00)
//       CODICE_POD_15min.csv     Giorno;00:00-00:15;…   una riga per giorno, 96 quarti d'ora
//     Con lo stesso POD in più file, le ore già lette non si sommano di nuovo.
//     Date con il fuso (Z, +02:00) → ora locale italiana; senza fuso sono già in ora locale.
//     valori in kWh dell'intervallo, ora d'inizio dell'intervallo in ora locale; più anni → media per ora dell'anno tipo;
//     ore mancanti → media della stessa ora nello stesso mese (dichiarata nella copertura).
//  collegaCurve(curve, edifici) → curve con le chiavi degli edifici: id, oppure POD, codice o nome del file
//  produzionePerKwp(clima, lat, lon, { inclinazione, orientamento, perdite }) → Float64Array(8760) kWh/kWp
//     clima = risposta di /api/edifici/clima-orario/{istat} (UTC, media dell'ora precedente): sole e trasposizione Perez
//     di edifici_calcoli.js, temperatura delle celle (NOCT 45 °C, −0,37 %/°C), perdite 14 % predefinite.
//  simula(consumi, pKwp, P, opz) → energia oraria con l'accumulo (E = h × P, si carica solo dal fotovoltaico)
//  dimensiona(consumi, pKwp, opz) → P* più alta con quota condivisa ≥ q_min (bisezione), impianti e superfici
//  terreni: fabbisognoTerreni, punteggioTerreno; distanzaM (haversine)
(function (radice) {
  const ORE = 8760;
  const GIORNI_MESE = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
  const INIZIO_MESE = GIORNI_MESE.reduce((a, g, i) => (a.push(i ? a[i - 1] + GIORNI_MESE[i - 1] : 0), a), []);
  const ED = () => radice.EUGENIO_EDIFICI || (typeof require === "function" ? require("./edifici_calcoli.js") : null);

  // parametri predefiniti (valori indicativi, scritti nella pagina e nei file)
  const PREDEFINITI = {
    h: 0, crate: 0.5, rendimento: 0.9, socMin: 0.1, qMin: 0.6, denominatore: "produzione",
    tipo: "fisso", inclinazione: 25, orientamento: 180, perdite: 0.14, potenzaMassimaImpianto: 1000,
    potenzaMassima: null, distanzaKm: 5, nTerreni: 5, tolleranza: 1.3,
  };
  // superficie specifica per tipo di impianto (ha per MWp, indicativa: da confermare, scelta T6 della proposta) e quota
  // di suolo agricolo che conta per la L.R. Emilia-Romagna 5/2026, art. 5 (agrivoltaico 30 %, a terra tutta la recinzione)
  const TIPI = {
    fisso: { nome: "a terra, strutture fisse", haMw: 1.4, quotaSau: 1 },
    agrivoltaico: { nome: "agrivoltaico elevato", haMw: 2.5, quotaSau: 0.3 },
  };
  const ACCESSORI_HA = 0.02;          // cabina di consegna, accessi, per impianto
  const ACCUMULO_HA_MWH = 0.01;       // contenitori dell'accumulo e distanze, per MWh

  // ------------------------------------------------------------------ calendario
  const bisestile = (a) => (a % 4 === 0 && a % 100 !== 0) || a % 400 === 0;
  function slot(mese, giorno, ora) {          // mese 1-12; -1 per il 29 febbraio
    if (mese === 2 && giorno === 29) return -1;
    if (!(mese >= 1 && mese <= 12) || !(giorno >= 1 && giorno <= GIORNI_MESE[mese - 1]) || !(ora >= 0 && ora < 24)) return -2;
    return (INIZIO_MESE[mese - 1] + giorno - 1) * 24 + ora;
  }
  const meseDiSlot = (s) => { const g = Math.floor(s / 24); let m = 0; while (m < 11 && INIZIO_MESE[m + 1] <= g) m++; return m; };
  // ultima domenica del mese (UTC), per l'ora legale europea: dalle 01:00 UTC dell'ultima domenica di marzo alle 01:00 UTC
  // dell'ultima domenica di ottobre
  function ultimaDomenica(anno, mese0) { const d = new Date(Date.UTC(anno, mese0 + 1, 0)); return d.getUTCDate() - d.getUTCDay(); }
  function scartoRoma(ms) {
    const d = new Date(ms), a = d.getUTCFullYear();
    const inizio = Date.UTC(a, 2, ultimaDomenica(a, 2), 1), fine = Date.UTC(a, 9, ultimaDomenica(a, 9), 1);
    return ms >= inizio && ms < fine ? 2 : 1;
  }
  function slotDaUtc(ms) {
    const l = new Date(ms + scartoRoma(ms) * 3600000);
    return slot(l.getUTCMonth() + 1, l.getUTCDate(), l.getUTCHours());
  }

  // ------------------------------------------------------------------ lettura delle curve
  // come EUGENIO_TABELLE.numero: «1.234,5», «1234,5», «1234.5», «0.25»; con decimalePunto (file convertiti dal server)
  // il punto è sempre il separatore decimale. (26/12/2026) «0.250» è 0,25: nessun gruppo di migliaia comincia con zero
  function numero(v, decimalePunto = false) {
    if (v === null || v === undefined) return null;
    let t = String(v).trim().replace(/[\s\u00a0']/g, "").replace(/^"|"$/g, "");
    if (!t) return null;
    if (decimalePunto) t = t.replace(/,/g, "");
    else if (t.includes(",") && t.includes(".")) t = t.lastIndexOf(",") > t.lastIndexOf(".") ? t.replace(/\./g, "").replace(",", ".") : t.replace(/,/g, "");
    else if (t.includes(",")) t = /^-?\d{1,3}(,\d{3}){2,}$/.test(t) ? t.replace(/,/g, "") : t.replace(",", ".");
    else if (MIGLIAIA.test(t)) t = t.replace(/\./g, "");
    if (!/^[-+]?(\d+\.?\d*|\.\d+)(e[-+]?\d+)?$/i.test(t)) return null;
    const x = Number(t);
    return Number.isFinite(x) ? x : null;
  }
  const MIGLIAIA = /^-?[1-9]\d{0,2}(\.\d{3})+$/;
  // «1.234» da solo può essere 1.234 o 1,234: decide il resto del file. true = il punto è il decimale, false = sono
  // migliaia, null = tutte le celle col punto sono ambigue (restano migliaia, con un avviso)
  function puntoDecimale(celle) {
    let ambigue = false, decimale = false, intero = false;
    for (const c of celle) {
      const t = String(c ?? "").trim().replace(/[\s\u00a0']/g, "");
      if (t.includes(",")) { if (!t.includes(".") || t.lastIndexOf(",") > t.lastIndexOf(".")) return false; decimale = true; }
      else if (/^-?[1-9]\d{0,2}(\.\d{3}){2,}$/.test(t)) return false;       // 1.234.567: solo migliaia
      else if (MIGLIAIA.test(t)) ambigue = true;
      else if (/^-?\d*\.\d+$/.test(t)) decimale = true;                      // 0.250, 1234.5, 12.3
      else if (/^-?[1-9]\d{3,}$/.test(t)) intero = true;                       // 1234 senza punto: il file non scrive le migliaia
    }
    return !ambigue ? decimale : decimale || intero ? true : null;
  }
  // data e ora: «2025-01-31 13:15», «2025-01-31T13:15:00», «31/01/2025 13:15», «31-01-2025 13.15»; senza ora → 00:00.
  // Con il fuso («2025-07-01T10:00Z», «…+02:00») l'istante si porta nell'ora locale italiana (fuso: true)
  function dataOra(s) {
    s = String(s || "").trim().replace(/^"|"$/g, "");
    let m = s.match(/^(\d{4})-(\d{1,2})-(\d{1,2})(?:[T ](\d{1,2})[:.](\d{2})(?::\d{2}(?:\.\d+)?)?)?\s*(Z|[+-]\d{2}(?::?\d{2})?)?$/i);
    if (m) {
      if (m[6] && m[4] !== undefined) {
        const f = /^([+-])(\d{2}):?(\d{2})?$/.exec(m[6]);
        const ms = Date.UTC(+m[1], m[2] - 1, +m[3], +m[4], +m[5]) - (f ? (f[1] === "-" ? -1 : 1) * (+f[2] * 60 + +(f[3] || 0)) * 60000 : 0);
        const l = new Date(ms + scartoRoma(ms) * 3600000);
        return { a: l.getUTCFullYear(), mese: l.getUTCMonth() + 1, g: l.getUTCDate(), h: l.getUTCHours(), min: l.getUTCMinutes(), fuso: true };
      }
      return { a: +m[1], mese: +m[2], g: +m[3], h: m[4] === undefined ? 0 : +m[4], min: m[5] === undefined ? 0 : +m[5] };
    }
    m = s.match(/^(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})(?:[ T](\d{1,2})[:.](\d{2})(?::\d{2})?)?$/);
    if (m) return { a: +m[3], mese: +m[2], g: +m[1], h: m[4] === undefined ? 0 : +m[4], min: m[5] === undefined ? 0 : +m[5] };
    return null;
  }
  function separatore(riga) {
    const c = { ";": 0, "\t": 0, ",": 0 };
    for (const ch of riga) if (ch in c) c[ch]++;
    return c[";"] ? ";" : c["\t"] ? "\t" : ",";
  }
  function righe(testo, sep) {
    return testo.split(/\r?\n/).map((r) => r.trim()).filter((r) => r && !r.startsWith("#") && !/^"?Fonte: EuGEnio/i.test(r))
      .map((r) => r.split(sep).map((x) => x.trim().replace(/^"|"$/g, "")));
  }
  const norm = (c) => String(c || "").trim().toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "");
  const COL_ID = ["id", "pod", "codice", "cod", "codice_pod", "edificio", "sede"];
  const COL_DATA = ["data_ora", "dataora", "timestamp", "data", "giorno", "ora", "datetime", "date", "time"];
  const COL_VAL = ["kwh", "energia", "consumo", "valore", "energia_kwh", "consumo_kwh", "prelievo", "prelievo_kwh"];

  // «SEDE1_IT001E00000000_15min.csv» → { id: "IT001E00000000", alias: ["SEDE1", "SEDE1_IT001E00000000"] }; senza POD l'id
  // è il nome del file. Vale anche per l'archivio del portale (curva_POD_AAAA-MM.csv)
  const RE_POD = /IT\d{3}E[0-9A-Z]{8,9}(?![0-9A-Z])/i;
  function idDaNome(nome) {
    const base = String(nome || "").replace(/^.*[\\/]/, "").replace(/\.(csv|txt|xlsx|ods)$/i, "").replace(/\s*\(\d+\)$/, "")
      .replace(/_15min$/i, "").replace(/^curva_/i, "").replace(/_\d{4}-\d{2}$/, "").trim();
    if (!base) return null;
    const m = RE_POD.exec(base);
    if (!m) return { id: base, alias: [] };
    const codice = base.slice(0, m.index).replace(/[\s_-]+$/, "");
    return { id: m[0].toUpperCase(), alias: [codice, base].filter((x) => x && x !== m[0]) };
  }
  // intestazioni di una riga per giorno senza colonna id: «00:00-00:15», «0:00», «h1», «q1»
  const COL_ORARIA = /^(\d{1,2}[:.]\d{2}(\s*-\s*\d{1,2}[:.]\d{2})?|[hq]_?\d{1,2})$/i;

  // un file (una riga per giorno anche senza POD né id: è nel nome del file, altrimenti la curva si chiama «curva»)
  // → { letti: Map(id → { v: Map(anno × 10000 + ora → kWh), anni, fuso }), alias, passi, formato }
  function leggiUnFile(testo, { decimalePunto = false, nome = "" } = {}) {
    const linee = testo.split(/\r?\n/).filter((r) => r.trim());
    if (linee.length < 2) throw new Error("il file delle curve non contiene righe di dati");
    const sep = separatore(linee.find((r) => !r.trim().startsWith("#")) || linee[0]);
    const tab = righe(testo, sep);
    if (!tab.length) throw new Error("il file delle curve non contiene righe di dati");
    const testa = tab[0].map(norm), corpo = tab.slice(1);
    const col = (nomi) => testa.findIndex((x) => nomi.includes(x));
    // data e ora in due colonne (data;ORA;kWh): «ora» da sola resta la colonna della data e dell'ora
    let iOra = testa.indexOf("ora");
    let iData = testa.findIndex((x, i) => i !== iOra && COL_DATA.includes(x));
    if (iData < 0) { iData = iOra; iOra = -1; }
    const iId = col(COL_ID), iVal = col(COL_VAL);
    const avvisi = [], daNome = idDaNome(nome), letti = new Map(), alias = new Map(), passi = new Map();
    const usaNome = () => { if (daNome.alias.length) alias.set(daNome.id, daNome.alias); return daNome.id; };
    const aggiungi = (id, d, kwh) => {
      if (kwh === null || !d) return;
      const s = slot(d.mese, d.g, d.h);
      if (s === -1) return;
      if (s < 0) throw new Error(`data non valida per «${id}»: ${d.g}/${d.mese}/${d.a} ${d.h}`);
      let x = letti.get(id);
      if (!x) { x = { v: new Map(), anni: new Map(), fuso: false }; letti.set(id, x); }
      const k = d.a * 10000 + s;                // somma per anno e ora (quarti d'ora sommati)
      x.v.set(k, (x.v.get(k) || 0) + kwh);
      x.anni.set(d.a, (x.anni.get(d.a) || 0) + 1);
      if (d.fuso) x.fuso = true;
    };
    // ORA numerica: da 1 a 24 è l'ora che finisce (load-curve, bollette); se compare lo 0 è l'ora che comincia
    const daZero = iOra >= 0 && corpo.some((r) => /^0+([.,]0+)?$/.test(r[iOra] || ""));
    const quando = (r) => {
      const d = dataOra(r[iData]);
      if (!d || iOra < 0) return d;
      const t = String(r[iOra] || "").trim(), hm = /^(\d{1,2})[:.](\d{2})(?::\d{2})?$/.exec(t);
      if (hm) return { ...d, h: +hm[1], min: +hm[2] };
      if (!/^\d{1,2}([.,]0+)?$/.test(t)) return null;
      return { ...d, h: parseInt(t, 10) - (daZero ? 0 : 1), min: 0 };
    };
    const passo = (da, a) => { const m = (a - da) / 60000; if (m > 0) passi.set(m, (passi.get(m) || 0) + 1); };
    const istante = (d) => Date.UTC(d.a, d.mese - 1, d.g, d.h, d.min);
    let formato;
    const colValori = testa.map((_, i) => i).filter((i) => i !== iId && i !== iData && i !== iOra && (testa[i] !== "" || corpo.some((r) => r[i])));
    if (!decimalePunto) {
      const unaColonna = iId >= 0 && iData >= 0 && iVal >= 0;
      const p = puntoDecimale(corpo.flatMap((r) => (unaColonna ? [r[iVal]] : colValori.map((i) => r[i]))));
      decimalePunto = p === true;
      if (p === null) avvisi.push(`${nome ? `${nome}: ` : ""}i numeri come «1.234» sono letti come 1234; se sono decimali usa la virgola.`);
    }
    const giornaliero = iData >= 0 && iOra < 0 && (colValori.length === 24 || colValori.length === 96)
      && (iId >= 0 || colValori.every((i) => COL_ORARIA.test(tab[0][i])));
    if (iId >= 0 && iData >= 0 && iVal >= 0) {
      formato = "lungo";
      let prec = null;
      for (const r of corpo) {
        const d = quando(r);
        if (!d) continue;
        if (prec && prec.id === r[iId]) passo(prec.t, istante(d));
        prec = { id: r[iId], t: istante(d) };
        aggiungi(String(r[iId]), d, numero(r[iVal], decimalePunto));
      }
    } else if (giornaliero) {
      formato = "giorno";
      const min1 = colValori.length === 24 ? 60 : 15, unico = iId < 0 ? (daNome ? usaNome() : "curva") : null;
      passi.set(min1, 1);
      for (const r of corpo) {
        const d = dataOra(r[iData]);
        if (!d) continue;
        colValori.forEach((i, k) => {
          const min = k * min1;
          aggiungi(unico || String(r[iId]), { a: d.a, mese: d.mese, g: d.g, h: Math.floor(min / 60), min: min % 60 }, numero(r[i], decimalePunto));
        });
      }
    } else if (iData >= 0 || testa.length >= 2) {
      const iD = iData >= 0 ? iData : 0;
      if (iData < 0) iData = 0;
      const ids = colValori.filter((i) => i !== iD);
      // una sola colonna chiamata kWh, energia, consumo…: l'edificio è nel nome del file
      const unico = ids.length === 1 && COL_VAL.includes(testa[ids[0]]) && daNome ? usaNome() : null;
      formato = unico ? "orario" : "largo";
      let prec = null;
      for (const r of corpo) {
        const d = quando(r);
        if (!d) continue;
        if (prec !== null) passo(prec, istante(d));
        prec = istante(d);
        for (const i of ids) aggiungi(unico || String(tab[0][i]).trim(), d, numero(r[i], decimalePunto));
      }
    } else throw new Error("formato delle curve non riconosciuto: servono le colonne id, data_ora e kwh (o una colonna per edificio)");
    if (!letti.size) throw new Error("nessun valore letto: controlla le colonne della data e dei consumi");
    for (const x of letti.values()) {
      if (!x.fuso) continue;
      // con il fuso l'ora che non esiste (ultima domenica di marzo, 02-03) manca: vale zero, non è un buco da riempire
      for (const a of x.anni.keys()) {
        const k = a * 10000 + slot(3, ultimaDomenica(a, 2), 2);
        if (!x.v.has(k) && x.v.has(k - 1) && x.v.has(k + 1)) x.v.set(k, 0);
      }
      // e una o due ore possono finire nell'anno accanto: non bastano per dire che la curva copre quell'anno
      if (x.anni.size > 1) for (const [a, n] of x.anni) if (n <= 8) x.anni.delete(a);
    }
    if (daNome && letti.has(daNome.id) && !RE_POD.test(nome) && (formato === "giorno" || formato === "orario"))
      avvisi.push(`${nome}: nel nome non c'è il POD, la curva si chiama «${daNome.id}». Rinomina il file con il POD o con l'id dell'edificio.`);
    return { letti, alias, passi, formato, avvisi };
  }

  function leggiCurve(testo, opz = {}) {
    const file = Array.isArray(testo) ? testo : [{ testo, ...opz }];
    if (!file.length) throw new Error("nessun file delle curve");
    const avvisi = [], somme = new Map(), alias = new Map(), passi = new Map(), formati = [];
    let ripetute = 0;
    for (const f of file) {
      let u;
      try { u = leggiUnFile(f.testo, f); }
      catch (e) { throw file.length > 1 ? new Error(`${f.nome || "file"}: ${e.message}`) : e; }
      formati.push(u.formato);
      avvisi.push(...u.avvisi);
      u.alias.forEach((v, id) => alias.set(id, [...new Set([...(alias.get(id) || []), ...v])]));
      u.passi.forEach((n, m) => passi.set(m, (passi.get(m) || 0) + n));
      for (const [id, x] of u.letti) {
        const y = somme.get(id);
        if (!y) { somme.set(id, x); continue; }
        for (const [k, kwh] of x.v) { if (y.v.has(k)) ripetute++; else y.v.set(k, kwh); }
        x.anni.forEach((n, a) => y.anni.set(a, n));
      }
    }
    if (ripetute) avvisi.push(`Lo stesso POD o edificio è in più file: ${String(ripetute).replace(/\B(?=(\d{3})+$)/g, ".")} ore ripetute contate una volta sola.`);
    const passoMinuti = [...passi.entries()].sort((a, b) => b[1] - a[1])[0]?.[0] || 60;
    if (![15, 30, 60].includes(passoMinuti)) avvisi.push(`passo dei dati di ${passoMinuti} minuti: le ore si ottengono sommando`);
    const serie = new Map(), copertura = new Map(), anni = new Set();
    for (const [id, x] of somme) {
      const v = new Float64Array(ORE), n = new Uint8Array(ORE);
      for (const [k, kwh] of x.v) { const s = k % 10000; v[s] += kwh; n[s]++; }
      for (const a of x.anni.keys()) anni.add(a);
      let presenti = 0;
      for (let s = 0; s < ORE; s++) if (n[s]) { v[s] /= n[s]; presenti++; }
      // ore mancanti: media della stessa ora nello stesso mese
      if (presenti < ORE && presenti > 0) {
        const somma = new Float64Array(12 * 24), conta = new Uint32Array(12 * 24);
        for (let s = 0; s < ORE; s++) if (n[s]) { const k = meseDiSlot(s) * 24 + (s % 24); somma[k] += v[s]; conta[k]++; }
        const tutte = v.reduce((a, b) => a + b, 0) / presenti;
        for (let s = 0; s < ORE; s++) if (!n[s]) { const k = meseDiSlot(s) * 24 + (s % 24); v[s] = conta[k] ? somma[k] / conta[k] : tutte; }
      }
      serie.set(id, v);
      copertura.set(id, presenti / ORE);
    }
    return { serie, copertura, alias, passoMinuti, anni: [...anni].sort(), formato: [...new Set(formati)].length === 1 ? formati[0] : "misto", avvisi };
  }
  // le curve lette da un file per POD prendono la chiave dell'edificio che ha quell'id, quel POD, quel codice o quel nome;
  // il POD vale anche senza la cifra di controllo (14 caratteri)
  function collegaCurve(curve, edifici) {
    const chiave = (x) => { const t = String(x || "").trim().toUpperCase(); return RE_POD.test(t) && RE_POD.exec(t)[0] === t ? t.slice(0, 14) : t; };
    const cerca = new Map();
    for (const id of curve.serie.keys()) for (const n of [id, ...((curve.alias && curve.alias.get(id)) || [])]) if (!cerca.has(chiave(n))) cerca.set(chiave(n), id);
    const serie = new Map(), copertura = new Map(), usate = new Set();
    for (const e of edifici) {
      const k = curve.serie.has(e.id) ? e.id : cerca.get(chiave(e.id)) ?? (e.pod ? cerca.get(chiave(e.pod)) : undefined);
      if (k === undefined) continue;
      serie.set(e.id, curve.serie.get(k)); copertura.set(e.id, curve.copertura.get(k)); usate.add(k);
    }
    for (const [id, v] of curve.serie) if (!usate.has(id) && !serie.has(id)) { serie.set(id, v); copertura.set(id, curve.copertura.get(id)); }
    return { ...curve, serie, copertura };
  }
  const totale = (v) => { let s = 0; for (let i = 0; i < v.length; i++) s += v[i]; return s; };
  function somma(vettori) { const o = new Float64Array(ORE); for (const v of vettori) for (let i = 0; i < ORE; i++) o[i] += v[i]; return o; }
  function riepilogoCurva(v, pKwp = null) {
    let picco = 0, sole = 0;
    const mesi = new Array(12).fill(0), ordinate = Float64Array.from(v).sort();
    for (let s = 0; s < ORE; s++) { picco = Math.max(picco, v[s]); mesi[meseDiSlot(s)] += v[s]; if (pKwp && pKwp[s] > 0) sole += v[s]; }
    const tot = totale(v);
    return { kwh: tot, picco_kw: picco, base_kw: ordinate[Math.floor(0.05 * ORE)], mesi, kwhOreSole: pKwp ? sole : null, quotaOreSole: pKwp && tot ? sole / tot : null };
  }

  // ------------------------------------------------------------------ produzione per kWp
  function produzionePerKwp(clima, lat, lon, { inclinazione = 25, orientamento = 180, perdite = 0.14, gamma = -0.0037, noct = 45 } = {}) {
    const E = ED();
    if (!E || !clima || !Array.isArray(clima.ghi)) throw new Error("clima orario mancante");
    clima = E.completaClima(clima);          // ore senza radiazione (null): media della stessa ora nello stesso mese
    const out = new Float64Array(ORE), conta = new Uint8Array(ORE);
    const iso = /(Z|[+-]\d{2}:?\d{2})$/.test(clima.inizio) ? clima.inizio : `${clima.inizio}Z`;   // l'archivio è in UTC
    const t0 = Date.parse(iso), passo = clima.passo_ore || 1;
    for (let i = 0; i < clima.ghi.length; i++) {
      const fine = t0 + i * passo * 3600000, s = slotDaUtc(fine - 3600000);   // valore dell'ora precedente
      if (s < 0) continue;
      conta[s]++;
      const ghi = clima.ghi[i];
      if (!(ghi > 0)) continue;
      const dhi = clima.dhi && clima.dhi[i] !== null && clima.dhi[i] !== undefined ? clima.dhi[i] : 0.3 * ghi;
      const sole = E.sole(new Date(fine - 1800000), lat, lon);
      if (sole.altezza <= 0) continue;
      const poa = E.trasponi(ghi, dhi, sole, inclinazione, orientamento).poa;
      const ta = clima.t && clima.t[i] !== null && clima.t[i] !== undefined ? clima.t[i] : 15;
      const tc = ta + poa * (noct - 20) / 800;
      out[s] += Math.max(0, poa / 1000 * (1 + gamma * (tc - 25)) * (1 - perdite));
    }
    for (let s = 0; s < ORE; s++) if (conta[s] > 1) out[s] /= conta[s];
    return out;
  }

  // ------------------------------------------------------------------ simulazione con l'accumulo
  // consumi e pKwp: Float64Array(8760) kWh; P in kW; E accumulo = h × P (kWh), potenza = crate × E
  function simula(consumi, pKwp, P, { h = 0, crate = 0.5, rendimento = 0.9, socMin = 0.1, dettaglio = false } = {}) {
    const E = h * P, Pb = E * crate, eta = Math.sqrt(rendimento), Emin = socMin * E;
    let soc = Emin, prod = 0, imm = 0, cond = 0, car = 0, sca = 0, cons = 0;
    const ore = dettaglio ? { prod: new Float64Array(ORE), imm: new Float64Array(ORE), cond: new Float64Array(ORE) } : null;
    for (let s = 0; s < ORE; s++) {
      const p = P * pKwp[s], c = consumi[s];
      let carica = 0, scarica = 0;
      if (E > 0) {
        carica = Math.min(Math.max(p - c, 0), Pb, (E - soc) / eta);
        soc += carica * eta;
        scarica = Math.min(Math.max(c - (p - carica), 0), Pb, Math.max(0, soc - Emin) * eta);
        soc -= scarica / eta;
      }
      const im = p - carica + scarica, ec = Math.min(im, c);
      prod += p; imm += im; cond += ec; car += carica; sca += scarica; cons += c;
      if (ore) { ore.prod[s] = p; ore.imm[s] = im; ore.cond[s] = ec; }
    }
    return { P, E, Pb, produzione: prod, immessa: imm, condivisa: cond, carica: car, scarica: sca, consumi: cons,
      quotaProduzione: prod ? cond / prod : 1, quotaImmessa: imm ? cond / imm : 1, autosufficienza: cons ? cond / cons : 0, ore };
  }
  const quotaDi = (r, den) => (den === "immessa" ? r.quotaImmessa : r.quotaProduzione);

  // P* più alta (kW, arrotondata per difetto al kW) con quota condivisa ≥ qMin; la quota scende al crescere di P
  function dimensiona(consumi, pKwp, opz = {}) {
    const o = { ...PREDEFINITI, ...opz };
    const resa = totale(pKwp), cons = totale(consumi);
    if (!(resa > 0)) throw new Error("produzione nulla: controlla il clima del comune");
    if (!(cons > 0)) return { P: 0, motivo: "consumi nulli", ...vuoto(o) };
    const q = (P) => quotaDi(simula(consumi, pKwp, P, o), o.denominatore);
    let lo = 0, hi = Math.max(1, 3 * cons / resa);
    let giri = 0;
    while (q(hi) >= o.qMin && giri++ < 20) hi *= 2;
    for (let i = 0; i < 50 && hi - lo > 0.5; i++) { const m = (lo + hi) / 2; if (q(m) >= o.qMin) lo = m; else hi = m; }
    let P = Math.floor(lo), motivo = "quota condivisa minima";
    if (o.potenzaMassima && P > o.potenzaMassima) { P = Math.floor(o.potenzaMassima); motivo = "potenza massima indicata"; }
    if (P < 1) return { P: 0, motivo: "nemmeno 1 kW rispetta la quota condivisa minima", ...vuoto(o) };
    const r = simula(consumi, pKwp, P, { ...o, dettaglio: false });
    return { ...r, motivo, quota: quotaDi(r, o.denominatore), resa_kwh_kwp: resa, ...impianti(P, r.E, o) };
  }
  function vuoto(o) { return { E: 0, produzione: 0, condivisa: 0, quota: null, impianti: [], nImpianti: 0, haTotali: 0, haSau: 0, tipo: o.tipo }; }
  // impianti da P_max al massimo, tutti uguali; superficie di ognuno (indicativa) e quota che conta come suolo agricolo
  function impianti(P, E, o = PREDEFINITI) {
    const t = TIPI[o.tipo] || TIPI.fisso, pm = o.potenzaMassimaImpianto || 1000;
    const n = P > 0 ? Math.ceil(P / pm - 1e-9) : 0;
    const lista = [];
    for (let i = 0; i < n; i++) {
      const p = P / n, e = E / n;
      const ha = p / 1000 * t.haMw + ACCESSORI_HA + e / 1000 * ACCUMULO_HA_MWH;
      lista.push({ kw: p, kwh_accumulo: e, ha, haMin: ha, haMax: ha * (o.tolleranza || 1.3), haSau: ha * t.quotaSau });
    }
    return { impianti: lista, nImpianti: n, haTotali: lista.reduce((s, x) => s + x.ha, 0), haSau: lista.reduce((s, x) => s + x.haSau, 0),
      tipo: o.tipo, tipoNome: t.nome, haMw: t.haMw };
  }

  // ------------------------------------------------------------------ terreni
  function distanzaM(lon1, lat1, lon2, lat2) {
    const r = Math.PI / 180, dLat = (lat2 - lat1) * r, dLon = (lon2 - lon1) * r;
    const a = Math.sin(dLat / 2) ** 2 + Math.cos(lat1 * r) * Math.cos(lat2 * r) * Math.sin(dLon / 2) ** 2;
    return 2 * 6371000 * Math.asin(Math.min(1, Math.sqrt(a)));
  }
  const PESI = { distanza: 35, superficie: 30, coltura: 20, unico: 15 };
  // classe della particella (fase 1): C = agricola non idonea per default (ammessi impianti CER fino a 1 MW o
  // agrivoltaico, art. 10 L.R. 5/2026); A = probabile coltura certificata (solo agrivoltaico); la classe I (aree idonee)
  // e la X (vincoli) arriveranno con gli strati regionali (fase 2)
  const it = (x, d = 2) => x.toFixed(d).replace(".", ",");
  function classeTerreno(t) {
    if (t.prob_coltura !== null && t.prob_coltura !== undefined && t.prob_coltura >= 50) return "A";
    return "C";
  }
  // (24/11/2026 sera) art. 10, c. 7 della L.R. 5/2026 come modificato dalla L.R. 27/10/2026 n. 15: senza più il limite di
  // 1 MW (resta quello degli incentivi del GSE per le CER, «Potenza massima per impianto»)
  const NOMI_CLASSI = {
    A: "probabile coltura certificata: solo agrivoltaico (serve l'attestazione di un agronomo)",
    C: "agricola non idonea: impianti a terra intestati a una CER o nella sua disponibilità, oppure agrivoltaico",
  };
  // t: { area_m2, distanza_m, prob_coltura (0-100 o null), n_enti, vincolo }; f: { haMin, haMax, distanzaMaxM, tipo, limite10 }
  // (24/11/2026 sera) limite10: occupazione al massimo del 10% del terreno con colture certificate (DAL 125/2023, parti
  // sulle colture di pregio, rimaste in vigore con l'art. 21 della L.R. 5/2026: interpretazione prudente, a scelta)
  function punteggioTerreno(t, f, pesi = PESI) {
    // (24/11/2026 sera) vincoli paesaggistici della Regione: conta solo la parte libera della particella; esclusa se
    // vincolata per metà o più
    const qv = Math.min(1, Math.max(0, +t.quota_vincolata || 0));
    const haTot = (t.area_m2 || 0) / 10000, ha = haTot * (1 - qv);
    const classe = classeTerreno(t);
    const motivi = [];
    if (qv >= 0.5) motivi.push(`vincoli paesaggistici sul ${Math.round(qv * 100)} % (${t.vincoli || "art. 136 e 142 del D.Lgs. 42/2004"})`);
    const k = classe === "A" && f.limite10 ? 10 : 1, haMin = f.haMin * k, haMax = f.haMax * k;
    if (t.vincolo && t.vincolo.classe === "non_idonea") motivi.push(`in area non idonea (${t.vincolo.nome})`);
    if (ha < haMin) motivi.push(`superficie${qv > 0 ? " libera dai vincoli" : ""} ${it(ha)} ha sotto ${it(haMin)} ha${k > 1 ? " (limite del 10% sulle colture certificate)" : ""}`);
    if (t.distanza_m > f.distanzaMaxM) motivi.push(`oltre ${it(f.distanzaMaxM / 1000, 1)} km dalla cabina`);
    if (classe === "A" && f.tipo !== "agrivoltaico") motivi.push("probabile coltura certificata: ammesso solo l'agrivoltaico");
    const ammesso = !motivi.length;
    // aderenza alla superficie giusta: 1 dentro la fascia, poi scende con l'eccesso (un terreno troppo grande si può usare
    // in parte, quindi resta ammesso)
    const sup = ha <= haMax ? 1 : Math.max(0, 1 - (ha / haMax - 1) / 4);
    const dist = Math.max(0, 1 - t.distanza_m / f.distanzaMaxM);
    const col = t.prob_coltura === null || t.prob_coltura === undefined ? 0.5 : 1 - t.prob_coltura / 100;
    const unico = (t.n_enti || 1) === 1 ? 1 : 0.5;
    const tot = pesi.distanza + pesi.superficie + pesi.coltura + pesi.unico;
    const punti = ammesso ? Math.round(100 * (pesi.distanza * dist + pesi.superficie * sup + pesi.coltura * col + pesi.unico * unico) / tot) : 0;
    return { punti, ammesso, motivi, classe, ha: haTot, haLibera: ha };
  }
  // fabbisogno di una cabina per il bando: numero di terreni e fascia di superficie
  function fabbisognoTerreni(d, o = PREDEFINITI) {
    if (!d || !d.nImpianti) return { n: 0, haMin: 0, haMax: 0 };
    const x = d.impianti[0];
    return { n: d.nImpianti, haMin: x.haMin, haMax: x.haMax, kwImpianto: x.kw, kwhAccumulo: x.kwh_accumulo, distanzaMaxM: (o.distanzaKm || 5) * 1000, tipo: o.tipo };
  }

  const API = { ORE, PREDEFINITI, TIPI, ACCESSORI_HA, ACCUMULO_HA_MWH, PESI, NOMI_CLASSI, slot, slotDaUtc, scartoRoma, meseDiSlot, dataOra,
    numero, puntoDecimale, idDaNome, leggiCurve, collegaCurve, totale, somma, riepilogoCurva, produzionePerKwp, simula, dimensiona, impianti, distanzaM, classeTerreno,
    punteggioTerreno, fabbisognoTerreni, bisestile };
  radice.EUGENIO_CER_FV = API;
  if (typeof module !== "undefined" && module.exports) module.exports = API;
})(typeof self !== "undefined" ? self : globalThis);
