"use strict";
// Compila nel browser il modello strumenti/FV_autoconsumo.xlsx (26/12/2026): scrive nell'XML del solo foglio «Dati» gli ingressi, le
// serie orarie e i risultati di controllo, in UNA passata (una ricerca per cella richiederebbe minuti). Formule, grafici, stili
// e stampa del modello restano com'erano; tutto si ricalcola all'apertura. Il file non passa dal server.
//
//  EUGENIO_XLSX.compila(fflate, buffer, campi, ingressi, risultati[, testi]) → Uint8Array
//     campi    = dati/fv/campi.json intero ({ campi, controllo }) oppure il solo elenco dei campi
//     ingressi = { valori, serie } del contratto della fase 20      testi = { fonte_meteo, compilato }
//  await EUGENIO_XLSX.scarica({ modello, campi, ingressi, risultati, testi })   in un Web Worker (questo stesso file), con
//     ripiego nella pagina se il browser non li ammette
//  EUGENIO_XLSX.celle(campi, ingressi, risultati, testi) → Map(cella → valore)
(function (radice) {
  const COL = (r) => r.replace(/\d+/g, ""), RIGA = (r) => +r.replace(/\D+/g, "");
  const numCol = (c) => [...c].reduce((n, x) => n * 26 + x.charCodeAt(0) - 64, 0);
  function nomeCol(n) { let s = ""; while (n > 0) { s = String.fromCharCode(65 + (n - 1) % 26) + s; n = Math.floor((n - 1) / 26); } return s; }
  const vuoto = (v) => v === null || v === undefined || v === "" || (typeof v === "number" && !Number.isFinite(v));
  const esc = (s) => String(s).replace(/[\x00-\x08\x0b\x0c\x0e-\x1f]/g, "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  const percorso = (o, p) => p.split(".").reduce((x, k) => (x === null || x === undefined ? null : x[k]), o);

  function celle(campi, ingressi, risultati, testi = {}) {
    const lista = Array.isArray(campi) ? campi : campi.campi, controllo = Array.isArray(campi) ? [] : campi.controllo || [];
    const out = new Map(), val = ingressi.valori || {}, serie = ingressi.serie || {};
    for (const c of lista) {
      const [da] = c.cella.split(":"), c0 = numCol(COL(da)), r0 = RIGA(da);
      if (c.tipo === "oraria") {
        const s = serie[c.id] || null, col = COL(da);
        if (s && s.length !== c.righe) throw new Error(`${c.nome}: servono ${c.righe} valori, ne ho ${s.length}`);
        for (let i = 0; i < c.righe; i++) out.set(col + (r0 + i), s ? s[i] : null);
        continue;
      }
      const v = val[c.id] === undefined ? c.predefinito : val[c.id];
      if (c.righe === 1 && c.colonne === 1) { out.set(da, v); continue; }
      const piatta = Array.isArray(v) && !Array.isArray(v[0]);
      for (let r = 0; r < c.righe; r++) for (let k = 0; k < c.colonne; k++) out.set(nomeCol(c0 + k) + (r0 + r), !v ? null : piatta ? (r ? null : v[k]) : v[r] ? v[r][k] : null);
    }
    for (const c of controllo) out.set(c.cella, c.id in testi ? testi[c.id] : c.percorso ? percorso(risultati || {}, c.percorso) : null);
    for (const [k, v] of out) if (vuoto(v)) out.set(k, null); else if (typeof v === "boolean") out.set(k, v ? "si" : "no");
    return out;
  }

  function percorsoFoglio(ff, files, nome) {
    const wb = ff.strFromU8(files["xl/workbook.xml"]), rels = ff.strFromU8(files["xl/_rels/workbook.xml.rels"]);
    const sh = [...wb.matchAll(/<sheet\b[^>]*>/g)].map((m) => m[0]).find((s) => (s.match(/\bname="([^"]*)"/) || [])[1] === nome);
    const id = sh && (sh.match(/\br:id="([^"]+)"/) || [])[1];
    const rel = id && [...rels.matchAll(/<Relationship\b[^>]*>/g)].map((m) => m[0]).find((r) => (r.match(/\bId="([^"]+)"/) || [])[1] === id);
    const t = rel && (rel.match(/\bTarget="([^"]+)"/) || [])[1];
    if (!t) throw new Error(`foglio «${nome}» non trovato nel modello`);
    return t.startsWith("/") ? t.slice(1) : `xl/${t}`;
  }
  // tutte le celle in una passata; ogni cella da scrivere deve esistere già nel modello (con il suo stile)
  function scrivi(xml, valori) {
    let n = 0;
    const out = xml.replace(/<c r="([A-Z]+\d+)"([^>]*?)(?:\/>|>([\s\S]*?)<\/c>)/g, (tutto, ref, a, dentro) => {
      if (!valori.has(ref)) return tutto;
      if (dentro && dentro.includes("<f")) throw new Error(`la cella ${ref} del modello contiene una formula`);
      n++;
      const v = valori.get(ref), s = a.match(/\bs="(\d+)"/), stile = s ? ` s="${s[1]}"` : "";
      if (v === null) return `<c r="${ref}"${stile}/>`;
      if (typeof v === "number") return `<c r="${ref}"${stile}><v>${v}</v></c>`;
      return `<c r="${ref}"${stile} t="inlineStr"><is><t xml:space="preserve">${esc(v)}</t></is></c>`;
    });
    if (n !== valori.size) {
      const ci = new Set([...xml.matchAll(/<c r="([A-Z]+\d+)"/g)].map((m) => m[1])), manca = [...valori.keys()].filter((k) => !ci.has(k));
      throw new Error(`nel modello mancano ${manca.length} celle (${manca.slice(0, 5).join(", ")}…): pagina e modello non sono della stessa versione`);
    }
    return out;
  }
  // via i risultati salvati delle formule: senza ricalcolo si vedrebbero quelli dell'esempio
  const senzaRisultati = (xml) => xml.replace(/(<f\b[^>]*?(?:\/>|>[^<]*<\/f>))<v>[^<]*<\/v>/g, "$1");

  function compila(ff, buffer, campi, ingressi, risultati, testi = {}) {
    const files = ff.unzipSync(buffer instanceof Uint8Array ? buffer : new Uint8Array(buffer));
    const foglio = percorsoFoglio(ff, files, (Array.isArray(campi) ? null : campi.foglio) || "Dati");
    files[foglio] = ff.strToU8(scrivi(ff.strFromU8(files[foglio]), celle(campi, ingressi, risultati, testi)));
    for (const k of Object.keys(files)) if (/^xl\/worksheets\/[^/]+\.xml$/.test(k)) files[k] = ff.strToU8(senzaRisultati(ff.strFromU8(files[k])));
    delete files["xl/calcChain.xml"];
    for (const k of ["[Content_Types].xml", "xl/_rels/workbook.xml.rels"]) files[k] = ff.strToU8(ff.strFromU8(files[k]).replace(/<(Override|Relationship)\b[^>]*calcChain[^>]*\/>/g, ""));
    let wb = ff.strFromU8(files["xl/workbook.xml"]);
    if (!/<calcPr\b[^>]*fullCalcOnLoad="1"/.test(wb)) wb = /<calcPr\b/.test(wb) ? wb.replace(/<calcPr\b/, '<calcPr fullCalcOnLoad="1"') : wb.replace(/(<\/definedNames>|<\/sheets>)(?![\s\S]*<\/definedNames>)/, '$1<calcPr calcId="0" fullCalcOnLoad="1"/>');
    files["xl/workbook.xml"] = ff.strToU8(wb);
    return ff.zipSync(files, { level: 6 });
  }

  const api = { compila, celle, scrivi };
  if (typeof module !== "undefined" && module.exports) { module.exports = api; return; }
  radice.EUGENIO_XLSX = api;

  // ------------------------------------------------------------------ dentro il worker
  if (typeof document === "undefined") {
    radice.onmessage = (e) => {
      try {
        if (!radice.fflate) importScripts(`lib/fflate/fflate.js${location.search}`);
        const d = e.data, b = compila(radice.fflate, d.modello, d.campi, d.ingressi, d.risultati, d.testi);
        postMessage({ ok: true, byte: b }, [b.buffer]);
      } catch (err) { postMessage({ ok: false, errore: err.message || String(err) }); }
    };
    return;
  }
  // ------------------------------------------------------------------ nella pagina
  const QUESTO = document.currentScript ? document.currentScript.src : "xlsx_compila.js", V = (QUESTO.match(/\?v=\w+/) || [""])[0];
  let libreria = null;
  // fflate solo quando serve (Excel, curve in .xlsx o .ods)
  api.fflate = () => {
    if (radice.fflate) return Promise.resolve(radice.fflate);
    if (!libreria) libreria = new Promise((ok, ko) => {
      const s = document.createElement("script"); s.src = `lib/fflate/fflate.js${V}`;
      s.onload = () => (radice.fflate ? ok(radice.fflate) : ko(new Error("libreria zip non disponibile")));
      s.onerror = () => { libreria = null; s.remove(); ko(new Error("libreria zip non raggiungibile: riprova")); };
      document.head.appendChild(s);
    });
    return libreria;
  };
  api.scarica = async (d) => {
    let w = null;
    try { w = new Worker(QUESTO); } catch (e) { w = null; }
    if (w) {
      try {
        const r = await new Promise((ok, ko) => { w.onmessage = (e) => ok(e.data); w.onerror = (e) => { e.preventDefault(); ko(new Error("worker")); }; w.postMessage(d); });
        if (!r.ok) throw Object.assign(new Error(r.errore), { definitivo: true });
        return r.byte;
      } catch (e) { if (e.definitivo) throw e; } finally { w.terminate(); }
    }
    return compila(await api.fflate(), d.modello, d.campi, d.ingressi, d.risultati, d.testi);
  };
})(typeof self !== "undefined" ? self : globalThis);
