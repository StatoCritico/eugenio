"use strict";
// Cogenerazione › parti comuni delle pagine cog-* (30/12/2026): modulo dei dati, prezzi scritti a mano o dai file dell'utente, risultati, download,
// collegamento, passaggio tra pagine. Tutto nel browser: al server non arriva nessun valore scritto o caricato.
//
//  const pag = EUGENIO_COG_PAGINA.crea({ nome, titolo, file, gruppi: [{ titolo, aiuto, campi: [campo | "consumi" | "gme"] }], serve: (v) => [[testo, id]], calcola: (pag) => risultato, fonti })
//     campo     { id, nome, unita, tipo: "num" | "perc" | "scelta" | "casella" | "comune", pre, min, max, aiuto, voci, se: (v) => bool, privato }
//               privato = non va nel collegamento (consumi, misure)
//     risultato { cifre: [[valore, unità, testo, nota]], frase, avvisi: [{ livello, titolo, testo }], blocchi: [{ id, titolo, testo, grafico | tabella | scala | nodo }] }
//  pag.v       valori (percentuali come frazioni)     pag.serie { ElMis, GasGiorno }     pag.gme { el, gas }     pag.cat, pag.norme
//  sessionStorage["eugenio-chp"] = { versione: 1, ingressi, comune, sintesi }: solo in questa scheda del browser, mai nel collegamento
(function () {
  const $ = (id) => document.getElementById(id), CHIAVE = "eugenio-chp", K = window.EUGENIO_COG, CHP = window.EUGENIO_CHP, G = window.EUGENIO_FV_GRAFICI, COL = window.EUGENIO_COLLEGAMENTO;
  const V = ((document.currentScript && document.currentScript.src.match(/\?v=\w+/)) || [""])[0], fin = Number.isFinite;
  const MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre"], BREVI = MESI.map((m) => m.slice(0, 3));
  const h = (tag, cls, t) => { const e = document.createElement(tag); if (cls) e.className = cls; if (t !== undefined && t !== null) e.textContent = t; return e; };
  const fmt = (v, d = 0) => (v === null || v === undefined || !fin(+v) ? "–" : window.EUGENIO_NUMERI.formato(v, d).replace(/^-(?=[0,.]*$)/, "").replace(/^-/, "−"));
  // «1.500» vale 1500 dove i numeri possono essere grandi; «0.38», «38.5» e «1.5» hanno il punto decimale
  function numero(t, max = Infinity) {
    t = String(t).trim().replace(/[\s\u00a0]/g, "").replace(/−/g, "-");
    if (t.includes(",")) t = t.replace(/\./g, "").replace(",", ".");
    else if (/^-?[1-9]\d{0,2}(\.\d{3})+$/.test(t) && (max === null || max === undefined || max >= 1000)) t = t.replace(/\./g, "");
    return /^[-+]?(\d+\.?\d*|\.\d+)$/.test(t) ? Number(t) : NaN;
  }
  // «del 73 %», «dell'80 %», «dell'11 %»
  const del = (x, d = 0) => { const t = fmt(100 * x, d); return `${/^(8|11($|,))/.test(t) ? "dell'" : "del "}${t} %`; };
  const scritto = (x) => (x === null || x === undefined || x === "" ? "" : typeof x === "number" ? String(+x.toFixed(6)).replace(".", ",") : String(x));
  const DA_FILE = "medie dei dati GME", A_MANO = "a mano";
  const json = async (u) => { const r = await fetch(u + V); if (!r.ok) throw new Error(`${u} non disponibile (${r.status})`); return r.json(); };
  let catalogo = null;
  const dati = () => (catalogo ||= Promise.all([json("dati/chp/campi.json"), json("dati/chp/parametri_chp.json"), json("dati/chp/modelli.json").catch(() => ({ modelli: [] }))]).then(([cat, par, mod]) => ({ cat, norme: window.EUGENIO_CAR.tabelle(par), modelli: mod })));
  const messaggioDi = (nodo) => (t, errore = false) => { nodo.textContent = t; nodo.classList.toggle("errore", errore); };

  // ================================================================== campi comuni a più pagine
  const elenco = (cat, id) => cat.tabelle.find((t) => t.id === id);
  const CAMPI = {
    macchina: [
      { id: "Modello", nome: "Modello", tipo: "modello", aiuto: "Riempie potenza e rendimenti; poi puoi correggerli. Oppure scrivili tu dalla scheda tecnica." },
      { id: "kWe", nome: "Potenza elettrica", unita: "kWe", min: 1, max: 100000 },
      { id: "etaE", nome: "Rendimento elettrico", unita: "%", tipo: "perc", min: 0.1, max: 0.65, aiuto: "A pieno carico, sul potere calorifico inferiore (PCI)." },
      { id: "etaT", nome: "Rendimento termico", unita: "%", tipo: "perc", min: 0.05, max: 0.85, aiuto: "Calore recuperabile, a pieno carico, sul PCI." },
    ],
    manutenzione: { id: "ManutOverride", nome: "Manutenzione", unita: "€/MWh elettrico", min: 0, max: 200, aiuto: "Contratto completo, senza IVA: chiedilo al fornitore." },
    caldaie: { id: "EtaCaldaie", nome: "Rendimento medio delle caldaie", unita: "%", tipo: "perc", min: 0.5, max: 1.1, aiuto: "Stagionale, sul PCI." },
    soggetto: { id: "TipoSoggetto", nome: "Chi paga", tipo: "scelta", voci: ["ente pubblico", "impresa", "ente non commerciale", "condominio"], pre: "ente pubblico", aiuto: "L'impresa di solito detrae l'IVA; gli altri no, e l'IVA diventa un costo." },
    acquisto: [1, 2, 3].map((f) => ({ id: `Acq${f}`, nome: `Elettricità comprata, F${f}`, unita: "€/kWh", min: 0, max: 1 })),
    immissione: [{ id: "OriginePrezzoImm", nome: "Prezzo dell'elettricità immessa", tipo: "scelta", voci: [A_MANO, DA_FILE], nomi: { [DA_FILE]: "medie dei dati che carico" }, pre: A_MANO },
      ...[1, 2, 3].map((f) => ({ id: `Ces${f}`, nome: `Elettricità immessa, F${f}`, unita: "€/kWh", min: -0.5, max: 1, da: "el", aiuto: f === 1 ? "Vuoto vale 0 €." : "" })),
      { id: "CostoVendita", nome: "Trattenuta di chi la ritira", unita: "€/MWh", pre: 0, min: 0, max: 100, se: (v) => v.OriginePrezzoImm === DA_FILE }],
    gas: [{ id: "OriginePrezzoGas", nome: "Prezzo del gas", tipo: "scelta", voci: [A_MANO, DA_FILE], nomi: { [DA_FILE]: "media dei dati che carico" }, pre: A_MANO },
      { id: "PGcald", nome: "Gas", unita: "€/Sm³", min: 0, max: 3, da: "gas", aiuto: "Senza accise e IVA, con trasporto e oneri." },
      { id: "GasSpread", nome: "Gas: costi oltre la materia prima", unita: "€/Sm³", pre: 0, min: -0.5, max: 1, se: (v) => v.OriginePrezzoGas === DA_FILE, aiuto: "Trasporto, oneri e margine del fornitore." }],
  };

  // ================================================================== pagina
  function crea(def) {
    const box = $("cog-modulo"), ris = $("cog-risultati"), st = { v: {}, serie: { ElMis: null, GasGiorno: null }, gme: { el: null, gas: null }, comune: null, errori: new Map(), cat: null, norme: null, modelli: null, risultato: null, pronto: false, note: {}, ripreso: null };
    const campi = new Map(), nodi = new Map(), pag = { ...st, def }; let attesa = 0, giri = 0;
    Object.setPrototypeOf(pag, st); for (const k of Object.keys(st)) Object.defineProperty(pag, k, { get: () => st[k], set: (x) => { st[k] = x; }, enumerable: true });

    const predefinito = (c) => { if (c.pre !== undefined) return c.pre; const x = st.cat && st.cat.campi.find((y) => y.id === c.id); return x && x.predefinito !== undefined ? x.predefinito : null; };
    const val = (id) => { const c = campi.get(id); return st.v[id] !== undefined && st.v[id] !== null ? st.v[id] : c ? predefinito(c) : null; };
    pag.val = val;
    // valori completi, con i predefiniti e i prezzi ricavati dai file
    pag.valori = () => { const o = {}; for (const id of campi.keys()) o[id] = val(id); for (const k of ["Mod", "GasFattM", "ElFattMF", "FrigoMese"]) if (st.v[k]) o[k] = st.v[k]; return { ...o, ...prezziDaFile(o) }; };
    function prezziDaFile(v) {
      const o = {}, { el, gas } = st.gme;
      if (v.OriginePrezzoImm === DA_FILE) { const m = el && el.medie; [m && m.f1, m && m.f2, m && m.f3].forEach((x, i) => { o[`Ces${i + 1}`] = fin(x) && x !== null ? (x - (v.CostoVendita || 0)) / 1000 : null; }); }
      if (v.OriginePrezzoGas === DA_FILE) o.PGcald = gas ? gas.media * K.CONV_PCS + (v.GasSpread || 0) : null;
      return o;
    }
    function imposta(id, x) { if (x === null || x === undefined || x === "") delete st.v[id]; else st.v[id] = x; st.errori.delete(id); aggiorna(); }
    let mostraTutti = () => { for (const n of nodi.values()) n.mostra(); };
    function aggiorna() { visibili(); clearTimeout(attesa); attesa = setTimeout(calcola, 150); if (COL) COL.aggiorna(); }
    function visibili() { const v = pag.valori(); for (const [id, n] of nodi) { const c = campi.get(id); if (c.se) n.riga.hidden = !c.se(v); if (c.da) { const f = v[c.da === "el" ? "OriginePrezzoImm" : "OriginePrezzoGas"] === DA_FILE; n.campo.readOnly = f; n.riga.classList.toggle("cog-calcolato", f); if (f) n.campo.value = fin(v[id]) && v[id] !== null ? fmt(v[id], 4) : ""; else if (document.activeElement !== n.campo) n.mostra(); } } }

    // ---------------------------------------------------------------- modulo
    function rigaCampo(c) {
      campi.set(c.id, c);
      const casella = c.tipo === "casella", riga = h(c.tipo === "comune" ? "div" : "label", `cog-campo${casella ? " cog-casella" : ""}${c.tipo === "comune" ? " combo-comune" : ""}`), nome = h("span", "cog-nome", c.nome), err = h("span", "fv-errore"), id = `cog-${c.id}`; err.hidden = true; err.id = `${id}-errore`; riga.dataset.campo = c.id;
      if (c.unita) nome.append(" ", h("small", null, `(${c.unita})`));
      let e, mostra;
      const errore = (t) => { err.textContent = t || ""; err.hidden = !t; e.setAttribute("aria-invalid", String(!!t)); };
      if (c.tipo === "scelta" || c.tipo === "modello") {
        e = h("select"); const riempi = () => { if (c.tipo === "modello") riempiModelli(e); else { e.replaceChildren(...(typeof c.voci === "function" ? c.voci(st) : c.voci).map((x) => new Option((c.nomi && c.nomi[x]) || x, x))); } mostra(); };
        mostra = () => { const x = val(c.id); e.value = x === null ? "" : String(x); };
        e.addEventListener("change", () => { if (c.tipo === "modello") scegliModello(e.value); else imposta(c.id, c.numero ? +e.value : e.value); if (c.su) c.su(pag); }); nodi.set(c.id, { mostra, riga, campo: e, riempi });
        if (typeof c.voci !== "function" && c.tipo !== "modello") riempi();
      } else if (casella) { e = h("input"); e.type = "checkbox"; mostra = () => { e.checked = val(c.id) === "Sì"; }; e.addEventListener("change", () => imposta(c.id, e.checked ? "Sì" : "No")); nodi.set(c.id, { mostra, riga, campo: e }); } else if (c.tipo === "comune") {
        e = h("input"); e.type = "text"; e.placeholder = "scrivi il nome"; mostra = () => {}; nodi.set(c.id, { mostra, riga, campo: e });
      } else {
        const perc = c.tipo === "perc"; e = h("input"); e.type = "text"; e.inputMode = "decimal"; e.autocomplete = "off"; if (c.obbligatorio !== false && predefinito(c) === null) e.placeholder = c.segnaposto || "";
        mostra = (forza) => { if (document.activeElement === e && forza !== true) return; const x = val(c.id); e.value = x === null ? "" : scritto(perc ? x * 100 : x); if (!st.errori.has(c.id)) errore(null); };
        const max = perc ? 100 * c.max : c.max;
        e.addEventListener("input", () => {
          if (e.readOnly) return;
          if (!e.value.trim()) { errore(null); imposta(c.id, null); return; }
          let x = numero(e.value, max); const t = !fin(x) ? "scrivi un numero" : c.min !== undefined && x < (perc ? 100 * c.min : c.min) - 1e-9 ? `almeno ${scritto(perc ? 100 * c.min : c.min)}` : c.max !== undefined && x > max + 1e-9 ? `al massimo ${fmt(max)}` : null;
          errore(t); if (perc) x = Math.round(x * 1e6) / 1e8;
          if (t) { delete st.v[c.id]; st.errori.set(c.id, t); aggiorna(); } else imposta(c.id, x);
        });
        e.addEventListener("blur", () => { if (!st.errori.has(c.id)) mostra(true); });
        nodi.set(c.id, { mostra, riga, campo: e });
      }
      e.id = id; e.setAttribute("aria-describedby", err.id);
      if (casella) riga.append(e, nome); else riga.append(nome, e);
      riga.append(err); if (c.aiuto) riga.append(h("small", "cog-aiuto", c.aiuto));
      if (c.tipo === "comune") { nome.id = `${id}-nome`; e.setAttribute("aria-labelledby", nome.id); const s = window.EUGENIO_SCELTA_COMUNE.attacca(e, { suScelta: (x) => { st.comune = x; if (c.su) c.su(pag, x); if (COL) COL.aggiorna(); } }); nodi.get(c.id).scelta = s; nodi.get(c.id).mostra = () => { if (st.comune) s.mostra(st.comune.istat); }; }
      return riga;
    }
    function riempiModelli(s) {
      const g = new Map(), el = (st.modelli && st.modelli.modelli) || []; s.replaceChildren(new Option("scrivo io i dati", ""));
      for (const m of el) { if (!g.has(m.marca)) { const o = h("optgroup"); o.label = m.marca; g.set(m.marca, o); } g.get(m.marca).appendChild(new Option(`${m.modello}, ${fmt(m.kWe)} kWe`, m.nome)); }
      s.append(...g.values());
    }
    const nota = h("p", "aiuto cog-fonte-modello"); nota.hidden = true;
    function scegliModello(nome) {
      const m = st.modelli && st.modelli.modelli.find((x) => x.nome === nome); nota.hidden = !m;
      if (!m) { delete st.v.Modello; delete st.v.Mod; aggiorna(); return; }
      Object.assign(st.v, { Modello: nome, Mod: { kWe: m.kWe, el: [m.el50, m.el75, m.el100], th: [m.th50, m.th75, m.th100], xmin: m.min, orerev: m.orerev || 0 }, kWe: m.kWe, etaE: m.el100, etaT: m.th100 });
      const f = st.modelli.fonti.find((x) => x.id === m.fonte); nota.replaceChildren("Dati del modello: "); if (f) { const a = h("a", null, f.titolo); a.href = f.indirizzo; a.target = "_blank"; a.rel = "noopener"; nota.append(a, "."); }
      nota.append(m.stimato.length ? " I rendimenti a carico ridotto sono stimati." : "", ...m.avvisi.map((x) => ` Attenzione: ${x}.`));
      mostraTutti(); aggiorna();
    }

    // ---------------------------------------------------------------- consumi del mese, curva e gas del giorno
    const COLONNE = [["GasFattM", null, "Gas (Sm³)"], ["ElFattMF", 0, "F1 (kWh)"], ["ElFattMF", 1, "F2 (kWh)"], ["ElFattMF", 2, "F3 (kWh)"], ["FrigoMese", null, "Freddo (kWh)"]];
    let celleConsumi = null;
    const cella = (k, m, j) => { const t = st.v[k]; if (!t) return null; const x = j === null ? t[m] : t[m] && t[m][j]; return Array.isArray(x) ? x[0] : x; };
    function metti(k, m, j, x) { if (!st.v[k]) st.v[k] = j === null ? new Array(12).fill(null) : Array.from({ length: 12 }, () => [null, null, null]); if (j === null) st.v[k][m] = x; else st.v[k][m][j] = x; }
    function consumi(conFreddo) {
      const d = h("div", "cog-consumi"), t = h("table", "cog-tabella"), r1 = t.createTHead().insertRow(), b = t.createTBody(), col = conFreddo ? COLONNE : COLONNE.slice(0, 4), msg = h("div", "messaggio"), dire = messaggioDi(msg); msg.setAttribute("role", "status"); msg.setAttribute("aria-live", "polite");
      r1.append(h("th", null, "Mese"), ...col.map((c) => h("th", null, c[2]))); celleConsumi = [];
      MESI.forEach((mese, m) => { const tr = b.insertRow(), th = h("th", null, mese); th.scope = "row"; tr.appendChild(th); celleConsumi.push(col.map(([k, j, nome], c) => {
        const e = h("input"); e.type = "text"; e.inputMode = "decimal"; e.autocomplete = "off"; e.setAttribute("aria-label", `${nome}, ${mese}`); tr.insertCell().appendChild(e);
        e.addEventListener("input", () => { const x = e.value.trim() ? numero(e.value) : null, no = x !== null && !(x >= 0); e.setAttribute("aria-invalid", String(no)); metti(k, m, j, no ? null : x); if (no) st.errori.set("consumi", "controlla i numeri dei consumi"); else st.errori.delete("consumi"); aggiorna(); });
        // si incolla un blocco copiato da un foglio di calcolo
        e.addEventListener("paste", (ev) => { const testo = (ev.clipboardData || { getData: () => "" }).getData("text"), righe = testo.trim().split(/\r?\n/).map((x) => x.split("\t")); if (righe.length < 2 && righe[0].length < 2) return; ev.preventDefault();
          righe.forEach((r, i) => r.forEach((x, q) => { const z = col[c + q]; if (z && m + i < 12) { const y = numero(x); if (fin(y)) metti(z[0], m + i, z[1], y); } })); mostraConsumi(); aggiorna(); });
        return { e, k, j, m }; })); });
      const tot = t.createTFoot().insertRow(); tot.append(h("th", null, "anno"), ...col.map(() => h("td"))); consumi.totali = tot;
      const file = (testo, id, su) => { const l = h("label", "bottone secondario carica-file", testo), f = h("input"); f.type = "file"; f.id = id; f.accept = ".csv,.txt"; f.hidden = true; l.appendChild(f); f.addEventListener("change", async () => { const x = f.files[0]; f.value = ""; if (!x) return; try { dire(su(await leggiTesto(x))); } catch (e) { dire(`File non letto: ${e.message}.`, true); } mostraTutti(); aggiorna(); }); return l; };
      const C = window.EUGENIO_CHP_CONSUMI, bar = h("div", "cog-barra"), esempio = h("button", "bottone secondario", "Prova con consumi inventati"), svuota = h("button", "bottone secondario", "Svuota"); esempio.type = svuota.type = "button"; esempio.id = "cog-consumi-esempio";
      const mensili = (x) => { const r = C.leggiMesiFasce(x); st.v.ElFattMF = r.mesiFasce; if (r.gas) st.v.GasFattM = r.gas; if (r.anno) st.v.Anno = r.anno; st.serie.ElMis = null; return ["Consumi mensili letti.", ...r.avvisi].join(" "); };
      bar.append(file("Carica i 12 mesi", "cog-file-mesi", mensili),
        file("Curva elettrica oraria", "cog-file-curva", (x) => { const r = C.leggiElettrico(x); st.serie.ElMis = r.ore; st.v.Anno = r.anno; st.v.ElFattMF = r.mesiFasce; return [`Curva del ${r.anno} letta: ${fmt(100 * r.copertura, 1)} % delle ore.`, ...r.avvisi].join(" "); }),
        file("Gas giornaliero", "cog-file-gas", (x) => { const r = C.leggiGas(x, { anno: st.serie.ElMis ? val("Anno") : null }); if (r.giorni) { st.serie.GasGiorno = r.giorni; } st.v.GasFattM = r.mesi; if (r.anno && !st.serie.ElMis) st.v.Anno = r.anno; return ["Gas letto.", ...r.avvisi].join(" "); }), esempio, svuota);
      esempio.addEventListener("click", async () => { try { const x = await fetch(`esempi/chp_bollette_mensili_dati_inventati.csv${V}`); if (!x.ok) throw new Error("esempio non disponibile"); mensili(await x.text()); if (conFreddo) st.v.FrigoMese = [0, 0, 0, 0, 40000, 110000, 150000, 145000, 70000, 0, 0, 0]; st.note.consumi = "DATI INVENTATI: consumi di un edificio di fantasia."; dire(st.note.consumi); mostraTutti(); aggiorna(); } catch (e) { dire(e.message, true); } });
      svuota.addEventListener("click", () => { for (const k of ["GasFattM", "ElFattMF", "FrigoMese"]) delete st.v[k]; st.serie = { ElMis: null, GasGiorno: null }; st.errori.delete("consumi"); delete st.note.consumi; dire(""); mostraConsumi(); aggiorna(); });
      const s = h("div", "tabella-scorre"); s.dataset.titolo = "Consumi del mese"; s.appendChild(t);
      d.append(h("p", "aiuto", `Scrivi le bollette di 12 mesi oppure incolla la tabella dal foglio di calcolo. Con la curva oraria il conto è più preciso.${conFreddo ? " Il freddo serve solo con l'assorbitore: è l'energia frigorifera, non l'elettricità dei frigoriferi." : ""} I file (CSV) restano nel tuo browser.`), bar, msg, s);
      return d;
    }
    function mostraConsumi() {
      if (!celleConsumi) return;
      for (const r of celleConsumi) for (const { e, k, j, m } of r) if (document.activeElement !== e) { const x = cella(k, m, j); e.value = x === null || x === undefined ? "" : fmt(x); e.setAttribute("aria-invalid", "false"); }
      totali();
    }
    function totali() { if (celleConsumi) celleConsumi[0].forEach(({ k, j }, c) => { const v = MESI.map((_, m) => cella(k, m, j)).filter(fin); consumi.totali.cells[c + 1].textContent = v.length ? fmt(v.reduce((a, b) => a + b, 0)) : ""; }); }
    async function leggiTesto(f) { const b = new Uint8Array(await f.arrayBuffer()); if (b[0] === 0x50 && b[1] === 0x4b) throw new Error("è un foglio di calcolo: salvalo in CSV"); try { return new TextDecoder("utf-8", { fatal: true }).decode(b); } catch (e) { return new TextDecoder("windows-1252").decode(b); } }

    // ---------------------------------------------------------------- prezzi dai file che l'utente ha scaricato
    let mostraGme = () => {};
    function pannelloGme({ el = true, gas = true, testo = "" } = {}) {
      const d = h("details", "cog-gme"), GME = window.EUGENIO_GME; d.append(h("summary", null, "I miei dati di mercato (facoltativi)"));
      d.append(h("p", "aiuto", `Se hai scaricato i prezzi dal sito del gestore del mercato (GME), secondo le sue condizioni d'uso, qui puoi usarli: la pagina ne ricava i valori medi nelle tre fasce. ${testo} I file restano nel tuo browser: non vanno al nostro server, né nel collegamento. EuGEnio non fornisce prezzi di borsa.`));
      const uno = (tipo, titolo, esempio) => {
        const b = h("div", "cog-gme-file"), l = h("label", "bottone secondario carica-file", titolo), f = h("input"), z = h("select"), lz = h("label", "cog-zona", "Zona "), msg = h("div", "messaggio"), dire = messaggioDi(msg), es = h("button", "bottone secondario", "Prova con prezzi inventati"), via = h("button", "bottone secondario", "Togli"), esito = h("div"); let letto = null;
        f.type = "file"; f.multiple = true; f.hidden = true; f.id = `cog-gme-${tipo}`; f.accept = ".xlsx,.xml,.csv,.txt,.zip"; l.appendChild(f); lz.appendChild(z); lz.hidden = true; es.type = via.type = "button"; es.id = `cog-gme-${tipo}-esempio`; via.hidden = true; z.id = `cog-gme-${tipo}-zona`; msg.setAttribute("role", "status"); msg.setAttribute("aria-live", "polite");
        const usa = (r) => { const cal = CHP.calendario(r.anno); st.gme[tipo] = tipo === "el" ? { ...r, medie: CHP.medieFasce(r.serie, cal), cal } : { ...r, media: r.serie.reduce((s, x) => s + (x || 0), 0) / r.serie.filter((x) => x !== null).length, cal }; };
        const leggi = async (files, inventati) => {
          dire("Leggo il file…");
          try {
            const zip = files.some((x) => /\.(xlsx|zip)$/i.test(x.name || "")); letto = await GME.leggi(files, { tipo: tipo === "el" ? "elettricita" : "gas", fflate: zip ? await window.EUGENIO_XLSX.fflate() : null });
            lz.hidden = letto.zone.length < 2; z.replaceChildren(new Option("scegli…", ""), ...letto.zone.map((x) => new Option(GME.nomeZona(x), x)));
            st.gme[tipo] = null; st.note[`gme-${tipo}`] = inventati ? "PREZZI INVENTATI: servono solo a provare la pagina." : null;
            if (letto.serie) { z.value = letto.zona; usa(letto); }
            // chi carica un file di solito vuole usarlo: l'origine si può rimettere a mano
            const o = tipo === "el" ? "OriginePrezzoImm" : "OriginePrezzoGas"; if (campi.has(o)) st.v[o] = DA_FILE;
          } catch (e) { letto = null; st.gme[tipo] = null; dire(`File non letto: ${e.message}.`, true); via.hidden = true; lz.hidden = true; esito.replaceChildren(); mostraTutti(); aggiorna(); return; }
          disegna(); mostraTutti(); aggiorna();
        };
        const disegna = () => {
          const r = st.gme[tipo]; via.hidden = !letto; esito.replaceChildren();
          if (!r) { dire(letto ? "Scegli la zona." : ""); return; }
          dire([st.note[`gme-${tipo}`], `Letti i prezzi del ${r.anno}${r.passoMinuti < 60 ? `, ogni ${r.passoMinuti} minuti` : ""}.`, ...r.avvisi].filter(Boolean).join(" "));
          if (tipo === "el") esito.appendChild(tabella([["f", "Fascia"], ["x", "Prezzo medio (€/MWh)", 2]], [["F1", r.medie.f1], ["F2", r.medie.f2], ["F3", r.medie.f3]].map(([a, x]) => ({ f: a, x })), `Medie per fascia, ${GME.nomeZona(r.zona)}, ${r.anno}`));
          else esito.appendChild(h("p", null, `Media dell'anno: ${fmt(r.media, 2)} €/MWh, cioè ${fmt(r.media * K.CONV_PCS, 4)} €/Sm³ (${scritto(K.CONV_PCS)} MWh per Sm³, sul potere calorifico superiore).`));
        };
        f.addEventListener("change", () => { const x = [...f.files]; f.value = ""; if (x.length) leggi(x, false); });
        z.addEventListener("change", () => { if (!z.value) st.gme[tipo] = null; else usa(GME.scegli(letto, z.value)); disegna(); mostraTutti(); aggiorna(); });
        es.addEventListener("click", async () => { try { const x = await fetch(`esempi/${esempio}${V}`); if (!x.ok) throw new Error("esempio non disponibile"); await leggi([{ name: "dati inventati.csv", byte: new Uint8Array(await x.arrayBuffer()) }], true); } catch (e) { dire(e.message, true); } });
        via.addEventListener("click", () => { letto = null; st.gme[tipo] = null; lz.hidden = true; const o = tipo === "el" ? "OriginePrezzoImm" : "OriginePrezzoGas"; delete st.v[o]; disegna(); mostraTutti(); aggiorna(); });
        const bar = h("div", "cog-barra"); bar.append(l, es, via, lz); b.append(bar, msg, esito); return b;
      };
      if (el) d.append(uno("el", "Prezzi dell'elettricità", "chp_prezzi_orari_dati_inventati.csv"));
      if (gas) d.append(uno("gas", "Prezzi del gas", "chp_prezzi_gas_dati_inventati.csv"));
      d.append(h("p", "aiuto", "Formati: la cartella Excel annuale con Data, Ora e zone; i file XML di uno o più giorni, anche in un archivio zip e anche a quarti d'ora; un CSV con data;ora;prezzo. Per il gas: data;prezzo. Prezzi in €/MWh."));
      mostraGme = () => { if (val("OriginePrezzoImm") === DA_FILE || val("OriginePrezzoGas") === DA_FILE) d.open = true; };
      return d;
    }

    // ---------------------------------------------------------------- calcolo e risultati
    async function calcola() {
      if (!st.pronto) return;
      totali(); mostraGme();
      const v = pag.valori(), manca = [...def.serve(v, pag), ...[...st.errori].filter(([id]) => !campi.get(id) || !campi.get(id).se || campi.get(id).se(v)).map(([id, t]) => [`${campi.get(id) ? campi.get(id).nome : "Consumi"}: ${t}`, id])], mio = ++giri, box2 = $("cog-manca");
      box2.replaceChildren(); box2.hidden = !manca.length;
      if (manca.length) {
        const d = h("div"); d.append(h("b", null, "Per il risultato manca ancora: "), "non lo inventiamo, scrivilo tu. ", h("br")); const visti = new Set();
        for (const [t, id] of manca) { if (visti.has(t)) continue; visti.add(t); const b = h("button", "bottone secondario piccolo", t); b.type = "button"; b.addEventListener("click", () => { const n = nodi.get(id) ? nodi.get(id).campo : id === "consumi" && celleConsumi ? celleConsumi[0][0].e : $(id); if (n) { const g = n.closest("details"); if (g) g.open = true; n.focus(); n.scrollIntoView({ block: "center" }); } }); d.append(b, " "); }
        box2.appendChild(d); st.risultato = null; disegna(); return;
      }
      try { const r = await def.calcola(pag, v); if (mio !== giri) return; st.risultato = r; salva(v, r); if (r.dopo) seconda(r, mio); } catch (e) {
        if (mio !== giri) return;
        console.error(e); st.risultato = null; box2.hidden = false; box2.replaceChildren(h("div", null, `Il calcolo si è fermato: ${e.message}`));
      }
      disegna();
    }
    // confronti che rifanno il calcolo più volte: arrivano dopo, senza fermare chi scrive
    function seconda(r, mio) { document.documentElement.dataset.cogCompleto = "no"; setTimeout(async () => { if (mio !== giri) return; try { const b = await r.dopo(); if (mio !== giri) return; r.blocchi = [...r.blocchi, ...b]; } catch (e) { console.error(e); } r.dopo = null; document.documentElement.dataset.cogCompleto = "sì"; disegna(); }, 350); }
    pag.ricalcola = calcola;
    function disegna() {
      const r = st.risultato; $("cog-esito").hidden = !r; document.documentElement.dataset.cogPronto = r ? "sì" : "no"; document.documentElement.dataset.cogGiro = String(giri);
      if (!r) return;
      const inventati = [...new Set([st.note.consumi, st.note["gme-el"], st.note["gme-gas"]].filter(Boolean))], vecchi = new Map([...ris.children].map((x) => [x.dataset.blocco, x])), lista = [];
      const blocco = (id, crea) => { let b = vecchi.get(id); if (!b) { b = h("section", "fv-blocco"); b.dataset.blocco = id; crea(b); } lista.push(b); return b; };
      const t = blocco("testa", (b) => b.append(h("p", "fv-frase"), h("div", "messaggio attenzione cog-inventati"), h("div", "cifre fv-cifre"))); t.children[0].textContent = r.frase || ""; t.children[1].textContent = inventati.join(" "); t.children[1].hidden = !inventati.length; t.children[2].replaceChildren(...r.cifre.map(cifra));
      if (r.avvisi && r.avvisi.length) { const a = blocco("avvisi", (b) => b.append(h("h3", null, "Avvisi"), h("ul", "fv-avvisi"))); a.lastChild.replaceChildren(...r.avvisi.map((x) => { const li = h("li", { rosso: "liv-errore", giallo: "liv-avviso" }[x.livello] || ""); if (x.titolo) li.append(h("b", null, `${x.titolo}: `)); li.append(x.testo); return li; })); }
      for (const g of r.blocchi) {
        const b = blocco(g.id, (x) => x.append(h("h3"), h("div", "fv-tela"), h("p", "aiuto"))); b.children[0].textContent = g.titolo; const tela = b.querySelector(".fv-tela"), aiuto = [...b.children].find((x) => x.classList.contains("aiuto")); aiuto.textContent = g.testo || ""; aiuto.hidden = !g.testo;
        if (!b.isConnected) ris.appendChild(b);                          // i grafici misurano il posto che hanno
        if (g.grafico) G.mostra(tela, g.titolo, g.grafico, { nomeFile: `${def.file}-${g.id}` }); else if (g.tabella) tela.replaceChildren(tabella(g.tabella.colonne, g.tabella.righe, g.titolo, g.tabella.piede)); else if (g.scala) tela.replaceChildren(scalaColori(g.scala, g.titolo)); else tela.replaceChildren(g.nodo);
      }
      const uguale = ris.children.length === lista.length && lista.every((n, i) => ris.children[i] === n); if (!uguale) ris.replaceChildren(...lista);
    }

    // ---------------------------------------------------------------- passaggio tra pagine
    function salva(v, r) {
      try {
        const old = JSON.parse(sessionStorage.getItem(CHIAVE) || "null"), i = { ...((old && old.ingressi) || {}) };
        for (const [k, x] of Object.entries(v)) if (!/^(Acq|Ces)[123]$|^(Modello|CostoVendita|GasSpread|OriginePrezzo\w+)$/.test(k) && x !== null && !(campi.get(k) && campi.get(k).proprio)) i[k] = x;
        if (campi.has("Acq1")) i.PrezzoAcqF = [v.Acq1, v.Acq2, v.Acq3]; if (campi.has("Ces1")) i.PrezzoCesF = [v.Ces1, v.Ces2, v.Ces3]; if (campi.has("PGcald")) i.PGchp = v.PGcald;
        if (campi.has("Modello")) { i.ModelloScelto = st.v.Modello || i.ModelloScelto || null; if (v.Mod) i.Mod = v.Mod; else delete i.Mod; }
        if (celleConsumi) { i.ElMis = st.serie.ElMis ? st.serie.ElMis.map((x) => (x === null ? null : Math.round(x * 1000) / 1000)) : null; i.GasGiorno = st.serie.GasGiorno; }
        const s = { versione: 1, ingressi: i, comune: st.comune || (old && old.comune) || null, sintesi: { ...((old && old.sintesi) || {}), ...(r.sintesi || {}) }, note: st.note };
        sessionStorage.setItem(CHIAVE, JSON.stringify(s));
      } catch (e) { /* memoria del browser non disponibile: ogni pagina chiede i suoi dati */ }
    }
    function riprendi() {
      const s = sessione(); if (!s) return false;
      const i = daSessione(s, st), lista = [];
      for (const [id, x] of Object.entries(i.v)) if (x !== null && x !== undefined && (campi.has(id) || ["Mod", ...(celleConsumi ? ["GasFattM", "ElFattMF", "FrigoMese"] : [])].includes(id))) { st.v[id] = x; if (campi.has(id)) lista.push(id); }
      if (celleConsumi) { st.serie.ElMis = i.ElMis; st.serie.GasGiorno = i.GasGiorno; if (s.note && s.note.consumi) st.note.consumi = s.note.consumi; }
      if (s.comune && campi.has("Comune")) st.comune = s.comune;
      return lista.length > 0;
    }

    // ---------------------------------------------------------------- avvio
    let passo = 0;
    for (const g of def.gruppi) {
      const s = h("section", "cog-gruppo"), t = h("h2"); if (g.id) s.id = g.id; t.append(h("span", "n", String(++passo)), ` ${g.titolo}`); s.appendChild(t); if (g.aiuto) s.append(h("p", "aiuto", g.aiuto));
      let griglia = null;
      for (const c of g.campi) {
        if (typeof c === "string" || c.blocco) { griglia = null; s.appendChild(c === "consumi" ? consumi(!!g.freddo) : c === "gme" ? pannelloGme(g.gme) : c.blocco(pag)); continue; }
        if (!griglia) { griglia = h("div", "cog-griglia"); s.appendChild(griglia); }
        griglia.appendChild(rigaCampo(c)); if (c.tipo === "modello") s.appendChild(nota);
      }
      box.appendChild(s);
    }
    scaricatore($("cog-scarica"), { file: def.file, serve: () => !!st.risultato, documento: (img) => documento(def, pag, campi, val, img), ore: def.ore ? () => def.ore(pag) : null });
    if (COL) COL.registra({
      chiavi: [], principali: [],
      pronto: () => st.pronto,
      // consumi, misure, file e prezzi ricavati dai file restano fuori
      leggi: () => { if (!st.pronto) return null; const o = {}; for (const [id, c] of campi) if (c.tipo !== "comune" && !c.privato) { const x = st.v[id], file = c.da && val(c.da === "el" ? "OriginePrezzoImm" : "OriginePrezzoGas") === DA_FILE; o[id] = x === undefined || file || x === predefinito(c) ? null : typeof x === "number" ? +x.toFixed(8) : x; } if (campi.has("Comune")) o.comune = st.comune ? st.comune.istat : null; return o; },
      applica: async (p) => {
        let n = 0; const m = p.get("Modello");
        if (m && campi.has("Modello")) scegliModello(m);
        for (const [id, c] of campi) if (p.has(id) && id !== "Modello" && !c.privato) { const t = p.get(id), x = c.tipo === "scelta" || c.tipo === "casella" ? (c.numero ? +t : t) : Number(t); if (typeof x === "number" ? fin(x) && (c.min === undefined || x >= c.min) && (c.max === undefined || x <= c.max) : c.tipo === "casella" ? /^(Sì|No)$/.test(x) : (typeof c.voci === "function" ? c.voci(st) : c.voci).includes(x)) { st.v[id] = x; n++; } }
        if (p.get("comune") && campi.has("Comune")) { const x = await window.EUGENIO_SCELTA_COMUNE.trova(p.get("comune")).catch(() => null); if (x) { st.comune = x; const c = campi.get("Comune"); if (c.su) c.su(pag, x); } }
        if (n) { mostraTutti(); mostraConsumi(); aggiorna(); }
      } });
    const mc = mostraTutti; mostraTutti = () => { mc(); mostraConsumi(); visibili(); }; pag.mostra = () => mostraTutti();
    dati().then((d) => {
      Object.assign(st, d);
      const ripreso = riprendi();
      for (const n of nodi.values()) if (n.riempi) n.riempi();
      if (ripreso) { const b = $("cog-ripreso"), x = h("button", "bottone secondario piccolo", "Ricomincia da zero"); x.type = "button"; x.addEventListener("click", () => { try { sessionStorage.removeItem(CHIAVE); } catch (e) { /* niente */ } location.href = location.pathname; }); b.replaceChildren(h("div")); b.firstChild.append("I dati già scritti nelle altre pagine della cogenerazione sono stati ripresi qui. ", x); b.hidden = false; }
      if (def.avvio) def.avvio(pag);
      st.pronto = true; mostraTutti(); calcola();
    }, (e) => { const m = $("cog-manca"); m.hidden = false; m.replaceChildren(h("div", null, `La pagina non si è caricata: ${e.message}. Ricaricala tra poco.`)); });
    return pag;
  }

  // ================================================================== sessione
  function sessione() { try { const s = JSON.parse(sessionStorage.getItem(CHIAVE) || "null"); return s && s.versione === 1 && s.ingressi ? s : null; } catch (e) { return null; } }
  // dagli ingressi salvati (nomi del catalogo) ai campi di queste pagine
  function daSessione(s, d) {
    const i = s.ingressi, uno = (x) => (Array.isArray(x) && Array.isArray(x[0]) ? x[0] : x), col = (x) => (x ? x.map((y) => (Array.isArray(y) ? y[0] : y)) : null), v = {}, sc = fin(i.Scala) ? i.Scala : 1;
    for (const [k, x] of Object.entries(i)) if (typeof x === "number" || typeof x === "string") v[k] = x;
    const m = d.modelli && d.modelli.modelli.find((x) => x.nome === i.ModelloScelto), g = ((d.cat && d.cat.tabelle.find((t) => t.id === "modelli")) || {}).righe_predefinite || [], r = g.find((x) => x[0] === i.ModelloScelto);
    const M = i.Mod || (m ? { kWe: m.kWe, el: [m.el50, m.el75, m.el100], th: [m.th50, m.th75, m.th100], xmin: m.min, orerev: m.orerev || 0 } : r ? { kWe: r[1], el: r.slice(2, 5), th: r.slice(5, 8), xmin: r[8], orerev: r[11] } : null);
    if (!fin(i.kWe) && M) { Object.assign(v, { kWe: M.kWe * sc, etaE: M.el[2], etaT: M.th[2], xmin: M.xmin }); v.Mod = { kWe: M.kWe * sc, el: M.el, th: M.th, xmin: M.xmin, orerev: M.orerev }; } else if (M) v.Mod = M;
    if (m && sc === 1) v.Modello = m.nome;
    const a = uno(i.PrezzoAcqF), c = uno(i.PrezzoCesF); if (a) a.forEach((x, k) => { v[`Acq${k + 1}`] = x; }); if (c) c.forEach((x, k) => { v[`Ces${k + 1}`] = x; });
    delete v.OriginePrezzoImm; delete v.OriginePrezzoGas; delete v.CostoVendita; delete v.GasSpread;         // i file si ricaricano qui, se servono
    return { v: { ...v, GasFattM: col(i.GasFattM), ElFattMF: i.ElFattMF || null, FrigoMese: col(i.FrigoMese) }, ElMis: i.ElMis || null, GasGiorno: col(i.GasGiorno) };
  }

  // ================================================================== pezzi
  function cifra([v, u, t, s]) { const c = h("div", "cifra"), b = h("b", null, typeof v === "string" ? v : fmt(v)); if (u) b.appendChild(h("small", null, ` ${u}`)); c.append(b, h("span", null, t)); if (s) c.append(h("small", null, s)); return c; }
  function tabella(colonne, dati2, titolo, piede = null) {
    const t = window.EUGENIO_TABELLA_ORDINABILE.crea({ colonne: colonne.map(([chiave, tit, dec]) => (dec === undefined ? { chiave, titolo: tit } : { chiave, titolo: tit, tipo: "numero", formato: (v, r) => fmt(v, r && r.decimali !== undefined ? r.decimali : dec) })), righe: dati2, didascalia: titolo, didascaliaNascosta: true, classe: "mensili" });
    if (piede) { const r = t.elemento.createTFoot().insertRow(); piede.forEach((x, i) => r.appendChild(h(i ? "td" : "th", i ? "num" : null, x))); }
    const b = h("div", "tabella-scorre"); b.dataset.titolo = titolo; b.appendChild(t.elemento); return b;
  }
  // tabella a colori: verde sopra zero, rosso sotto; il numero c'è sempre, il colore è in più. { angolo, colonne, righe, valori, dec, unita, segna: (i, j) => bool }
  function scalaColori({ angolo = "", colonne, righe, valori, dec = 0, unita = "", segna = null }, titolo) {
    const max = Math.max(1e-9, ...valori.flat().filter(fin).map(Math.abs)), t = h("table", "cog-colori"), r1 = t.createTHead().insertRow(), b = t.createTBody(), s = h("div", "tabella-scorre"); s.dataset.titolo = titolo; t.appendChild(h("caption", null, unita));
    r1.append(h("th", null, angolo), ...colonne.map((c) => h("th", null, c)));
    righe.forEach((r, i) => { const tr = b.insertRow(), th = h("th", null, r); th.scope = "row"; tr.appendChild(th); valori[i].forEach((x, j) => { const c = tr.insertCell(); c.textContent = fmt(x, dec); if (fin(x) && x !== null) c.style.setProperty("background", `color-mix(in srgb, var(--${x >= 0 ? "successo" : "errore"}) ${Math.round(8 + 40 * Math.abs(x) / max)}%, var(--foglio))`); if (segna && segna(i, j)) c.className = "cog-segnata"; }); });
    s.appendChild(t); return s;
  }

  // ================================================================== download, tutti preparati nel browser
  const cellaCsv = (v) => { const s = v === null || v === undefined ? "" : typeof v === "number" ? String(+v.toFixed(6)).replace(".", ",") : String(v); return /[;"\n]/.test(s) || /^[=+@]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s; };
  function csv(doc) {
    const r = [`${window.EUGENIO_DOCUMENTI.CITA} (CC BY 4.0), calcolato il ${new Date().toLocaleDateString("it-IT")}`];
    for (const s of doc.sezioni) for (const b of s.blocchi) { if (b.tipo === "avvertenza" || b.tipo === "paragrafo") r.push(cellaCsv(b.testo)); if (b.tipo === "chiave_valore") r.push("", s.titolo, "Voce;Valore;Unità", ...b.voci.map((v) => [v.nome, v.valore, v.unita].map(cellaCsv).join(";"))); if (b.tipo === "tabella") r.push("", cellaCsv(s.titolo), b.intestazioni.map(cellaCsv).join(";"), ...b.righe.map((x) => x.map(cellaCsv).join(";"))); if (b.tipo === "elenco") r.push("", s.titolo, ...b.voci.map(cellaCsv)); }
    r.push("", "Fonti", ...doc.fonti.map((f) => cellaCsv(`${f.testo}${f.url ? ` – ${f.url}` : ""}`)));
    return new Blob(["\ufeff" + r.join("\r\n")], { type: "text/csv;charset=utf-8" });
  }
  async function documento(def, pag, campi, val, img) {
    const r = pag.risultato, num = (x) => { if (typeof x === "number") return x; const y = numero(x); return fin(y) ? y : x; }, v = pag.valori(), note = [...new Set(Object.values(pag.note).filter(Boolean))];
    const sez = [{ titolo: "Sintesi", blocchi: [...note.map((t) => ({ tipo: "avvertenza", testo: t })), { tipo: "paragrafo", testo: r.frase || "" }, { tipo: "avvertenza", testo: "Pagina sperimentale: stima da non usare al posto di un progetto, di un preventivo o di una pratica." }, { tipo: "chiave_valore", voci: r.cifre.map(([x, u, t]) => ({ nome: t, valore: num(x), unita: u || "" })) }] }];
    if (img) { const im = []; for (const b of r.blocchi) if (b.grafico) { const x = await G.immagine(b.grafico, b.titolo, "jpeg", { larghezza: 900, altezza: b.grafico.tipo === "tornado" ? 60 + 34 * b.grafico.voci.length : 330, scala: 1.5, fonte: false }); im.push({ tipo: "immagine", didascalia: b.titolo, jpeg: { byte: new Uint8Array(await x.arrayBuffer()), larghezza: x.larghezza, altezza: x.altezza } }); if (b.testo) im.push({ tipo: "paragrafo", testo: b.testo }); } if (im.length) sez.push({ titolo: "Grafici", blocchi: im }); }
    for (const b of r.blocchi) {
      const t = b.tabella ? { intestazioni: b.tabella.colonne.map((c) => c[1]), decimali: b.tabella.colonne.map((c) => (c[2] === undefined ? undefined : Math.max(c[2], ...b.tabella.righe.map((x) => x.decimali || 0)))), righe: b.tabella.righe.map((x) => b.tabella.colonne.map(([k]) => (x[k] === undefined || (typeof x[k] === "number" && !fin(x[k])) ? null : x[k]))) } : b.scala ? { intestazioni: [b.scala.angolo || "", ...b.scala.colonne], decimali: [null, ...b.scala.colonne.map(() => b.scala.dec || 0)], righe: b.scala.righe.map((x, i) => [x, ...b.scala.valori[i]]) } : null;
      if (t) sez.push({ titolo: b.titolo, blocchi: [...(b.scala && b.scala.unita ? [{ tipo: "paragrafo", testo: b.scala.unita }] : []), { tipo: "tabella", ...t }] });
    }
    const voci = [...campi].filter(([id, c]) => v[id] !== null && v[id] !== undefined && (!c.se || c.se(v)) && c.tipo !== "comune").map(([id, c]) => ({ nome: c.nome, valore: c.tipo === "perc" ? Math.round(v[id] * 1e6) / 1e4 : c.nomi && c.nomi[v[id]] ? c.nomi[v[id]] : /^Anno/.test(id) ? String(v[id]) : v[id], unita: c.unita || "" }));
    if (pag.comune && campi.has("Comune")) voci.push({ nome: "Comune", valore: pag.comune.nome, unita: "" });
    sez.push({ titolo: "Dati usati", blocchi: [{ tipo: "chiave_valore", voci }, ...(pag.gme.el || pag.gme.gas ? [{ tipo: "paragrafo", testo: "I prezzi medi vengono da file di mercato scaricati e caricati da chi ha fatto il calcolo: restano soggetti alle condizioni di chi li pubblica e non sono coperti dalla licenza di questo documento." }] : [])] });
    const uno = (x) => (Array.isArray(x) ? x[0] : x === undefined ? null : x), S = pag.v;
    if (S.GasFattM && S.ElFattMF && campi.has("CatTermico")) sez.push({ titolo: "Consumi del mese", blocchi: [...(pag.serie.ElMis ? [{ tipo: "paragrafo", testo: "Per l'elettricità il calcolo usa la curva oraria caricata: qui ci sono i totali del mese." }] : []), { tipo: "tabella", intestazioni: ["Mese", "Gas (Sm³)", "F1 (kWh)", "F2 (kWh)", "F3 (kWh)", ...(S.FrigoMese ? ["Freddo (kWh)"] : [])], decimali: [null, 0, 0, 0, 0, 0], righe: MESI.map((m, i) => [m, uno(S.GasFattM[i]), ...S.ElFattMF[i], ...(S.FrigoMese ? [uno(S.FrigoMese[i])] : [])]) }] });
    if (def.dati) sez.push(...def.dati(pag));
    if (r.avvisi && r.avvisi.length) sez.push({ titolo: "Avvisi", blocchi: [{ tipo: "elenco", voci: r.avvisi.map((x) => `${x.titolo ? `${x.titolo}: ` : ""}${x.testo}`) }] });
    return { titolo: def.titolo, sottotitolo: "Cogenerazione", sezioni: sez, fonti: def.fonti };
  }
  const TIPI = { csv: ["CSV"], xlsx: ["Excel", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"], ods: ["ODS", "application/vnd.oasis.opendocument.spreadsheet"], pdf: ["PDF", "application/pdf"], ore: ["CSV delle ore"] };
  function scaricatore(box, { file, serve, documento: doc, ore = null }) {
    const d = h("div", "scarica"), msg = h("div", "messaggio"), dire = messaggioDi(msg); msg.id = "cog-messaggio-dati"; msg.setAttribute("role", "status"); msg.setAttribute("aria-live", "polite"); d.appendChild(h("span", "scarica-titolo", "Scarica i risultati:"));
    for (const [k, [nome, mime]] of Object.entries(TIPI)) {
      if (k === "ore" && !ore) continue;
      const b = h("button", "bottone secondario", nome); b.type = "button"; b.dataset.formato = k;
      b.addEventListener("click", async () => {
        if (!serve()) return dire("Completa prima i dati: non c'è ancora un risultato.", true);
        b.disabled = true; dire(`Preparo il file ${nome}…`);
        try { const n = `${file}${k === "ore" ? "_ore.csv" : `.${k}`}`, blob = k === "ore" ? new Blob([`\ufeff# ${window.EUGENIO_DOCUMENTI.CITA} (CC BY 4.0). Ora civile italiana d'inizio\r\n` + ore().map((r) => r.map(cellaCsv).join(";")).join("\r\n")], { type: "text/csv;charset=utf-8" }) : k === "csv" ? csv(await doc(false)) : new Blob([window.EUGENIO_DOCUMENTI[k](await window.EUGENIO_XLSX.fflate(), await doc(k === "pdf"))], { type: mime });
          G.salva(blob, n); dire(`Download avviato: ${n}.`); } catch (e) { console.error(e); dire(`File non preparato: ${e.message}.`, true); } finally { b.disabled = false; }
      }); d.appendChild(b);
    }
    box.append(d, h("p", "aiuto", "I file si preparano nel tuo browser: i dati che hai scritto non arrivano al nostro server."), msg);
  }

  // chiede al server solo il meteo di un comune (nella richiesta c'è il codice del comune e basta)
  async function meteo(indirizzo) { let r; try { r = await fetch(indirizzo); } catch (e) { throw new Error("il server non risponde"); } const d = await r.json().catch(() => ({})); if (!r.ok) throw new Error(typeof d.detail === "string" ? d.detail : `il server non risponde (${r.status})`); return d; }
  // elenco di ciò che manca tra i campi comuni
  const serve = (v, elencoCampi) => elencoCampi.filter(([id]) => v[id] === null || v[id] === undefined || v[id] === "").map(([id, t]) => [t, id]);
  const NOMI = { kWe: "potenza elettrica", etaE: "rendimento elettrico", etaT: "rendimento termico", ManutOverride: "manutenzione", Acq1: "prezzo F1", Acq2: "prezzo F2", Acq3: "prezzo F3", PGcald: "prezzo del gas" };
  const base = (v, ids) => serve(v, ids.map((k) => [k, NOMI[k]])).map(([t, id]) => (id === "PGcald" && v.OriginePrezzoGas === DA_FILE ? ["file dei prezzi del gas", "cog-gme-gas-esempio"] : [t, id]))
    .concat(v.OriginePrezzoImm === DA_FILE && !fin(v.Ces1) ? [["file dei prezzi dell'elettricità", "cog-gme-el-esempio"]] : v.OriginePrezzoImm === DA_FILE && v.Ces1 === null ? [["zona o file dei prezzi dell'elettricità", "cog-gme-el-esempio"]] : [])
    .concat(fin(v.etaE) && fin(v.etaT) && v.etaE !== null && v.etaT !== null && v.etaE + v.etaT > 1.05 ? [["rendimenti: insieme superano il 105 %", "etaT"]] : []);
  const consumiPieni = (v) => { const g = v.GasFattM, e = v.ElFattMF; const out = []; if (!g || g.filter((x) => fin(Array.isArray(x) ? x[0] : x) && x !== null).length < 12) out.push(["gas dei 12 mesi", "consumi"]); if (!e || e.flat().filter((x) => fin(x) && x !== null).length < 36) out.push(["elettricità dei 12 mesi per fascia", "consumi"]); return out; };
  // valori della pagina → ingressi del motore
  function ingressi(pag, v, x = {}) {
    const q = { ...v, ...x, PrezzoAcqF: [v.Acq1, v.Acq2, v.Acq3], PrezzoCesF: [v.Ces1, v.Ces2, v.Ces3], PGchp: v.PGcald }; for (const k of Object.keys(q)) if (/^(Acq|Ces)[123]$|^(Modello|CostoVendita|GasSpread|Comune)$/.test(k)) delete q[k];
    q.CatElettrico = q.CatFrigo = q.CatTermico;
    return K.ingressi(pag.cat, q, { ElMis: pag.serie.ElMis, GasGiorno: pag.serie.GasGiorno, ...(pag.serie.GG ? { GG: pag.serie.GG } : {}) });
  }
  // temperature del comune nell'anno dei consumi: gradi giorno di ogni giorno e 8.784 ore civili. Al server va solo il codice del comune
  async function clima(pag, c) {
    pag.serie.GG = null; pag.serie.T = null; pag.note.meteo = null; if (!c) return;
    const anno = pag.val("Anno"), dire = (t) => { pag.meteoTesto = t; const n = $("cog-meteo"); if (n) n.textContent = t; };
    if (!fin(anno) || anno === null) { dire("Scrivi prima l'anno dei consumi."); return; }
    dire("Leggo le temperature…");
    try {
      const d = await meteo(`/api/edifici/clima-orario/${c.istat}?anno=${anno}`); if (d.anno !== anno) throw new Error(`per ${c.nome} il ${anno} non c'è (c'è il ${d.anno})`);
      const cal = CHP.calendario(anno), T = new Array(8784).fill(null), m = window.EUGENIO_GME.cambio(anno, 3), o = window.EUGENIO_GME.cambio(anno, 10), t0 = Date.parse(/Z|[+-]\d\d:\d\d$/.test(d.inizio) ? d.inizio : `${d.inizio}Z`), z = Date.UTC(anno, 0, 1);
      d.t.forEach((x, i) => { const u = (t0 - z) / 36e5 + i, leg = u >= m * 24 + 1 && u < o * 24 + 1 ? 2 : 1, k = u + leg; if (k >= 0 && k < 8784 && cal.valido[k] && x !== null) T[k] = x; });
      for (let k = 0; k < 8784; k++) if (T[k] === null && cal.valido[k]) T[k] = k ? T[k - 1] : d.t[0];
      const GG = new Array(366).fill(0); for (let g = 0; g < 366; g++) if (cal.validoG[g]) { let s = 0; for (let x = 0; x < 24; x++) s += T[g * 24 + x]; GG[g] = Math.max(0, 20 - s / 24); }
      pag.serie.GG = GG; pag.serie.T = T; dire(`Temperature del ${anno} a ${c.nome}: il gas di ogni mese si divide nei giorni secondo il freddo. ${d.fonte || ""}`);
    } catch (e) { dire(`Temperature non disponibili: ${e.message}. Il calcolo va avanti senza.`); }
    pag.ricalcola();
  }
  const rigaMeteo = () => { const p = h("p", "aiuto"); p.id = "cog-meteo"; p.setAttribute("role", "status"); return p; };
  // gruppi del modulo comuni a «Cogeneratore sull'edificio», «Confronto» e «Rischio prezzo»
  const nomi = (cat, id) => { const t = elenco(cat, id); return t.id === "categorie" ? t.colonne[0].predefinito.map((x) => x[0]).filter((x) => !/^pers /.test(x)) : t.righe; };
  const G_MACCHINA = { titolo: "Il cogeneratore", campi: [...CAMPI.macchina, { id: "xmin", nome: "Carico minimo", unita: "%", tipo: "perc", pre: 0.5, min: 0, max: 1, aiuto: "Sotto questo carico si spegne." }, CAMPI.manutenzione] };
  const gEdificio = (freddo = false) => ({ titolo: "L'edificio", freddo, campi: ["consumi", { id: "Anno", nome: "Anno dei consumi", min: 2000, max: 2100, aiuto: "Dà feste, fasce e giorni della settimana." },
    { id: "CatTermico", nome: "Tipo di edificio", tipo: "scelta", voci: (st) => (st.cat ? nomi(st.cat, "categorie") : []), aiuto: "Divide i consumi nelle ore del giorno, se manca la curva." }, CAMPI.caldaie,
    { id: "Comune", nome: "Comune (facoltativo)", tipo: "comune", su: (pag, c) => clima(pag, c), aiuto: "Serve per le temperature: al server va solo il nome del comune." },
    { id: "CHPesistente", nome: "L'edificio ha già un cogeneratore", tipo: "casella", pre: "No" }, { blocco: rigaMeteo }] });
  const gPrezzi = { titolo: "I prezzi", aiuto: "Senza accise e IVA: le aggiunge il calcolo. Per l'elettricità comprata scrivi tutto ciò che risparmi con un kWh in meno: energia, perdite, dispacciamento, trasporto e oneri.", campi: [CAMPI.soggetto, ...CAMPI.acquisto, ...CAMPI.gas, ...CAMPI.immissione, "gme"] };
  const gRegolazione = (assorbitore = true) => ({ titolo: "La regolazione", campi: [{ id: "RegimeScelto", nome: "Regime di funzionamento", tipo: "scelta", voci: (st) => (st.cat ? nomi(st.cat, "regimi") : []) },
    { id: "LimImmissione", nome: "Limite all'elettricità immessa", unita: "kW", min: 0, max: 100000, aiuto: "Vuoto: nessun limite." }, { id: "CapAcc", nome: "Accumulo di calore", unita: "kWh", pre: 0, min: 0, max: 1e6, aiuto: "0 = nessun accumulo. kWh = 1,163 × m³ × salto in gradi." },
    { id: "SegueAccumulo", nome: "Il cogeneratore riempie l'accumulo", tipo: "casella", pre: "Sì", se: (v) => v.CapAcc > 0 },
    ...(assorbitore ? [{ id: "PotAss", nome: "Assorbitore", unita: "kW frigoriferi", pre: 0, min: 0, max: 1e5, aiuto: "0 = nessun assorbitore. Usa il calore che avanza." }, { id: "COPass", nome: "COP dell'assorbitore", min: 0.3, max: 1.5, se: (v) => v.PotAss > 0 }, { id: "EERfrigo", nome: "EER del frigorifero di oggi", min: 1, max: 10, se: (v) => v.PotAss > 0 }] : [])] });
  const gPrudenza = { titolo: "Correzioni prudenti (facoltative)", aiuto: "Partono spente. Accendile per vedere un risultato più cauto.", campi: K.PRUDENZA.map((c) => ({ id: c.id, nome: c.nome, tipo: "casella", pre: "No" })) };
  const esistente = (v) => (v.CHPesistente === "Sì" ? [{ livello: "giallo", titolo: "C'è già un cogeneratore", testo: "La curva e le bollette dicono solo ciò che l'edificio compra dalla rete: il consumo vero può essere più alto e qui si lascia com'è." }] : []);
  // confronto a carico della stessa catena di avvisi: solo i gialli, i rossi e le informazioni utili
  const avvisiDi = (a) => a.filter((x) => x.livello !== "verde").map((x) => ({ livello: x.livello, titolo: x.titolo, testo: x.testo }));

  const FONTI = {
    norme: { testo: "D.Lgs. 20/2007, DM 4 agosto 2011, DM 5 settembre 2011: cogenerazione ad alto rendimento e certificati bianchi", url: "https://www.gazzettaufficiale.it/eli/id/2011/09/19/11A12046/sg" },
    ue: { testo: "Regolamento delegato (UE) 2015/2402: rendimenti di riferimento", url: "https://eur-lex.europa.eu/legal-content/IT/TXT/?uri=CELEX:32015R2402" },
    accise: { testo: "D.Lgs. 504/1995 (testo unico accise); DPR 633/1972 (IVA)", url: "https://www.normattiva.it/uri-res/N2Ls?urn:nir:stato:decreto.legislativo:1995-10-26;504" },
    ispra: { testo: "ISPRA, Rapporto 430/2026: fattori di emissione del gas naturale e della produzione termoelettrica (CC BY 4.0)", url: "https://www.isprambiente.gov.it/it/pubblicazioni/rapporti/settore-elettrico-emissioni-di-co2-e-altri-impatti-edizione-2026" },
    meteo: { testo: "Weather data by Open-Meteo.com (CC BY 4.0): ERA5 e ICON, elaborati da EuGEnio", url: "https://open-meteo.com/" },
  };
  window.EUGENIO_COG_PAGINA = { crea, clima, G_MACCHINA, gEdificio, gPrezzi, gRegolazione, gPrudenza, esistente, avvisiDi, rigaMeteo, nomi, CAMPI, FONTI, elenco, serve, base, consumiPieni, ingressi, tabella, cifra, scaricatore, meteo, sessione, daSessione, dati, numero, scritto, del, fmt, h, MESI, BREVI, DA_FILE, A_MANO, V };
})();
