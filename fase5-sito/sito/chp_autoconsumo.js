"use strict";
// Cogenerazione › «Calcolo CHP in autoconsumo» (chp-autoconsumo.html, 30/12/2026).
//  1. Luogo e consumi  comune (scelta_comune.js), curva elettrica e gas (chp_consumi.js, curve_locali.js), bollette, prezzi scaricati dall'utente (gme_utente.js)
//  2. Valori           tabella generata da dati/chp/campi.json, la stessa del foglio «Dati»; modelli da dati/chp/modelli.json; listini (chp_listini.js)
//  3. Risultati        chp_worker.js (EUGENIO_CHP.analizza, taglie, modelli); grafici di fv_grafici.js
//  4. Sintesi          giudizio, Excel con le formule (xlsx_compila.js), scheda PDF (documenti_locali.js) e Word (chp_word.js), dati, immagini
// RISERVATEZZA: al server va solo il codice del comune (gradi giorno). Consumi, curve, bollette e prezzi caricati restano nel browser e fuori dal
// collegamento (NON_NEL_COLLEGAMENTO). Lo controlla tests/test_chp_autoconsumo_browser.py.
(function () {
  const $ = (id) => document.getElementById(id);
  const V = ((document.currentScript && document.currentScript.src.match(/\?v=\w+/)) || [""])[0], QUI = document.currentScript ? document.currentScript.src.replace(/[^/]*$/, "") : "";
  const E = window.EUGENIO, M = window.EUGENIO_CHP, K = window.EUGENIO_CHP_CONSUMI, C = window.EUGENIO_CURVE, B = window.EUGENIO_GME, G = window.EUGENIO_FV_GRAFICI, COL = window.EUGENIO_COLLEGAMENTO;
  const PROVA = new URLSearchParams(location.search).get("prova") === "1";
  const MESI = ["gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"];
  const MESI_LUNGHI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre"], FASCE = ["F1", "F2", "F3"];
  const fin = (x) => typeof x === "number" && Number.isFinite(x);
  const fmt = (v, d = 0) => (!fin(v) ? "–" : window.EUGENIO_NUMERI.formato(v, d).replace(/^-(?=[0,.]*$)/, "").replace(/^-/, "−"));
  const pct = (v, d = 1) => (fin(v) ? `${fmt(100 * v, d)} %` : "–"), euro = (v) => (fin(v) ? `${fmt(v)} €` : "–");
  const h = (tag, cls, t) => { const e = document.createElement(tag); if (cls) e.className = cls; if (t !== undefined && t !== null) e.textContent = t; return e; };
  const bottone = (testo, fai, cls = "bottone secondario piccolo") => { const b = h("button", cls, testo); b.type = "button"; if (fai) b.addEventListener("click", fai); return b; };
  const messaggio = (id, t, errore = false) => { const m = $(id); m.textContent = t; m.classList.toggle("errore", errore); };
  const due = (n) => String(n).padStart(2, "0"), dataIt = (s) => (s ? s.split("-").reverse().join("/") : "");

  // consumi e scelte personali: mai nel collegamento
  const NON_NEL_COLLEGAMENTO = new Set(["NomeProgetto", "Comune", "GasFattM", "ElFattMF", "FrigoMese", "OriginePrezzoImm", "OriginePrezzoGas", "FiltroMarca", "FiltroTec", "FiltroKWmin", "FiltroKWmax", "FiltroCerca"]);
  const NEL_WIDGET = new Set(["FiltroMarca", "FiltroTec", "FiltroKWmin", "FiltroKWmax", "FiltroCerca"]);      // stanno nella scelta del modello
  const DEI_LISTINI = new Set(["PrezzoAcqF", "PGcald", "PGchp"]);
  const st = { cat: null, per: new Map(), valori: {}, origini: {}, errori: new Map(), modelli: {}, fonti: {}, comune: null, istat: null, clima: null, gradi: null, el: null, gas: null, gme: {}, gmeFile: {},
    ris: null, taglie: null, conf: null, erroreCalcolo: null, calcolo: 0, atteso: false, percorsi: new Map(), pronto: false, stagione: "inverno", costiStimati: null };
  const viste = new Map();                                  // id del campo → [{ mostra }]
  const righe = new Map();                                  // id del campo → riga della tabella dei valori

  // ================================================================== valori
  const uguali = (a, b) => a === b || JSON.stringify(a) === JSON.stringify(b);
  const pieno = (v) => (Array.isArray(v) ? v.some(pieno) : v !== null && v !== undefined && v !== "");
  const anno = () => st.valori.Anno || (st.el && st.el.anno) || (st.gas && st.gas.anno) || (st.gme.el && st.gme.el.anno) || null;
  // valore quando l'utente non tocca niente: dal catalogo, dal comune o dai file
  function base(c) {
    if (c.id === "Anno") return (st.el && st.el.anno) || (st.gas && st.gas.anno) || (st.gme.el && st.gme.el.anno) || c.predefinito;
    if (c.id === "FestaExtra") { return M.festaDal2026(anno()) || c.predefinito; }          // San Francesco, festa nazionale dal 2026
    if (c.id === "IVAdet") return M.ivaDetraibile(valore("TipoSoggetto"));
    if (c.id === "Comune") return st.comune ? st.comune.nome : c.predefinito;
    if (c.id === "Regione") return st.comune ? st.comune.nomeRegione : c.predefinito;
    if (c.id === "ZonaDPR412" && st.clima) return st.clima.zona;
    if (c.id === "ZonaClima" && st.comune && st.zoneClima) return Object.keys(st.zoneClima).find((z) => st.zoneClima[z].some((r) => semplice(r).startsWith(semplice(st.comune.nomeRegione).slice(0, 8)))) || c.predefinito;
    if (c.id === "GasFattM" && st.gas) return st.gas.mesi.map((x) => [x]);
    if (c.id === "ElFattMF" && st.el) return st.el.mesiFasce.map((r) => r.map((x) => Math.round(x)));
    if (c.id === "OriginePrezzoImm" && st.gme.el && st.gme.el.serie) return c.elenco.find((x) => /^medie/.test(x)) || c.predefinito;
    if (c.id === "OriginePrezzoGas" && st.gme.gas && st.gme.gas.serie) return c.elenco.find((x) => /^medie/.test(x)) || c.predefinito;
    return c.predefinito;
  }
  const semplice = (t) => String(t || "").normalize("NFD").replace(/[^a-zA-Z]/g, "").toLowerCase();
  function valore(id) { return id in st.valori ? st.valori[id] : st.per.has(id) ? base(st.per.get(id)) : null; }
  const cambiato = (id) => id in st.valori;
  function imposta(id, v, { origine = null, daCampo = null } = {}) {
    const c = st.per.get(id); if (!c) return;
    st.errori.delete(id); delete st.origini[id];
    if (!pieno(v) || uguali(v, base(c))) delete st.valori[id]; else { st.valori[id] = v; if (origine) st.origini[id] = origine; }
    if (id === "ModelloScelto") nuovoModello();
    if (["InvestOverride", "ManutOverride", "MetodoInvest"].includes(id) && !(origine && origine.stima)) st.costiStimati = null;
    mostra(id, daCampo);
    // campi che dipendono da questo
    for (const [da, a] of [["TipoSoggetto", ["IVAdet"]], ["Anno", ["FestaExtra"]]]) if (id === da) { a.forEach((x) => mostra(x)); if (da === "Anno") caricaGradi(); }
    if (id === "CHPesistente") $("chp-avviso-esistente").hidden = valore(id) !== "Sì";
    segni(); programma(); if (COL) COL.aggiorna();
  }
  const mostra = (id, tranne = null) => (viste.get(id) || []).forEach((v) => { if (v !== tranne) v.mostra(); });
  const mostraTutti = () => viste.forEach((l) => l.forEach((v) => v.mostra()));
  function aggiungiVista(id, v) { if (!viste.has(id)) viste.set(id, []); viste.get(id).push(v); }
  function nuovoModello() {                                 // i costi indicativi valgono per la macchina di prima
    if (st.costiStimati) { for (const id of ["InvestOverride", "ManutOverride", "MetodoInvest"]) delete st.valori[id]; st.costiStimati = null; }
    for (const id of ["InvestOverride", "ManutOverride", "MetodoInvest"]) mostra(id);
  }
  const DB = () => { const t = st.cat.tabelle.find((x) => x.id === "modelli"); if (!st.db) st.db = { ...Object.fromEntries((t.righe_predefinite || []).map((r) => [r[0], { kWe: r[1], el: r.slice(2, 5), th: r.slice(5, 8), xmin: r[8], eurkwe: r[9], manut: r[10], orerev: r[11], marca: r[12], tecnologia: r[13], generico: true, nota: r[14] }])), ...st.modelli }; return st.db; };
  const modello = () => (st.cat ? DB()[valore("ModelloScelto")] || null : null);

  // «1.500» vale 1500 solo dove i numeri possono essere grandi
  function numero(t, max = Infinity) {
    t = String(t).trim().replace(/[\s\u00a0%€]/g, "").replace(/−/g, "-");
    if (t.includes(",")) t = t.replace(/\./g, "").replace(",", ".");
    else if (/^-?[1-9]\d{0,2}(\.\d{3})+$/.test(t) && (max === null || max === undefined || max >= 1000)) t = t.replace(/\./g, "");
    return /^[-+]?(\d+\.?\d*|\.\d+)$/.test(t) ? Number(t) : NaN;
  }
  const testoNumero = (v) => (v === null || v === undefined ? "" : typeof v === "number" ? String(+v.toFixed(7)).replace(".", ",") : String(v));
  const scala = (c) => (c.tipo === "percentuale" ? 100 : 1);
  const aTesto = (c, v) => (typeof v === "number" ? testoNumero(v * scala(c)) : testoNumero(v));
  function controlla(c, x) {                               // x nell'unità del catalogo
    if (!fin(x)) return "scrivi un numero";
    if (c.tipo === "intero" && !Number.isInteger(x)) return "scrivi un numero intero";
    if (fin(c.min) && x < c.min) return `almeno ${aTesto(c, c.min)}`;
    if (fin(c.max) && x > c.max) return `al massimo ${aTesto(c, c.max)}`;
    return null;
  }
  const daTesto = (c, t) => { const x = numero(t, fin(c.max) ? c.max * scala(c) : null); return fin(x) ? +(x / scala(c)).toPrecision(12) : NaN; };
  function elenco(c) {
    const e = c.elenco; if (Array.isArray(e)) return e;
    const n = String(e || "").replace("@", ""), tab = (id) => st.cat.tabelle.find((t) => t.id === id);
    if (st.cat.elenchi && st.cat.elenchi[n]) return st.cat.elenchi[n];
    if (n === "ElencoCategorie") return tab("categorie").colonne[0].predefinito.map((r) => r[0]);
    return ({ ElencoRegimi: "regimi", ElencoTensioni: "perd_ue", ElencoCO2: "co2_rete", ZoneClima: "corr_clima" })[n] ? tab({ ElencoRegimi: "regimi", ElencoTensioni: "perd_ue", ElencoCO2: "co2_rete", ZoneClima: "corr_clima" }[n]).righe : [];
  }
  const leggibile = (c, v) => (!pieno(v) ? "vuoto" : Array.isArray(v) ? (c.righe === 1 ? v.flat().map((x) => aTesto(c, x)).join(" / ") : "tabella") : c.tipo === "data" ? dataIt(v) : typeof v === "number" ? (c.tipo === "percentuale" ? `${testoNumero(v * 100)} %` : c.tipo === "intero" && /anno/i.test(c.unita) ? String(v) : window.EUGENIO_NUMERI.formato(v, 5, 0)) : String(v));

  // ================================================================== ciò che manca, serie e calcolo
  const bolletteEl = () => (valore("ElFattMF") || []), completo = (v) => v.length === 12 && v.every((r) => [].concat(r).every(fin));
  // [testo, campo]: senza questi non si calcola niente
  function mancano() {
    const out = [], m = modello(), daBorsa = /^medie/.test(valore("OriginePrezzoGas") || "") && st.gme.gas && st.gme.gas.serie;
    if (!anno()) out.push(["l'anno dei consumi", "Anno"]);
    if (!st.el && !completo(bolletteEl())) out.push(["i consumi elettrici (curva o dodici bollette)", "ElFattMF"]);
    if (!completo(valore("GasFattM") || [])) out.push(["i consumi di gas dei dodici mesi", "GasFattM"]);
    if (!m) out.push(["il modello di cogeneratore", "ModelloScelto"]);
    if (![].concat(...(valore("PrezzoAcqF") || [])).filter(fin).length || !(valore("PrezzoAcqF") || []).flat().every(fin)) out.push(["il prezzo dell'elettricità che compri", "PrezzoAcqF"]);
    if (!daBorsa) for (const [id, t] of [["PGcald", "il prezzo del gas per le caldaie"], ["PGchp", "il prezzo del gas per il cogeneratore"]]) if (!fin(valore(id))) out.push([t, id]);
    if (valore("MetodoInvest") === "importo a mano" ? !fin(valore("InvestOverride")) : m && !(m.eurkwe > 0)) out.push(["il costo dell'impianto", "InvestOverride"]);
    if (m && !(m.manut > 0) && !fin(valore("ManutOverride"))) out.push(["il costo della manutenzione", "ManutOverride"]);
    return out;
  }
  const senzaImmessa = () => !(/^medie/.test(valore("OriginePrezzoImm") || "") && st.gme.el && st.gme.el.serie) && !(valore("PrezzoCesF") || []).flat().some(fin) && !(valore("PrezzoCesMese") || []).flat().some(fin);
  // le serie nell'anno scelto: 8.784 ore e 366 giorni, null dove manca
  function serie() {
    const s = {};
    if (st.el) s.ElMis = st.el.ore;
    if (st.gas && st.gas.giorni) s.GasGiorno = st.gas.giorni;
    if (st.gradi && st.gradi.anno === anno()) s.GradiGiorno = st.gradi.giorni;
    if (st.gme.el && st.gme.el.serie) s.PrezzoZonaleOra = st.gme.el.serie;
    if (st.gme.gas && st.gme.gas.serie) s.PrezzoGasGiorno = st.gme.gas.serie;
    return s;
  }
  // tutti i valori, predefiniti compresi, con ciò che la pagina ricava da comune e file
  function valoriTutti() {
    const v = {}; for (const c of st.per.values()) { const x = valore(c.id); if (pieno(x)) v[c.id] = x; }
    if (st.el) v.ElFattMF = K.completaMesi(st.el.ore, anno(), { festaExtra: v.FestaExtra || null, bollette: st.valori.ElFattMF || null });
    if (valore("MetodoInvest") !== "importo a mano" && modello() && !(modello().eurkwe > 0) && fin(v.InvestOverride)) v.MetodoInvest = "importo a mano";
    if (st.costiStimati) v.CostiStimati = "Sì";
    if (st.gme.el && st.gme.el.serie) v.AnnoPrezzi = st.gme.el.anno;
    return v;
  }
  let lavoratore = null, attesa = 0; const richieste = new Map();
  function manda(d) {
    if (!lavoratore) {
      const avvio = { tipo: "avvio", cat: st.cat, norme: st.norme, modelli: st.modelliJson };
      try { const w = new Worker(`${QUI}chp_worker.js${V}`); w.onmessage = (e) => ricevi(e.data); w.onerror = (e) => { e.preventDefault(); if (!w.vivo) ripiego(avvio, d); }; lavoratore = (x) => w.postMessage(x); lavoratore.w = w; } catch (e) { ripiego(avvio, d); return; }
      lavoratore(avvio);
    }
    lavoratore(d);
  }
  function ripiego(avvio, d) {                               // browser senza worker: gli stessi conti nella pagina, a pezzi
    const s = h("script"); s.src = `${QUI}chp_worker.js${V}`;
    s.onload = () => { lavoratore = window.EUGENIO_CHP_ESECUTORE(ricevi); lavoratore(avvio); lavoratore(d); }; document.head.appendChild(s);
  }
  function programma() { clearTimeout(attesa); attesa = setTimeout(calcola, 150); }
  function calcola() {
    clearTimeout(attesa); if (!st.cat) return;
    const id = ++st.calcolo; st.erroreCalcolo = null;
    if (mancano().length || st.errori.size) {
      st.ris = st.taglie = st.conf = null; st.atteso = false; if (lavoratore) manda({ tipo: "ferma", id }); passaDati(); tutto(); segna(); return;
    }
    st.atteso = true; document.documentElement.dataset.chpStato = "calcolo";
    manda({ tipo: "calcola", id, valori: valoriTutti(), serie: serie() });
  }
  const segna = () => { document.documentElement.dataset.chpStato = st.conf || !st.ris ? "pronto" : "confronti"; };
  function ricevi(d) {
    if (lavoratore && lavoratore.w) lavoratore.w.vivo = true;
    if (d.tipo === "ore") { const f = richieste.get(d.id); richieste.delete(d.id); if (f) f(d.righe); return; }
    if (d.id !== st.calcolo) return;
    if (d.tipo === "errore") { console.error(d.testo, d.mancanti); st.atteso = false; st.ris = null; st.erroreCalcolo = `Il calcolo si è fermato: ${d.testo}`; passaDati(); }
    if (d.tipo === "base") { st.atteso = false; st.ris = d.out; st.usati = d.usati; st.taglie = null; st.conf = null; passaDati(); }
    if (d.tipo === "taglie") st.taglie = d.taglie;
    if (d.tipo === "modelli") st.conf = d.modelli;
    if (d.tipo === "base" || d.tipo === "errore") tutto(); else if (schede.scelta === "risultati") disegnaRisultati();
    segna();
  }
  function tutto() { lato(); segni(); if (schede.scelta === "risultati") disegnaRisultati(); if (schede.scelta === "sintesi") sintesi(); if (schede.scelta === "dati") { graficoConsumi(); mostraMedie(); } }
  // prezzi ricavati dai file scritti come valori: le serie non passano alle altre pagine né, se di un altro anno, al foglio
  function conPrezzi(v, imm = true, gas = true) {
    const u = st.usati || {}, da = (id) => /^medie/.test(v[id] || "");
    if (imm && da("OriginePrezzoImm") && u.PrezzoCesF) { v.PrezzoCesF = [u.PrezzoCesF]; v.OriginePrezzoImm = "a mano"; }
    if (gas && da("OriginePrezzoGas") && fin(u.PGcald)) { v.PGcald = u.PGcald; v.PGchp = u.PGchp; v.OriginePrezzoGas = "a mano"; }
    delete v.AnnoPrezzi; return v;
  }
  // per le altre pagine del gruppo, nella stessa scheda del browser: valori e totali del mese, mai le curve
  function passaDati() {
    try {
      const r = st.ris;
      if (!r) { sessionStorage.removeItem("eugenio-chp"); return; }
      const c = st.comune;
      sessionStorage.setItem("eugenio-chp", JSON.stringify({ versione: 1, ingressi: conPrezzi(valoriTutti()), comune: c ? { istat: c.istat, nome: c.nome, prov: c.prov, regione: c.regione } : null,
        sintesi: Object.fromEntries(["Pel_n", "Pth_n", "OreEq", "TotCaricoEl", "TotCaricoTh", "TotEel", "TotAuto", "TotImm", "TotPrel", "TotPth", "TotUtile", "TotDissip", "TotCaldaie", "TotComb", "TotGasCHP", "GasPre", "GasPost", "EtaGlob", "PES", "SogliaPES", "CAR", "QuotaImm", "RefE", "RefH", "E_CHP", "F_CHP", "RISP", "CB",
          "Risparmio", "InvTot", "VAN", "TIR", "InvSuRisp", "S_el", "S_gas", "S_om", "S_tee", "CO2termo"].map((k) => [k, r[k] === undefined ? null : r[k]])) }));
    } catch (e) { /* memoria del browser non disponibile */ }
  }

  // ================================================================== 1. luogo
  const mappe = window.EUGENIO_SCELTA_COMUNE.mappe(async (regione, ancora) => {
    const r = await fetch(`dati/mappa/${regione}.json`); if (!r.ok) throw new Error(`mappa non disponibile (${r.status})`);
    const m = await r.json(); if (!ancora()) return;
    const svg = E.el("svg", { viewBox: m.viewBox.join(" "), role: "img", "aria-label": "Mappa dei comuni" });
    $("mappa").querySelectorAll("svg").forEach((s) => s.remove()); st.percorsi.clear(); $("mappa").prepend(svg);
    const g = E.el("g", {}, svg);
    for (const c of m.comuni) { const p = E.el("path", { d: c.d, fill: E.fondoComuni(regione) }, g); p.dataset.nome = c.nome; p.dataset.prov = c.prov; p.addEventListener("click", () => scegli({ istat: c.istat })); st.percorsi.set(c.istat, p); }
    if (m.province) { const gp = E.el("g", { class: "province" }, svg); for (const pr of m.province) E.el("path", { d: pr.d }, gp); }
    E.sfondoItalia(svg).catch(() => {}); E.mappaGrande(svg, m.viewBox); evidenzia();
  });
  function evidenzia() { E.togliScelto(st.percorsi); const p = st.istat && st.percorsi.get(st.istat); if (p) { p.classList.add("scelto"); p.parentNode.appendChild(p); } }
  const erroreMappa = (e) => messaggio("chp-messaggio-luogo", `La mappa non si carica: ${e.message}`, true);
  let dpr = null;
  async function scegli(x) {
    if (x.istat === st.istat) return;
    const mio = (st.giro = (st.giro || 0) + 1); st.istat = x.istat;
    const c = await window.EUGENIO_SCELTA_COMUNE.trova(x.istat).catch(() => null) || x; if (mio !== st.giro) return;
    st.comune = c; st.gradi = null; st.clima = null; campo.mostra(c.istat); if (COL) COL.aggiorna();
    mappe.apri(c.regione).then((ok) => { if (ok && mio === st.giro) evidenzia(); }, erroreMappa);
    if (!dpr) dpr = fetch(`dati/dpr412.json${V}`).then((r) => (r.ok ? r.json() : null)).catch(() => null);
    const t = await dpr; if (mio !== st.giro) return;
    const v = t && t.comuni && t.comuni[c.istat]; st.clima = Array.isArray(v) ? { gg: v[0], zona: v[1] } : null;
    for (const id of ["Comune", "Regione", "ZonaDPR412", "ZonaClima"]) mostra(id);
    testoClima(); segni(); programma(); caricaGradi();
  }
  function testoClima() {
    const c = st.comune, p = $("chp-clima"); if (!c) return;
    p.textContent = `${c.nome}${c.prov ? ` (${c.prov})` : ""}${st.clima ? `: zona ${st.clima.zona}, ${fmt(st.clima.gg)} gradi giorno di legge` : ""}${st.gradi ? `; ${fmt(st.gradi.totale)} quelli veri del ${st.gradi.anno}` : ""}.`;
  }
  // gradi giorno di ogni giorno dell'anno dei consumi: servono solo se manca il gas giornaliero
  async function caricaGradi() {
    const a = anno(); if (!st.istat || !a || (st.gradi && st.gradi.anno === a && st.gradi.istat === st.istat)) return;
    const mio = (st.giroGradi = (st.giroGradi || 0) + 1), istat = st.istat; st.gradi = null;
    try {
      const giorni = new Array(366).fill(null); let n = 0, tot = 0;
      if (PROVA) for (let g = 0; g < 365; g++) { giorni[g] = Math.max(0, 7 + 11 * Math.cos(2 * Math.PI * (g - 15) / 365)); n++; tot += giorni[g]; } else {
        const quanti = Math.min(3650, Math.ceil((Date.now() - Date.UTC(a, 0, 1)) / 864e5) + 5), r = await fetch(`/api/meteo/${istat}?modalita=lungo&giorni=${Math.max(1, quanti)}`);
        if (!r.ok) throw new Error(`il server risponde ${r.status}`);
        const s = (await r.json()).storico;
        s.t.forEach((t, i) => { if (+String(t).slice(0, 4) === a && fin(s.gg20[i])) { const g = Math.round((Date.parse(`${String(t).slice(0, 10)}T00:00:00Z`) - Date.UTC(a, 0, 1)) / 864e5); giorni[g] = s.gg20[i]; n++; tot += s.gg20[i]; } });
      }
      if (mio !== st.giroGradi) return;
      if (n < 360) throw new Error(`per il ${a} ci sono solo ${n} giorni`);
      st.gradi = { istat, anno: a, giorni, totale: tot }; messaggio("chp-messaggio-luogo", "");
    } catch (e) { if (mio === st.giroGradi && !(st.gas && st.gas.giorni)) messaggio("chp-messaggio-luogo", `Gradi giorno del ${a} non disponibili (${e.message}): il gas di ogni mese si divide in parti uguali tra i giorni.`, true); }
    if (mio === st.giroGradi) { testoClima(); programma(); mostraSerie(); }
  }

  // ---- file dei consumi
  const testoFile = async (f) => { const b = new Uint8Array(await f.arrayBuffer()); try { return new TextDecoder("utf-8", { fatal: true }).decode(b); } catch (e) { return new TextDecoder("windows-1252").decode(b); } };
  const eFoglio = (f) => /\.(xlsx|ods)$/i.test(f.name);
  function caricatore(box, { id, testo, accetta, leggi, togli, dopo = null, multiplo = false }) {
    const r = h("div", "riga-campi"), l = h("label", "bottone secondario carica-file", testo), f = h("input"), msg = h("div", "messaggio"), esito = h("div"); f.type = "file"; f.hidden = true; f.accept = accetta; f.id = `file-${id}`; f.multiple = multiplo;
    msg.setAttribute("role", "status"); esito.id = `esito-${id}`; msg.id = `messaggio-${id}`; l.appendChild(f); r.appendChild(l); if (dopo) dopo(r); box.append(r, msg, esito);
    const fai = async (file, opz) => {
      msg.textContent = "Leggo il file…"; msg.classList.remove("errore");
      try { await leggi(file, opz); msg.textContent = ""; } catch (e) { console.error(e); msg.textContent = `File non letto: ${e.message}${/[.!?]$/.test(e.message) ? "" : "."}`; msg.classList.add("errore"); togli(); }
      dopoFile();
    };
    f.addEventListener("change", () => { const x = [...f.files]; f.value = ""; if (x.length) fai(multiplo ? x : x[0]); });
    return { fai, esito, via: () => { togli(); msg.textContent = ""; dopoFile(); } };
  }
  function dopoFile() { mostraTutti(); esiti(); caricaGradi(); segni(); programma(); if (COL) COL.aggiorna(); }
  const nomi = (dati) => { const t = h("table", "mensili"); for (const [a, b] of dati) { const k = t.insertRow(), y = h("th", null, a); y.scope = "row"; k.append(y, h("td", null, b)); } const s = h("div", "tabella-scorre"); s.appendChild(t); return s; };
  const note = (l) => { const u = h("ul", "aiuto"); l.forEach((a) => u.appendChild(h("li", null, a))); return u; };
  const scelta = (testo, voci, ora, fai) => { const l = h("label", null, `${testo} `), e = h("select"); voci.forEach(([v, n]) => e.append(new Option(n, v))); e.value = ora === null ? "" : ora; e.addEventListener("change", () => fai(e.value)); l.appendChild(e); return l; };
  let carEl, carGas, carGme;
  async function leggiEl(f, opz = {}) {
    st.fileEl = f; let x;
    if (eFoglio(f)) x = K.da8760(await C.leggi(f, { fflate: await window.EUGENIO_XLSX.fflate(), anno: opz.anno || undefined })); else x = K.leggiElettrico(await testoFile(f), { anno: opz.anno || null, pod: opz.pod || null, unita: opz.unita || null });
    if (x.copertura < 0.5) throw new Error(`il file copre solo il ${fmt(100 * x.copertura)} % dell'anno ${x.anno}`);
    st.el = { ...x, nome: f.name, scelte: opz }; delete st.valori.ElFattMF;
  }
  async function leggiGas(f, opz = {}) {
    st.fileGas = f; if (eFoglio(f)) throw new Error("per il gas serve un CSV: da Excel usa «Salva con nome» e scegli CSV, oppure incolla i dodici mesi nella tabella");
    const x = K.leggiGas(await testoFile(f), { anno: opz.anno || (st.el ? st.el.anno : null) }); st.gas = { ...x, nome: f.name }; delete st.valori.GasFattM;
    // giorni mancanti: il totale del mese non si può sapere, si completa con la media dei giorni presenti
    if (x.giorni) { const a = x.anno, m = x.mesi.map((v, i) => { if (fin(v)) return v; let s = 0, n = 0, N = 0; for (let g = 0; g < 366; g++) if (new Date(Date.UTC(a, 0, 1 + g)).getUTCMonth() === i && new Date(Date.UTC(a, 0, 1 + g)).getUTCFullYear() === a) { N++; if (fin(x.giorni[g])) { s += x.giorni[g]; n++; } } return n >= 5 ? s / n * N : null; }); st.gas.mesi = m; }
  }
  function esiti() {
    const e = carEl.esito, g = carGas.esito; e.replaceChildren(); g.replaceChildren();
    if (st.el) {
      const x = st.el, az = h("div", "riga-campi");
      if (x.elencoPod && x.elencoPod.length > 1) az.appendChild(scelta("Contatore", [["", "tutti, sommati"], ...x.elencoPod.map((p) => [p, p || "senza nome"])], x.pod || "", (v) => carEl.fai(st.fileEl, { ...x.scelte, pod: v || null })));
      if (x.anni && x.anni.length > 1) az.appendChild(scelta("Anno", x.anni.map((a) => [a.anno, `${a.anno} (${fmt(100 * a.copertura)} %)`]), x.anno, (v) => carEl.fai(st.fileEl, { ...x.scelte, anno: +v })));
      if (x.unitaDubbia || x.scelte.unita) az.appendChild(scelta("Unità", [["kWh", "kWh"], ["kW", "kW"]], x.scelte.unita || "kWh", (v) => carEl.fai(st.fileEl, { ...x.scelte, unita: v })));
      az.appendChild(bottone("Togli la curva", carEl.via));
      e.append(nomi([["File", x.nome], ["Anno", String(x.anno)], ["Totale", `${fmt(x.totale)} kWh`], ["Ore misurate", `${fmt(100 * x.copertura, 1)} %`], ["Passo", `${x.passoMinuti} minuti`]]), note(x.avvisi), az);
    }
    if (st.gas) { const x = st.gas; g.append(nomi([["File", x.nome], ["Anno", x.anno ? String(x.anno) : "–"], ["Dati", x.tipo === "giornaliero" ? "di ogni giorno" : "di ogni mese"], ["Totale", `${fmt(x.mesi.reduce((a, b) => a + (b || 0), 0))} Sm³`]]), note(x.avvisi), bottone("Togli il gas", carGas.via)); }
    if (st.el && st.gas && st.gas.anno && st.gas.anno !== st.el.anno) g.append(h("div", "messaggio attenzione", `Il gas è del ${st.gas.anno}, l'elettricità del ${st.el.anno}: meglio dati dello stesso anno.`));
    mostraMedie(); mostraSerie();
  }
  // ---- prezzi scaricati dall'utente
  async function leggiGme(f, opz = {}) {
    const fflate = [].concat(f).some((y) => /\.(xlsx|zip)$/i.test(y.name)) ? await window.EUGENIO_XLSX.fflate() : window.fflate, a = opz.anno || anno();
    let x = await B.leggi(f, { fflate });
    if (a && x.anno !== a && (x.anni || []).some((y) => y.anno === a)) x = await B.leggi(f, { fflate, anno: a });      // l'anno dei consumi, se nel file c'è
    st.gme[x.tipo === "gas" ? "gas" : "el"] = x; st.gmeFile[x.tipo === "gas" ? "gas" : "el"] = f;
    delete st.valori[x.tipo === "gas" ? "OriginePrezzoGas" : "OriginePrezzoImm"];
  }
  function mostraMedie() {
    const e = carGme && carGme.esito; if (!e) return; e.replaceChildren();
    for (const [k, id, nome] of [["el", "OriginePrezzoImm", "Prezzo orario dell'elettricità"], ["gas", "OriginePrezzoGas", "Prezzo giornaliero del gas"]]) {
      const x = st.gme[k]; if (!x) continue;
      const b = h("section", "chp-gme-esito"), az = h("div", "riga-campi"); b.appendChild(h("h3", null, nome));
      if (x.zone && x.zone.length > 1) az.appendChild(scelta("Zona", [...(x.zona ? [] : [["", "scegli la zona"]]), ...x.zone.map((z) => [z, B.nomeZona(z)])], x.zona, (z) => { if (z) { st.gme[k] = B.scegli(x, z); dopoFile(); } }));
      const a = anno();
      if (a && x.anno !== a) b.appendChild(h("div", "messaggio attenzione", `I prezzi sono del ${x.anno}, i consumi del ${a}: le medie usano le fasce del ${x.anno}. Meglio lo stesso anno.`));
      if (x.serie && k === "el") {
        const m = M.medieFasce(x.serie, M.calendario(x.anno, x.anno === a ? valore("FestaExtra") : M.festaDal2026(x.anno))), t = valore("CostoVendita") || 0, w = st.ris && st.ris.prezzoImmesso;
        b.append(nomi([["Media semplice della fascia", FASCE.map((f, j) => `${f} ${fmt(m[`f${j + 1}`], 1)}`).join(" · ") + " €/MWh"], ["Usati nel calcolo", FASCE.map((f, j) => `${f} ${fmt((m[`f${j + 1}`] - t) / 1000, 4)}`).join(" · ") + " €/kWh"],
          ...(w && w.pesate ? [["Media nelle ore in cui immetti", FASCE.map((f, j) => `${f} ${fmt(w.pesate[j], 1)}`).join(" · ") + " €/MWh"]] : []), ["Ore lette", `${fmt(m.ore)}, mancanti ${fmt(m.mancanti)}`]]));
        if (w && w.pesate) b.appendChild(h("p", "aiuto", "L'ultima media pesa ogni ora con l'energia che il cogeneratore immette davvero: è solo un'informazione, il calcolo usa le medie semplici."));
      }
      if (x.serie && k === "gas") { const q = x.serie.filter(fin), med = q.reduce((s, v) => s + v, 0) / q.length; b.append(nomi([["Media dell'anno", `${fmt(med, 2)} €/MWh`], ["Usato nel calcolo", `${fmt(med * valore("PCSgas") + (valore("GasSpread") || 0), 4)} €/Sm³`], ["Giorni letti", fmt(q.length)]])); }
      az.append(scelta("Usa", st.per.get(id).elenco.map((v) => [v, v === "a mano" ? "i prezzi scritti a mano" : "le medie di questo file"]), valore(id), (v) => { st.valori[id] = v; if (v === base(st.per.get(id))) delete st.valori[id]; dopoFile(); }), bottone("Togli il file", () => { st.gme[k] = null; delete st.valori[id]; dopoFile(); }));
      b.append(note(x.avvisi || []), az); e.appendChild(b);
    }
  }
  function graficoConsumi() {
    const g = (valore("GasFattM") || []).flat(), e = st.el ? valoriTutti().ElFattMF : bolletteEl(), si = g.some(fin) && e.flat().some(fin); $("chp-grafico-consumi-box").hidden = !si; if (!si) return;
    G.mostra($("chp-grafico-consumi"), "Elettricità e gas consumati ogni mese", { tipo: "barre", etichette: MESI, titoli: MESI_LUNGHI, unita: "MWh", dec: 0, pile: [{ serie: [0, 1, 2] }, { serie: [3] }],
      serie: [...FASCE.map((f, j) => ({ nome: `elettricità ${f}`, colore: `var(--serie-${[1, 2, 5][j]})`, valori: MESI.map((_, m) => (e[m] && fin(e[m][j]) ? e[m][j] / 1000 : null)) })), { nome: "gas (potere calorifico inferiore)", colore: "var(--serie-3)", valori: MESI.map((_, m) => (fin(g[m]) ? g[m] * valore("PCI") / 1000 : null)) }] }, { nomeFile: "chp-consumi" });
  }
  // dati di fantasia: file di esempi/ e quattro prezzi inventati
  async function esempio() {
    const b = $("chp-esempio"); b.disabled = true; messaggio("chp-messaggio-luogo", "Carico i dati inventati…");
    try {
      const f = async (n) => { const r = await fetch(`esempi/${n}${V}`); if (!r.ok) throw new Error(`file non disponibile (${r.status})`); return new File([await r.blob()], n, { type: "text/csv" }); };
      const [el, gas] = await Promise.all([f("chp_curva_quartidora_dati_inventati.csv"), f("chp_gas_giornaliero_dati_inventati.csv")]);
      await leggiEl(el); await leggiGas(gas);
      const o = { fonte: "dato inventato" }, metti = (id, v) => { st.valori[id] = v; st.origini[id] = o; };
      metti("PrezzoAcqF", [[0.165, 0.16, 0.14]]); metti("PrezzoCesF", [[0.07, 0.075, 0.06]]); metti("PGcald", 0.48); metti("PGchp", 0.46); metti("ModelloScelto", Object.keys(DB()).filter((n) => DB()[n].generico).sort((x, y) => Math.abs(DB()[x].kWe - 600) - Math.abs(DB()[y].kWe - 600))[0]);
      messaggio("chp-messaggio-luogo", "Dati inventati caricati: consumi, prezzi e macchina non sono di un edificio vero."); st.costiStimati = null; filtraModelli(); dopoFile();
    } catch (e) { console.error(e); messaggio("chp-messaggio-luogo", `Dati di prova non caricati: ${e.message}.`, true); } finally { b.disabled = false; }
  }

  // ================================================================== 2. valori: un controllo per ogni tipo di campo
  let conta = 0;
  // controllo per un solo valore; restituisce { nodo, mostra }
  function controllo(c, errBox = null) {
    const err = errBox || h("span", "fv-errore"), vista = {}; let e; err.hidden = true;
    const errore = (t) => { err.textContent = t || ""; err.hidden = !t; e.setAttribute("aria-invalid", String(!!t)); if (t) { st.errori.set(c.id, t); segni(); clearTimeout(attesa); attesa = setTimeout(calcola, 150); } };
    if (c.tipo === "elenco" || c.tipo === "si_no") {
      e = h("select"); if (c.predefinito === null) e.append(new Option("da scegliere", "")); for (const v of elenco(c)) e.append(new Option(v, v));
      e.addEventListener("change", () => imposta(c.id, e.value || null, { daCampo: vista })); vista.mostra = () => { e.value = valore(c.id) || ""; };
    } else if (c.tipo === "data" || c.tipo === "testo") {
      e = h("input"); e.type = c.tipo === "data" ? "date" : "text"; e.autocomplete = "off"; e.addEventListener("change", () => imposta(c.id, e.value.trim() || null, { daCampo: vista })); vista.mostra = () => { if (document.activeElement !== e || c.tipo === "data") e.value = valore(c.id) || ""; };
    } else {
      e = h("input"); e.type = "text"; e.inputMode = "decimal"; e.autocomplete = "off"; if (c.predefinito === null) e.placeholder = c.obbligatorio ? "da scrivere" : "facoltativo";
      e.addEventListener("input", () => { if (!e.value.trim()) { errore(null); imposta(c.id, null, { daCampo: vista }); return; } const x = daTesto(c, e.value), t = controlla(c, x); errore(t); if (!t) imposta(c.id, x, { daCampo: vista }); });
      e.addEventListener("blur", () => { if (e.getAttribute("aria-invalid") !== "true") vista.mostra(true); });
      vista.mostra = (forza) => { if (document.activeElement === e && forza !== true) return; e.value = aTesto(c, valore(c.id)); if (!st.errori.has(c.id)) { err.hidden = true; e.setAttribute("aria-invalid", "false"); } };
    }
    e.id = `v-${c.id}${viste.has(c.id) ? `-${++conta}` : ""}`; vista.id = e.id; if (!errBox) { err.id = `${e.id}-errore`; e.setAttribute("aria-describedby", err.id); }
    const n = h("span", "chp-controllo"); n.append(e, err); vista.nodo = n; vista.campo = e; aggiungiVista(c.id, vista); vista.mostra(); return vista;
  }
  // tabella di numeri o di scelte: colonne = campi con lo stesso numero di righe; si incolla un blocco da Excel
  function griglia(t, colonne, { didascalia = null } = {}) {
    const box = h("div", "fv-griglia chp-griglia"), tab = h("table"), nr = Array.isArray(t.righe) ? t.righe.length : t.righe, err = h("span", "fv-errore"); err.hidden = true;
    const cols = colonne.flatMap((c) => c.etichette.map((et, j) => ({ c, j, et }))), testa = tab.createTHead().insertRow(); testa.appendChild(h("th", null, t.intestazione_righe && !t.intestazione_righe.startsWith("@") ? t.intestazione_righe : ""));
    cols.forEach(({ c, et }) => { const y = h("th", null, et); y.scope = "col"; if (c.unita && c.unita !== "–") y.append(h("small", null, ` ${c.unita}`)); testa.appendChild(y); });
    if (didascalia) { const d = tab.createCaption(); d.className = "solo-lettori"; d.textContent = didascalia; }
    const corpo = tab.createTBody(), inp = [];
    for (let i = 0; i < nr; i++) {
      const r = corpo.insertRow(), y = h("th", null, String(Array.isArray(t.righe) ? t.righe[i] : i + 1)); y.scope = "row"; r.appendChild(y); inp.push([]);
      cols.forEach(({ c, et }, k) => { let e; if (c.tipo === "elenco") { e = h("select"); for (const v of elenco(c)) e.append(new Option(v, v)); } else { e = h("input"); e.type = "text"; e.inputMode = c.tipo === "testo" ? "text" : "decimal"; e.autocomplete = "off"; }
        e.setAttribute("aria-label", `${Array.isArray(t.righe) ? t.righe[i] : i + 1}, ${et}`); e.dataset.i = i; e.dataset.k = k; r.insertCell().appendChild(e); inp[i].push(e); });
    }
    box.append(tab, err);
    const vistePer = new Map();
    const leggi = (c) => {
      let t1 = null; const primo = cols.findIndex((x) => x.c === c), m = inp.map((r) => c.etichette.map((_, j) => { const e = r[primo + j], s = e.value.trim(); let k = null, x = null; if (s) { if (c.tipo === "testo" || c.tipo === "elenco") x = s; else { x = daTesto(c, s); k = controlla(c, x); } } e.setAttribute("aria-invalid", String(!!k)); if (k) { t1 = k; return null; } return x; }));
      err.textContent = t1 || ""; err.hidden = !t1; if (t1) { st.errori.set(c.id, t1); segni(); programma(); return; }
      imposta(c.id, m.flat().every((x) => x === null) ? null : m, { daCampo: vistePer.get(c) });
    };
    box.addEventListener("change", (ev) => { if (ev.target.dataset.k !== undefined) leggi(cols[+ev.target.dataset.k].c); });
    box.addEventListener("paste", (ev) => {
      const testo = (ev.clipboardData || window.clipboardData).getData("text"), e = ev.target; if (!/[\t\n]/.test(testo.trim()) || e.tagName !== "INPUT") return;
      ev.preventDefault(); const b = testo.replace(/\r/g, "").replace(/\n$/, "").split("\n").map((x) => x.split("\t")), i0 = +e.dataset.i, k0 = +e.dataset.k, tocchi = new Set();
      b.forEach((r, i) => r.forEach((x, k) => { const q = inp[i0 + i] && inp[i0 + i][k0 + k]; if (q) { q.value = x.trim(); tocchi.add(cols[k0 + k].c); } })); tocchi.forEach(leggi);
    });
    for (const c of colonne) { const primo = cols.findIndex((x) => x.c === c), v = { mostra: () => { const m = valore(c.id); inp.forEach((r, i) => c.etichette.forEach((_, j) => { const e = r[primo + j]; if (document.activeElement !== e) { e.value = aTesto(c, m && m[i] ? [].concat(m[i])[j] : null); if (!st.errori.has(c.id)) e.setAttribute("aria-invalid", "false"); } })); if (!st.errori.has(c.id)) err.hidden = true; } }; vistePer.set(c, v); aggiungiVista(c.id, v); v.mostra(); }
    return box;
  }
  function fonte(c) {
    const n = h("span", "fv-nota", c.nota || ""), f = c.fonte && !/^(ipotesi|scelta) d/.test(c.fonte) ? c.fonte : c.fonte && /EuGEnio/.test(c.fonte) ? "scelta di EuGEnio" : "";
    if (f) n.append(`${c.nota && !/[.!?]$/.test(c.nota) ? "." : ""} Fonte: ${f}.`); return n;
  }
  // colonna «Stato»: MANCA, cambiato, da listino, da verificare
  function stato(c) {
    const o = st.origini[c.id];
    if (st.errori.has(c.id)) return ["errori", "errore"];
    if (mancano().some(([, id]) => id === c.id)) return ["errori", "MANCA"];
    if (c.id === "PrezzoCesF" && senzaImmessa()) return ["errori", "MANCA"];
    if (o) return ["cambiati", o.breve || o.fonte];
    if (cambiato(c.id)) return ["cambiati", "cambiato"];
    if (c.stato === "da verificare" && pieno(valore(c.id))) return ["verificare", "da verificare"];
    return null;
  }
  function rigaCampo(tb, c) {
    const tr = tb.insertRow(), th = h("th"), l = h("label", null, c.etichetta), rip = bottone("predefinito", () => { imposta(c.id, null); mostra(c.id); }, "fv-ripristina"), td = tr.insertCell(); th.scope = "row"; tr.id = `riga-${c.id}`; td.className = "fv-valore";
    rip.setAttribute("aria-label", `${c.etichetta}: rimetti il valore predefinito`); const or = h("span", "fv-nota chp-origine"); th.append(l, " ", rip, fonte(c), or); tr.prepend(th);
    if (c.id === "ModelloScelto") { l.htmlFor = "v-ModelloScelto"; td.remove(); th.colSpan = 3; const t2 = tb.insertRow(), x = t2.insertCell(), s = tr.insertCell(); x.colSpan = 4; t2.className = "fv-larga"; tr.seconda = t2; x.appendChild(sceltaModello(c)); s.className = "fv-cella"; righe.set(c.id, { tr, campo: c, rip, or, s }); return; }
    const v = controllo(c); l.htmlFor = v.id;
    if (elenco(c).some((x) => String(x).length > 18)) { td.remove(); th.colSpan = 3; const t2 = tb.insertRow(), x = t2.insertCell(), q = tr.insertCell(); x.colSpan = 4; t2.className = "fv-larga chp-larga"; tr.seconda = t2; x.appendChild(v.nodo); q.className = "fv-cella"; righe.set(c.id, { tr, campo: c, rip, or, s: q }); return; }      // elenchi con voci lunghe: tutta la riga
    td.appendChild(v.nodo); const u = tr.insertCell(); u.className = "fv-unita"; u.textContent = c.tipo === "si_no" ? "" : /^[–\-]$/.test(c.unita || "") ? "" : c.unita || ""; const s = tr.insertCell(); s.className = "fv-cella"; righe.set(c.id, { tr, campo: c, rip, or, s });
  }
  function rigaTabella(tb, t) {
    const tr = tb.insertRow(), th = h("th"), s = tr.insertCell(), t2 = tb.insertRow(), td = t2.insertCell(); th.scope = "row"; th.colSpan = 3; td.colSpan = 4; t2.className = "fv-larga"; s.className = "fv-cella"; tr.prepend(th); tr.id = `riga-${t.colonne[0].id}`; tr.seconda = t2;
    const rip = bottone("predefinito", () => t.colonne.forEach((c) => { imposta(c.id, null); }), "fv-ripristina"), or = h("span", "fv-nota chp-origine"); rip.setAttribute("aria-label", `${t.titolo}: rimetti i valori predefiniti`);
    th.append(h("span", "fv-nome", t.titolo), " ", rip, fonte(t), or);
    const cc = t.colonne.map((c) => st.per.get(c.id)); cc.forEach((c, i) => righe.set(c.id, { tr, campo: c, rip, or: i ? null : or, s: i ? null : s, gruppo: cc }));
    const grande = (Array.isArray(t.righe) ? t.righe.length : t.righe) * t.colonne.reduce((a, c) => a + c.etichette.length, 0) > 60;
    if (t.id === "regimi") { td.appendChild(regimi(t)); return; }
    if (!grande) { td.appendChild(griglia(t, cc, { didascalia: t.titolo })); return; }
    const d = h("details"); d.appendChild(h("summary", null, "Mostra la tabella")); d.addEventListener("toggle", () => { if (d.open && d.children.length === 1) d.appendChild(griglia(t, cc, { didascalia: t.titolo })); }); td.appendChild(d);      // le tabelle grandi si costruiscono quando servono
  }
  // i venti regimi sono pronti: qui si vede quello scelto; per cambiarlo c'è la tabella personalizzata
  function regimi(t) {
    const box = h("div", "fv-griglia"), v = { mostra: () => {
      const n = t.righe.indexOf(valore("RegimeScelto")), q = t.colonne[0].predefinito[n]; box.replaceChildren(); if (!q) return;
      const tab = h("table", "mensili"), r0 = tab.createTHead().insertRow(); ["Mese", ...FASCE].forEach((x) => { const y = h("th", null, x); y.scope = "col"; r0.appendChild(y); }); const b = tab.createTBody(); MESI_LUNGHI.forEach((m, i) => { const r = b.insertRow(), y = h("th", null, m); y.scope = "row"; r.appendChild(y); FASCE.forEach((_, j) => { r.insertCell().textContent = typeof q[i * 3 + j] === "number" ? elenco(t.colonne[0])[q[i * 3 + j] - 1] : q[i * 3 + j]; }); });
      box.append(h("p", "aiuto", `Regime scelto: ${t.righe[n]}. Per cambiarlo mese per mese usa la tabella personalizzata nel gruppo 5.`), tab); } };
    aggiungiVista("RegimeScelto", v); v.mostra(); return box;
  }

  // ---- scelta del modello
  let filtraModelli = () => {};
  function sceltaModello(c) {
    const box = h("div", "chp-modello"), f = h("div", "riga-campi"), campi = {}; const metti = (id, testo, e, evento = "input") => { const l = h("label", null, `${testo} `); e.id = `v-${id}`; e.addEventListener(evento, () => { const x = e.value.trim(); if (/kW/.test(id)) { const n = numero(x); if (fin(n)) st.valori[id] = n; else delete st.valori[id]; } else if (x) st.valori[id] = x; else delete st.valori[id]; filtraModelli(); }); l.appendChild(e); f.appendChild(l); campi[id] = e; };
    const testo = (largo) => { const e = h("input"); e.type = "text"; e.autocomplete = "off"; e.className = largo; return e; }, marche = h("select"), tec = h("select");
    marche.append(new Option("tutte", "")); [...new Set(Object.values(DB()).map((m) => m.marca).filter((x) => x && x !== "generico"))].sort((a, b) => a.localeCompare(b, "it")).forEach((x) => marche.append(new Option(x, x)));
    tec.append(new Option("tutte", "")); [...new Set(Object.values(DB()).map((m) => m.tecnologia).filter(Boolean))].forEach((x) => tec.append(new Option(x, x)));
    metti("FiltroMarca", "Marca", marche, "change"); metti("FiltroTec", "Tecnologia", tec, "change"); metti("FiltroKWmin", "Da kWe", testo("chp-corto")); metti("FiltroKWmax", "a kWe", testo("chp-corto")); metti("FiltroCerca", "Cerca nel nome", testo(""));
    const s = h("select"), l = h("label", "chp-elenco", "Modello "), scheda = h("div"); s.id = "v-ModelloScelto"; l.appendChild(s); box.append(f, l, scheda);
    s.addEventListener("change", () => imposta(c.id, s.value || null));
    filtraModelli = () => {
      const tutti = DB(), ora = valore(c.id), g = (k) => (campi[k].value || "").trim(), mi = numero(g("FiltroKWmin")), ma = numero(g("FiltroKWmax")), q = semplice2(g("FiltroCerca"));
      const buoni = Object.entries(tutti).filter(([n, m]) => n === ora || ((!g("FiltroMarca") || m.marca === g("FiltroMarca")) && (!g("FiltroTec") || m.tecnologia === g("FiltroTec")) && !(m.kWe < mi) && !(m.kWe > ma) && (!q || semplice2(n).includes(q)))).sort((a, b) => a[1].kWe - b[1].kWe);
      s.replaceChildren(new Option(`scegli tra ${buoni.length} modelli`, "")); const gen = h("optgroup"), veri = h("optgroup"); gen.label = "Macchine generiche, con costi indicativi"; veri.label = "Modelli dei costruttori, senza costi";
      buoni.forEach(([n, m]) => (m.generico ? gen : veri).appendChild(new Option(m.generico ? n : `${n} – ${fmt(m.kWe)} kWe`, n))); for (const o of [gen, veri]) if (o.children.length) s.appendChild(o); s.value = ora || "";
    };
    const semplice2 = (t) => t.normalize("NFD").replace(/[^a-zA-Z0-9]/g, "").toLowerCase();
    const v = { mostra: () => { filtraModelli(); schedaModello(scheda); } }; aggiungiVista(c.id, v); v.mostra(); return box;
  }
  const NOMI_STIMA = { el50: "rendimento elettrico a metà carico", el75: "rendimento elettrico al 75 %", el100: "rendimento elettrico", th50: "rendimento termico a metà carico", th75: "rendimento termico al 75 %", th100: "rendimento termico", min: "carico minimo", kWt: "potenza termica", orerev: "ore di revisione" };
  function schedaModello(box) {
    const m = modello(); box.replaceChildren(); if (!m) return;
    const j = (st.modelliJson.modelli || []).find((x) => x.nome === valore("ModelloScelto")), stim = new Set(j ? j.stimato : []), v = (k, x) => `${fmt(100 * x, 1)}${stim.has(k) ? "*" : ""}`;
    const t = h("table", "mensili"), r0 = t.createTHead().insertRow(); ["Carico", "Elettrico (%)", "Termico (%)"].forEach((x) => { const y = h("th", null, x); y.scope = "col"; r0.appendChild(y); });
    [["50 %", "50", 0], ["75 %", "75", 1], ["100 %", "100", 2]].forEach(([n, k, i]) => { const r = t.insertRow(), y = h("th", null, n); y.scope = "row"; r.append(y, h("td", null, v(`el${k}`, m.el[i])), h("td", null, v(`th${k}`, m.th[i]))); });
    const s = h("div", "tabella-scorre"); s.appendChild(t);
    box.append(h("p", null, `${fmt(m.kWe)} kW elettrici, ${fmt(m.kWe * m.th[2] / m.el[2])} kW termici. Carico minimo ${fmt(100 * m.xmin)} %${stim.has("min") ? "*" : ""}. Rendimenti sul potere calorifico inferiore.`), s);
    if (stim.size) box.appendChild(h("p", "aiuto", `* stimato da EuGEnio, non dichiarato dal costruttore: ${[...stim].map((k) => NOMI_STIMA[k] || k).join(", ")}.`));
    if (j) {
      const f = (st.modelliJson.fonti || []).find((x) => x.id === j.fonte), p = h("p", "aiuto", "Fonte: ");
      if (f) { const a = h("a", null, f.titolo); a.href = f.indirizzo; a.target = "_blank"; a.rel = "noopener"; p.append(a, f.letta ? `, letta il ${dataIt(f.letta)}.` : "."); box.appendChild(p); }
      if (j.avvisi && j.avvisi.length) box.appendChild(note(j.avvisi));
    } else if (m.nota) box.appendChild(h("p", "aiuto", m.nota));
    if (!(m.eurkwe > 0)) {
      const g = M.costoGenerico(m.kWe, DB()), d = h("div", "messaggio attenzione chp-costi"), x = h("div", null, "Il costo dell'impianto e della manutenzione non sono pubblicati: scrivili tu nel gruppo 10, dal preventivo. "); d.appendChild(x);
      if (g) { const inv = Math.round(g.eurkwe * m.kWe * valore("Scala") / 1000) * 1000, man = Math.round(g.manut * 10) / 10, b = bottone(st.costiStimati ? "Costi indicativi in uso" : "Usa costi indicativi", () => { const o = { fonte: "costo indicativo di una macchina generica della stessa taglia", breve: "indicativo", stima: true }; st.costiStimati = true; imposta("MetodoInvest", "importo a mano", { origine: o }); imposta("InvestOverride", inv, { origine: o }); imposta("ManutOverride", man, { origine: o }); mostra("ModelloScelto"); });
        b.id = "chp-costi-indicativi"; b.disabled = !!st.costiStimati; x.append(`Per una prima idea: ${fmt(inv)} € e ${fmt(man, 1)} €/MWh, dalle macchine generiche della stessa taglia. `, h("br"), b); }
      box.appendChild(d);
    }
  }

  // ---- listini
  function pannelloListini() {
    const box = h("div", "chp-listini"), b = bottone("Riempi dai listini", apri, "bottone secondario"), esito = h("div"), msg = h("div", "messaggio"); msg.setAttribute("role", "status"); b.id = "chp-listini"; box.append(b, h("p", "aiuto", "Convenzioni Intercent-ER e Consip, indice del gas pubblicato da ARERA e PFOR ricostruito. Sono prezzi della sola energia: aggiungi trasporto e oneri della bolletta."), msg, esito);
    const piu = {};
    async function apri() {
      b.disabled = true; msg.classList.remove("errore"); msg.textContent = "Leggo i listini…"; esito.replaceChildren();
      try {
        const c = st.comune || {}, v = valoriTutti(), mf = v.ElFattMF && completo(v.ElFattMF) ? v.ElFattMF : null, gas = v.GasFattM && completo(v.GasFattM) ? v.GasFattM.flat() : null;
        const p = await window.EUGENIO_CHP_LISTINI.proposte({ regione: c.nomeRegione || c.regione || "", provincia: c.prov || "", consumi: mf || gas ? { mesiFasce: mf, gas } : null, tipoSoggetto: valore("TipoSoggetto") });
        msg.textContent = st.comune ? "" : "Senza il comune si vedono solo i listini validi in tutta Italia."; disegna(p);
      } catch (e) { msg.textContent = e.message; msg.classList.add("errore"); } finally { b.disabled = false; }
    }
    function disegna(p) {
      const aggiunta = (k, testo, unita) => { const l = h("label", null, `${testo} `), e = h("input"); e.type = "text"; e.inputMode = "decimal"; e.className = "chp-corto"; e.id = `chp-aggiungi-${k}`; e.value = piu[k] ? testoNumero(piu[k]) : ""; e.addEventListener("input", () => { const x = numero(e.value, 10); piu[k] = fin(x) ? x : 0; }); l.append(e, ` ${unita}`); return l; };
      const r = h("div", "riga-campi"); r.append(aggiunta("el", "Trasporto e oneri da aggiungere: elettricità", "€/kWh"), aggiunta("gas", "gas", "€/Sm³")); esito.appendChild(r);
      for (const [nome, ele] of [["Elettricità che compri", true], ["Gas", false]]) {
        const voci = p.filter((x) => (x.campo === "PrezzoAcqF") === ele), offerte = [...new Set(voci.map((x) => x.offerta))]; if (!offerte.length) continue;
        esito.appendChild(h("h4", null, nome)); const ul = h("div", "chp-offerte"); esito.appendChild(ul);
        for (const o of offerte) {
          const q = voci.filter((x) => x.offerta === o), a = h("article", q[0].predefinita ? "predefinita" : null), buone = q.filter((x) => fin(x.valore)); a.dataset.offerta = o; a.appendChild(h("b", null, q[0].titolo));
          if (buone.length) a.appendChild(h("p", null, buone.map((x) => `${x.fascia || (x.campo === "PGcald" ? "caldaie" : "cogeneratore")} ${fmt(x.valore, 4)}`).join(" · ") + ` ${buone[0].unita}`));
          a.append(h("p", "aiuto", `${[q[0].fonte, q[0].data, q[0].licenza].filter(Boolean).join(" · ")}. ${[...new Set(q.flatMap((x) => x.nota.split(/(?<=[a-z)]\.) (?=[A-ZÈ])/)))].join(" ")}`));
          if (buone.length) a.appendChild(bottone(q[0].predefinita ? "Usa questi prezzi (consigliato)" : "Usa questi prezzi", () => { usa(buone, ele); }));
          ul.appendChild(a);
        }
      }
    }
    function usa(q, ele) {
      const x = piu[ele ? "el" : "gas"] || 0, or = { fonte: `${q[0].titolo} (${[q[0].fonte, q[0].licenza].filter(Boolean).join(", ")})${x ? `, più ${testoNumero(x)} ${q[0].unita} scritti da te` : ", sola energia"}`, data: q[0].data, breve: "da listino" }, tondo = (y) => +(y + x).toFixed(5);
      if (ele) { const v = ((valore("PrezzoAcqF") || [[null, null, null]])[0]).slice(); q.forEach((y) => { v[y.indice] = tondo(y.valore); }); imposta("PrezzoAcqF", [v], { origine: or }); } else q.forEach((y) => { imposta(y.campo, tondo(y.valore), { origine: or }); });
      msg.classList.remove("errore"); msg.textContent = `Riempito: ${q[0].titolo}.${x ? "" : " Mancano trasporto e oneri: aggiungili, altrimenti il risparmio non è quello vero."}`;
    }
    return box;
  }

  // ---- gruppi
  function costruisciValori() {
    const box = $("chp-gruppi"); box.replaceChildren();
    for (const g of st.cat.gruppi) {
      const campi = st.cat.campi.filter((c) => c.gruppo === g.n && c.attivo !== false && !NEL_WIDGET.has(c.id)), tab = st.cat.tabelle.filter((t) => t.gruppo === g.n && t.attivo !== false && t.id !== "modelli"), ser = st.cat.serie.filter((s) => s.gruppo === g.n && s.attivo !== false);
      if (g.n === 16 || !(campi.length + tab.length + ser.length)) continue;
      const d = h("details", "fv-gruppo"), s = h("summary"), seg = { m: h("span", "fv-segno errori"), c: h("span", "fv-segno cambiati"), v: h("span", "fv-segno verificare") }; d.dataset.gruppo = g.n; s.append(h("span", null, `${g.n}. ${g.titolo}`), seg.m, seg.c, seg.v); d.appendChild(s); d.open = !!g.aperto;
      const ids = [...campi.map((c) => c.id), ...tab.flatMap((t) => t.colonne.map((c) => c.id))];
      const az = h("div", "fv-gruppo-azioni"); if (g.n === 7) az.appendChild(pannelloListini()); if (g.n === 17) az.appendChild(h("p", "aiuto", "Tre prudenze da accendere una per una se la macchina o il preventivo non danno garanzie. Il confronto tra «di targa» e «prudente» è sempre nei risultati."));
      if (ids.length) { const b = bottone("Predefiniti del gruppo", () => { for (const id of ids) { delete st.valori[id]; delete st.origini[id]; st.errori.delete(id); } if (ids.includes("InvestOverride")) st.costiStimati = null; mostraTutti(); segni(); programma(); if (COL) COL.aggiorna(); }); az.appendChild(b); } if (az.children.length) d.appendChild(az);
      const t = h("table", "fv-valori"), hr = t.createTHead().insertRow(); ["Voce, nota e fonte", "Valore", "Unità", "Stato"].forEach((x) => { const y = h("th", null, x); y.scope = "col"; hr.appendChild(y); }); const tb = t.createTBody();
      // le tabelle dei prezzi vengono prima dei campi del gruppo 7
      const vociTab = () => tab.forEach((x) => rigaTabella(tb, x)); if (g.n === 7 || g.n === 2) { vociTab(); campi.forEach((c) => rigaCampo(tb, c)); } else { campi.forEach((c) => rigaCampo(tb, c)); vociTab(); }
      ser.forEach((x) => rigaSerie(tb, x)); d.appendChild(t); box.appendChild(d);
      d.segni = () => { const m = ids.filter((id) => ["errore", "MANCA"].includes((stato(st.per.get(id)) || [])[1])).length, c = ids.filter(cambiato).length, v = ids.filter((id) => (stato(st.per.get(id)) || [])[0] === "verificare").length; seg.m.textContent = m === 1 ? "ne manca 1" : `ne mancano ${m}`; seg.m.hidden = !m; seg.c.textContent = c === 1 ? "1 cambiato" : `${c} cambiati`; seg.c.hidden = !c; seg.v.textContent = `${v} da verificare`; seg.v.hidden = !v; };
    }
    segni();
  }
  const SERIE = { ElMis: () => st.el && `${fmt(8784 - st.el.ore.filter((x) => x === null).length)} ore, da ${st.el.nome}`, GasGiorno: () => st.gas && st.gas.giorni && `${fmt(st.gas.giorni.filter(fin).length)} giorni, da ${st.gas.nome}`, GradiGiorno: () => st.gradi && st.gradi.anno === anno() && `${st.gradi.anno}, ${st.comune ? st.comune.nome : ""}`,
    PrezzoZonaleOra: () => st.gme.el && st.gme.el.serie && `${st.gme.el.anno}, ${B.nomeZona(st.gme.el.zona) || "file tuo"}`, PrezzoGasGiorno: () => st.gme.gas && st.gme.gas.serie && `${st.gme.gas.anno}, file tuo` };
  const mostreSerie = [];
  function rigaSerie(tb, s) {
    const tr = tb.insertRow(), th = h("th"), td = tr.insertCell(); th.scope = "row"; th.append(h("span", "fv-nome", s.etichetta), h("span", "fv-nota", s.nota || "")); tr.prepend(th); td.colSpan = 3; const t = h("span"); td.append(t);
    if (SERIE[s.id]) td.append(" ", bottone("carica nella scheda 1", () => schede.scegli("dati", { fuoco: true }), "fv-ripristina"));
    mostreSerie.push(() => { t.textContent = SERIE[s.id] ? SERIE[s.id]() || "vuota" : "si riempie nel foglio Excel"; }); mostreSerie[mostreSerie.length - 1]();
  }
  const mostraSerie = () => mostreSerie.forEach((f) => f());
  function segni() {
    if (!st.cat) return;
    for (const r of righe.values()) {
      if (r.gruppo && !r.s) continue;
      const ids = r.gruppo ? r.gruppo : [r.campo], x = ids.map(stato).find(Boolean), k = ids.some((c) => cambiato(c.id)), o = ids.map((c) => st.origini[c.id]).find(Boolean);
      r.s.replaceChildren(); if (x) r.s.appendChild(h("span", `fv-segno ${x[0]}`, x[1])); r.tr.classList.toggle("cambiato", k); r.rip.hidden = !k; if (r.or) r.or.textContent = o ? `Valore da: ${o.fonte}${o.data ? `, ${o.data}` : ""}.` : "";
      r.tr.dataset.stato = x && x[0] === "errori" ? "manca" : k ? "cambiati" : "";
    }
    document.querySelectorAll("#chp-gruppi .fv-gruppo").forEach((d) => d.segni && d.segni());
    const n = Object.keys(st.valori).filter((id) => st.per.has(id) && !NEL_WIDGET.has(id)).length, m = mancano();
    $("chp-conta").textContent = `${n === 0 ? "nessun valore cambiato" : n === 1 ? "1 valore cambiato" : `${n} valori cambiati`}`;
    messaggio("chp-messaggio-valori", st.errori.size ? `Correggi i valori in rosso: ${[...st.errori].map(([id, t]) => `${st.per.get(id).etichetta} (${t})`).join("; ")}.` : "", !!st.errori.size);
    richiesta($("chp-manca-valori"), m); filtra();
  }
  function filtra() {
    const q = $("chp-mostra").value;
    for (const { tr } of righe.values()) { const si = q === "tutti" || (q === "manca" ? tr.dataset.stato === "manca" : tr.dataset.stato !== "" && tr.classList.contains("cambiato")); tr.hidden = !si; if (tr.seconda) tr.seconda.hidden = !si; }
    document.querySelectorAll("#chp-gruppi .fv-gruppo").forEach((d) => { const v = [...d.querySelectorAll(":scope > .fv-valori > tbody > tr[id]")].some((r) => !r.hidden); d.hidden = q !== "tutti" && !v; if (q !== "tutti" && v) d.open = true; });
  }
  function vaiAlCampo(id) {
    if (["ElFattMF", "GasFattM"].includes(id)) { schede.scegli("dati"); const e = $("chp-bollette").querySelector("input"); $("chp-bollette").scrollIntoView({ block: "center" }); if (e) e.focus({ preventScroll: true }); return; }
    const r = righe.get(id); if (!r) return; schede.scegli("valori"); $("chp-mostra").value = "tutti"; filtra(); r.tr.closest("details").open = true;
    const e = $(`v-${id}`) || (r.tr.seconda || r.tr).querySelector("input, select"); r.tr.scrollIntoView({ block: "center" }); if (e) e.focus({ preventScroll: true });
  }
  function richiesta(box, lista) {
    box.replaceChildren(); box.hidden = !lista.length && !st.erroreCalcolo; if (box.hidden) return;
    const d = h("div"); if (st.erroreCalcolo) d.append(h("p", null, st.erroreCalcolo));
    if (lista.length) { d.append(h("b", null, "Per calcolare manca ancora qualcosa. "), "Non lo inventiamo: scrivi tu", h("br")); lista.forEach(([t, id]) => { const b = bottone(t, () => vaiAlCampo(id)); b.dataset.manca = id; d.append(b, " "); }); }
    box.appendChild(d);
  }

  // ================================================================== 3. risultati
  const S = { el: "var(--serie-1)", th: "var(--serie-3)", rete: "var(--serie-6)", imm: "var(--serie-5)", cald: "var(--serie-2)", diss: "var(--bordo)", quarta: "var(--serie-4)" };
  const mwh = (kwh) => (Math.abs(kwh) >= 1e6 ? [fmt(kwh / 1000), "MWh"] : [fmt(kwh / 1000, 1), "MWh"]);
  function cifra(v, u, t, s) { const c = h("div", "cifra"), b = h("b", null, v); if (u) b.appendChild(h("small", null, ` ${u}`)); c.append(b, h("span", null, t)); if (s) c.append(h("small", null, s)); return c; }
  const ritorno = (x) => (fin(x) ? [fmt(x, 1), "anni"] : ["mai", ""]);
  const co2 = (r) => (r.CO2termo <= 0 ? cifra(fmt(-r.CO2termo), "t", "di CO₂ evitate in un anno", "rispetto alle centrali termoelettriche") : cifra(fmt(r.CO2termo), "t", "di CO₂ in più in un anno", "rispetto alle centrali termoelettriche"));
  function cifre(tutte) {
    const r = st.ris; if (!r) return []; const V2 = valore("Durata");
    const o = [cifra(fmt(r.Risparmio), "€", r.Risparmio >= 0 ? "risparmio in un anno" : "costo in più in un anno"), cifra(...ritorno(r.InvSuRisp), "per ripagarsi", `investimento ${euro(r.InvTot)}`), cifra(fmt(r.VAN), "€", `guadagno in ${V2} anni (VAN)`, `al ${fmt(100 * valore("Tasso"), 1)} % reale`), cifra(fmt(r.OreEq), "ore", "di lavoro equivalenti"),
      cifra(pct(r.PES), "", "risparmio di energia primaria (PES)", r.CAR === "Sì" ? "alto rendimento: sì" : "alto rendimento: no")];
    if (tutte) o.push(cifra(...mwh(r.TotEel), "elettricità prodotta", `${pct(r.TotEel ? r.TotAuto / r.TotEel : 0, 0)} usata da te`), cifra(...mwh(r.TotUtile), "calore utile", `${pct(r.TotUtile / r.TotCaricoTh, 0)} del calore che serve`), cifra(pct(r.TotPth ? r.TotDissip / r.TotPth : 0, 0), "", "del calore buttato via"));
    o.push(co2(r)); if (tutte) o.push(cifra(fin(r.TIR) ? pct(r.TIR) : "–", "", "rendimento annuo (TIR)")); return o;
  }
  function lato() {
    const m = modello(), r = st.ris; $("lato-riassunto").textContent = [st.comune ? st.comune.nome : null, m ? `${valore("ModelloScelto")}${valore("Scala") !== 1 ? ` × ${testoNumero(valore("Scala"))}` : ""}` : "macchina da scegliere", anno() ? `anno ${anno()}` : null].filter(Boolean).join(" · ");
    $("lato-numeri").replaceChildren(...(r ? cifre(false) : [h("p", "aiuto", st.atteso ? "Calcolo…" : "I risultati arrivano quando ci sono tutti i dati.")])); richiesta($("lato-manca"), mancano()); $("lato-blocco-grafico").hidden = !r;
    if (r) G.mostra($("lato-grafico"), "Calore del cogeneratore e delle caldaie, mese per mese", grafTermico(r), { nomeFile: "chp-calore-mesi" });
  }
  const mese = { tipo: "barre", etichette: MESI, titoli: MESI_LUNGHI, unita: "MWh", dec: 0 }, sr = (nome, colore, valori) => ({ nome, colore, valori });
  const grafTermico = (r) => ({ ...mese, pile: [{ serie: [0, 1, 2] }], serie: [sr("calore utile del cogeneratore", S.th, r.vista.mesi.utile), sr("caldaie", S.cald, r.vista.mesi.caldaie), sr("calore buttato via", S.diss, r.vista.mesi.diss)] });
  const COL_CAUSE = ["var(--bordo)", "var(--linea)", "var(--serie-6)", "var(--serie-5)", "var(--serie-4)", "var(--serie-3)", "var(--serie-1)", "var(--serie-2)", "var(--segno)"];
  const GIORNI = ["lun", "mar", "mer", "gio", "ven", "sab", "dom"];
  function grafici() {
    const r = st.ris, out = []; if (!r) return out; const v = r.vista, m = v.mesi, N = valore("Durata");
    out.push({ id: "el-mesi", titolo: "Da dove viene l'elettricità, mese per mese", testo: "La prima parte di ogni colonna è prodotta e usata nell'edificio, la seconda comprata; accanto quella immessa in rete.", D: { ...mese, pile: [{ serie: [0, 1] }, { serie: [2] }], serie: [sr("prodotta e usata", S.el, m.auto), sr("comprata dalla rete", S.rete, m.prel), sr("immessa in rete", S.imm, m.imm)] } });
    out.push({ id: "th-mesi", titolo: "Da dove viene il calore, mese per mese", testo: "Il calore buttato via non serve a nessuno: abbassa il rendimento e il risultato della verifica CAR.", D: grafTermico(r) });
    const dur = (id, d, titolo, taglia, nome, col, testo) => out.push({ id, titolo, testo, D: { tipo: "linee", unita: "kW", dec: 0, x: d.map((p) => p[0]), tacche: [1, 2000, 4000, 6000, 8000].map((x) => [x, fmt(x === 1 ? 0 : x)]), titoloX: (i) => `per ${fmt(d[i][0])} ore l'anno almeno`, serie: [{ nome, colore: col, valori: d.map((p) => p[1]), area: true }], orizzontali: [{ v: taglia, nome: `cogeneratore, ${fmt(taglia)} kW` }] } });
    const sopra = (d, t) => { const i = d.findIndex((p) => p[1] < t); return i < 0 ? d[d.length - 1][0] : i === 0 ? 0 : d[i][0]; };
    dur("durata-el", v.durataEl, "Potenza elettrica richiesta, dall'ora più alta alla più bassa", r.Pel_n, "elettricità richiesta", S.el, `Per circa ${fmt(sopra(v.durataEl, r.Pel_n))} ore l'anno l'edificio chiede più della potenza della macchina.`);
    dur("durata-th", v.durataTh, "Calore richiesto, dall'ora più alta alla più bassa", r.Pth_n, "calore richiesto", S.th, `Per circa ${fmt(sopra(v.durataTh, r.Pth_n))} ore l'anno serve più calore di quello che la macchina può dare.`);
    const w = v.settimane[st.stagione], sett = { tipo: "linee", unita: "kW", dec: 0, x: [...Array(168).keys()], tacche: GIORNI.map((g, i) => [i * 24 + 12, g]), titoloX: (i) => `${GIORNI[Math.floor(i / 24)]}, ore ${i % 24}–${i % 24 + 1}` };
    out.push({ id: "settimana-el", scelta: true, titolo: `Settimana tipo dell'elettricità: ${st.stagione}`, testo: "Media di tutte le settimane della stagione, ora per ora.", D: { ...sett, serie: [{ nome: "richiesta", colore: S.rete, valori: w.el, tratto: "tratteggio" }, { nome: "prodotta dal cogeneratore", colore: S.el, valori: w.Pel, area: true }] } });
    out.push({ id: "settimana-th", titolo: `Settimana tipo del calore: ${st.stagione}`, testo: "Dove la linea piena sta sotto quella tratteggiata, il resto lo danno le caldaie.", D: { ...sett, serie: [{ nome: "richiesto", colore: S.cald, valori: w.th, tratto: "tratteggio" }, { nome: "utile dal cogeneratore", colore: S.th, valori: w.utile, area: true }, { nome: "buttato via", colore: S.quarta, valori: w.diss, tratto: "punti" }] } });
    const cs = v.cause.map((c, i) => ({ ...c, i })).filter((c) => c.ore > 0), top = [...cs].sort((a, b) => b.ore - a.ore)[0];
    out.push({ id: "limiti", titolo: "Che cosa limita il cogeneratore, ora per ora", testo: `La condizione più frequente è «${top.nome}»: ${fmt(top.ore)} ore l'anno.`, D: { ...mese, unita: "ore", pile: [{ serie: cs.map((_, i) => i) }], serie: cs.map((c) => sr(c.nome, COL_CAUSE[c.i], c.mesi)) } });
    const sc = ["base", "prudente", "favorevole", "a scelta"], tr = ["linea", "tratteggio", "punti", "tratteggio"];
    out.push({ id: "cassa", titolo: "Denaro speso e recuperato, anno per anno", testo: "Somma di spese e risparmi dall'inizio. Dove la linea passa lo zero l'impianto si è ripagato; i gradini sono le revisioni della macchina.", D: { tipo: "linee", unita: "€", dec: 0, x: [...Array(N + 1).keys()], tacche: [...Array(N + 1).keys()].filter((i) => i % (N > 12 ? 5 : 2) === 0).map((i) => [i, String(i)]), titoloX: (i) => (i ? `anno ${i}` : "all'inizio"),
      serie: r.scenari.map((s, i) => ({ nome: `scenario ${sc[i]}`, colore: [S.el, S.rete, S.th, S.imm][i], valori: s.cumulato.slice(0, N + 1), tratto: tr[i] })) } });
    const q = r.sensibilita, z = q.passi.indexOf(0), j = (x) => q.passi.indexOf(x), inv = r.InvTot;
    out.push({ id: "sensibilita", titolo: "Che cosa cambia di più il guadagno (VAN)", testo: "Ogni riga cambia un solo valore del 20 %, a funzionamento uguale.", D: { tipo: "tornado", unita: "€", dec: 0, base: r.VAN, voci: [{ nome: "Prezzo dell'elettricità", basso: q.VAN[j(-0.2)][z], alto: q.VAN[j(0.2)][z] }, { nome: "Prezzo del gas", basso: q.VAN[z][j(-0.2)], alto: q.VAN[z][j(0.2)] }, { nome: "Investimento", basso: r.VAN + 0.2 * inv, alto: r.VAN - 0.2 * inv }].map((x) => ({ ...x, testoBasso: "−20 %", testoAlto: "+20 %" })).sort((a, b) => Math.abs(b.alto - b.basso) - Math.abs(a.alto - a.basso)) } });
    if (st.taglie) {
      const t = st.taglie, et = t.map((x) => fmt(x.kWe)), iv = t.reduce((a, x, i) => (x.VAN > t[a].VAN ? i : a), 0), io = t.reduce((a, x, i) => (Math.abs(x.kWe - r.Pel_n) < Math.abs(t[a].kWe - r.Pel_n) ? i : a), 0);
      const T = { tipo: "barre", etichette: et, titoli: et.map((x) => `${x} kWe`) };
      out.push({ id: "taglie-van", titolo: "Guadagno (VAN) con taglie diverse", testo: "In basso la potenza elettrica in kW, con gli stessi rendimenti del modello scelto, senza accumulo né assorbitore.", D: { ...T, unita: "€", dec: 0, pile: [{ serie: [0] }], serie: [sr("VAN", S.el, t.map((x) => x.VAN))], segnate: [{ i: iv, testo: "guadagno più alto tra queste taglie", legenda: "guadagno più alto" }, ...(io !== iv ? [{ i: io, testo: "taglia scelta" }] : [])] } });
      out.push({ id: "taglie-ore", titolo: "Ore di lavoro equivalenti con taglie diverse", testo: "Una macchina più grande lavora meno ore.", D: { ...T, unita: "ore", dec: 0, pile: [{ serie: [0] }], serie: [sr("ore equivalenti", S.th, t.map((x) => x.ore_eq))] } });
    }
    return out;
  }
  function tabella(colonne, dati, titolo) {
    const t = window.EUGENIO_TABELLA_ORDINABILE.crea({ colonne: colonne.map(([chiave, tit, dec]) => (dec === undefined ? { chiave, titolo: tit } : { chiave, titolo: tit, tipo: "numero", formato: (v, r) => (typeof v === "string" ? v : fmt(v, r && r.decimali !== undefined ? r.decimali : dec)) })), righe: dati, didascalia: titolo, didascaliaNascosta: true, classe: "mensili" });
    const b = h("div", "tabella-scorre"); b.dataset.titolo = titolo; b.appendChild(t.elemento || t); return b;
  }
  const NOMI_IND = [["MIRR", "TIR modificato (MIRR)", "%", 1, "come il TIR, ma i guadagni si reinvestono al tasso di sconto: di solito è più realistico"], ["TIRprimaDebito", "TIR del progetto, prima del debito", "%", 1, "rendimento dell'impianto, senza l'effetto del prestito"], ["IndiceProfitto", "Indice di profitto", "€ per €", 2, "VAN diviso per l'investimento: serve a confrontare taglie diverse"],
    ["BeneficiCosti", "Rapporto benefici/costi", "", 2, "valori di oggi, prima del debito: conviene sopra 1"], ["RenditaAnnua", "Rendita annua equivalente", "€/anno", 0, "il VAN diviso in rate annue uguali"], ["ROI", "Guadagno totale (ROI)", "%", 0, "somma dei flussi divisa per l'investimento, senza sconto"], ["LLCR", "Copertura del debito su tutta la durata (LLCR)", "", 2, "flussi attesi negli anni del prestito, in valore di oggi, divisi per il debito"], ["DSCRmin", "Copertura minima della rata (DSCR)", "", 2, "flusso dell'anno peggiore diviso per la rata: sotto 1 non basta, anche per una revisione"]];
  function indicatori(r) {
    const o = [["Valore attuale netto (VAN)", r.VAN, "€", 0, `guadagno in ${valore("Durata")} anni in euro di oggi, tolto l'investimento`], ["Rendimento annuo (TIR o IRR)", fin(r.TIR) ? r.TIR * 100 : null, "%", 1, "il tasso che porterebbe il VAN a zero"], ["Tempo di ritorno (investimento diviso per il risparmio)", r.InvSuRisp, "anni", 1, "quello usato nel giudizio: risparmio del primo anno, senza sconto né revisioni"], ["Tempo di ritorno attualizzato", r.PBatt, "anni", 1, "con il tasso di sconto e le revisioni"], ["Costo dell'elettricità prodotta (LCOE)", r.LCOE, "€/MWh", 1, "tolto il gas di caldaia risparmiato: va confrontato con il prezzo che paghi"]];
    for (const [k, n, u, d, s] of NOMI_IND) { const x = r.indicatori && r.indicatori[k]; if (!fin(x) || (k === "TIRprimaDebito" && !r.Finanziamento)) continue; o.push([n, u === "%" ? x * 100 : x, u, d, s]); }
    return o;
  }
  const verificaCar = (r) => [["Rendimento globale", 100 * r.EtaGlob, "%", 1], ["Soglia del rendimento globale", 100 * valore("SogliaRendGlob"), "%", 0], ["Elettricità da cogenerazione", r.E_CHP, "MWh", 0], ["Quota dell'elettricità che conta come cogenerata", r.TotEel ? 100 * r.E_CHP / (r.TotEel / 1000) : null, "%", 1], ["Rendimento elettrico di riferimento", 100 * r.RefE, "%", 2], ["Rendimento termico di riferimento", 100 * r.RefH, "%", 1], ["Risparmio di energia primaria (PES)", 100 * r.PES, "%", 1], ["Soglia del PES", 100 * r.SogliaPES, "%", 0], ["Cogenerazione ad alto rendimento", r.CAR, "", 0], ["Risparmio riconosciuto (RISP)", r.RISP, "MWh", 0], ["Coefficiente K", r.Kcoef, "", 2], ["Certificati bianchi in un anno", r.CB, "TEE", 0], ["Loro valore", r.ValoreTEE, "€", 0]];
  const COSTI = [["Elettricità comprata", "C_ElPre", "C_ElPost"], ["Accisa sull'elettricità", "C_AccPre", "C_AccPost"], ["Gas delle caldaie", "C_GasPre", "C_GasPost"], ["Gas del cogeneratore", null, "C_GasCHPm"], ["Accisa sul gas del cogeneratore", null, "C_GasCHPa"], ["Manutenzione", null, "C_Man"], ["Olio", null, "C_Olio"], ["Avviamenti", null, "C_Avv"], ["Ventilatori del dissipatore", null, "C_Vent"], ["Adempimenti e conduzione", null, "C_Adempimenti"], ["CO₂", null, "C_CO2"], ["Ricavo dell'energia immessa", null, "R_Imm"], ["Certificati bianchi", null, "R_TEE"]];
  function tabelle() {
    const r = st.ris, out = [], m = r.vista.mesi, val = (l) => l.map(([voce, v, unita, decimali]) => ({ voce, valore: v, unita, decimali })), VV = [["voce", "Voce"], ["valore", "Valore", 2], ["unita", "Unità"]];
    out.push({ id: "car", titolo: "Verifica di alto rendimento (CAR)", colonne: VV, righe: val(verificaCar(r)), testo: `Regole: D.Lgs. 20/2007, Reg. (UE) 2015/2402, DM 4/8/2011 e DM 5/9/2011. ${r.EtaGlob < valore("SogliaRendGlob") ? "Sotto la soglia del rendimento globale conta come cogenerata solo l'elettricità legata al calore utile." : ""}` });
    out.push({ id: "mesi", titolo: "Bilancio di ogni mese (MWh)", colonne: [["mese", "Mese"], ["el", "Elettricità richiesta", 1], ["Pel", "Prodotta", 1], ["auto", "Usata", 1], ["imm", "Immessa", 1], ["prel", "Comprata", 1], ["th", "Calore richiesto", 1], ["utile", "Calore utile", 1], ["diss", "Buttato via", 1], ["caldaie", "Caldaie", 1], ["ore", "Ore acceso", 0]], righe: MESI_LUNGHI.map((x, i) => ({ mese: x, ...Object.fromEntries(Object.keys(m).map((k) => [k, m[k][i]])), ore: r.vista.ore[i] })) });
    out.push({ id: "costi", titolo: "Costi di un anno, prima e dopo (€)", colonne: [["voce", "Voce"], ["prima", "Oggi", 0], ["dopo", "Con il cogeneratore", 0]], righe: [...COSTI.map(([voce, a, b]) => ({ voce, prima: a ? r[a] : 0, dopo: r[b] })).filter((x) => Math.abs(x.prima) + Math.abs(x.dopo || 0) > 0.5), { voce: "Totale", prima: r.C_Pre, dopo: r.C_Post }], testo: "I ricavi hanno il segno meno. L'IVA è compresa se non la recuperi." });
    out.push({ id: "indicatori", titolo: "Indicatori economici", colonne: VV, righe: val(indicatori(r)), spiega: indicatori(r).map((x) => [x[0], x[4]]) });
    out.push({ id: "scenari", titolo: "Con altri tassi e altri prezzi", colonne: [["nome", "Scenario"], ["tasso", "Tasso reale (%)", 1], ["el", "Elettricità (%/anno)", 1], ["gas", "Gas (%/anno)", 1], ["VAN", "VAN (€)", 0], ["TIR", "TIR (%)", 1], ["PB", "Rientro (anni)", 1]], righe: r.scenari.map((s, i) => ({ nome: ["base", "prudente", "favorevole", "a scelta"][i], tasso: 100 * valore(`Tasso${i ? i + 1 : ""}`), el: 100 * valore(`CrescEl${i ? i + 1 : ""}`), gas: 100 * valore(`CrescGas${i ? i + 1 : ""}`), VAN: s.VAN, TIR: fin(s.TIR) ? 100 * s.TIR : null, PB: s.PBatt })) });
    if (r.scenariFermo) out.push({ id: "fermi", titolo: "Se la macchina si ferma di più", colonne: [["nome", "Caso"], ["risparmio", "Risparmio annuo (€)", 0], ["VAN", "VAN (€)", 0]], righe: r.scenariFermo.map((x) => ({ nome: `pronta il ${fmt(100 * x.disponibilita)} % del tempo${x.annoFermo ? `, fuori uso dopo ${x.annoFermo} anni` : ""}`, risparmio: x.risparmio, VAN: x.VAN })) });
    if (r.forbice) { const f = r.forbice, x = [["prezzi di oggi", r.Risparmio, r.VAN], [`elettricità ${pct(f.VarEl, 0)}, gas +${pct(f.VarGas, 0)}`, f.funzionamentoFisso.risparmio, f.funzionamentoFisso.VAN]]; if (f.regolazioneCambia) x.push(["come sopra, cambiando la regolazione", f.regolazioneRifatta.risparmio, f.regolazioneRifatta.VAN]); out.push({ id: "forbice", titolo: "Se l'elettricità scende e il gas sale", colonne: [["nome", "Caso"], ["risparmio", "Risparmio annuo (€)", 0], ["VAN", "VAN (€)", 0]], righe: x.map(([nome, risparmio, VAN]) => ({ nome, risparmio, VAN })) }); }
    if (r.costoMarginale) out.push({ id: "marginale", titolo: "Quanto costa produrre e quanto fa risparmiare un kWh (€/kWh)", colonne: [["mese", "Mese"], ...FASCE.map((f, j) => [`p${j}`, `${f}: costo`, 3]), ...FASCE.map((f, j) => [`e${j}`, `${f}: valore`, 3])], righe: MESI_LUNGHI.map((x, i) => ({ mese: x, ...Object.fromEntries([0, 1, 2].flatMap((j) => [[`p${j}`, r.costoMarginale.kWhProdotto[i][j]], [`e${j}`, r.costoMarginale.prezzoEvitato[i][j]]])) })), testo: "Costo del kWh prodotto, tolto il gas di caldaia risparmiato. Dove il costo supera il valore conviene tenere spenta la macchina." });
    if (r.esistente) out.push({ id: "esistente", titolo: "Il cogeneratore che c'è già: tenerlo, revisionarlo o toglierlo", colonne: [["scelta", "Scelta"], ["VAN", "VAN (€)", 0], ["anni", "Anni di vita", 1]], righe: r.esistente });
    const T = [["kWe", "Potenza (kWe)", 0], ["ore_eq", "Ore equivalenti", 0], ["E", "Elettricità (MWh)", 0], ["H", "Calore utile (MWh)", 0], ["pdiss", "Buttato via (%)", 0], ["PES", "PES (%)", 1], ["CAR", "CAR"], ["risparmio", "Risparmio (€/anno)", 0], ["invest", "Investimento (€)", 0], ["VAN", "VAN (€)", 0], ["PB", "Rientro (anni)", 1]], conv = (x) => ({ ...x, PES: 100 * x.PES, pdiss: x.H + x.diss > 0 ? 100 * x.diss / (x.H + x.diss) : 0 });
    if (st.taglie) out.push({ id: "taglie", titolo: "Confronto fra taglie", colonne: T, righe: st.taglie.map(conv) });
    if (st.conf) out.push({ id: "modelli", titolo: "Confronto fra modelli", colonne: [["modello", "Modello"], ...T], righe: st.conf.map(conv).sort((a, b) => b.VAN - a.VAN), testo: "Tutti con gli stessi costi indicativi per taglia, così si vede la differenza tra le macchine e non tra i preventivi. Tocca un titolo per ordinare. L'elenco non comprende tutte le marche.", lunga: true });
    return out;
  }
  function targaPrudente(r) {
    const RR = [["Risparmio annuo (€)", "Risparmio", 0], ["VAN (€)", "VAN", 0], ["Tempo di ritorno (anni)", "InvSuRisp", 1], ["Ore equivalenti", "OreEq", 0], ["Calore utile (MWh)", "TotUtile", 0, 1e-3], ["PES (%)", "PES", 1, 100], ["Alto rendimento (CAR)", "CAR", 0], ["CO₂ rispetto alle termoelettriche (t/anno)", "CO2termo", 0]];
    return RR.map(([voce, k, decimali, f = 1]) => ({ voce, targa: typeof r.targa[k] === "number" ? r.targa[k] * f : r.targa[k], prudente: typeof r.prudente[k] === "number" ? r.prudente[k] * f : r.prudente[k], decimali }));
  }
  // sotto la soglia del rendimento globale la norma conta solo una parte dell'energia: il PES può salire anche se la macchina va peggio
  const notaPes = (r) => (r.prudente.PES > r.targa.PES && r.prudente.EtaGlob < valore("SogliaRendGlob") ? `Il PES prudente è più alto solo per una regola di calcolo: con un rendimento globale del ${pct(r.prudente.EtaGlob)}, sotto il ${pct(valore("SogliaRendGlob"), 0)}, la verifica considera solo la parte di energia legata al calore utile.` : "");
  function bloccoTarga(b) {
    const r = st.ris, box = b.querySelector(".chp-targa") || b.appendChild(h("div", "chp-targa")); box.replaceChildren(h("p", "aiuto", "A sinistra i dati di targa, a destra lo stesso impianto con tre prudenze insieme. Il vero sta di solito nel mezzo. Accendi quelle che vuoi usare in tutti i risultati."));
    const u = h("div", "chp-interruttori"); r.prudente.voci.forEach((v) => { const l = h("label", "casella"), e = h("input"); e.type = "checkbox"; e.checked = valore(v.campo) === "Sì"; e.dataset.correzione = v.campo; e.addEventListener("change", () => imposta(v.campo, e.checked ? "Sì" : "No")); l.append(e, ` ${v.titolo} `, h("small", null, `(da sola: VAN ${v.VAN > 0 ? "+" : ""}${euro(v.VAN)})`)); u.appendChild(l); });
    box.append(tabella([["voce", "Voce"], ["targa", "Di targa", 0], ["prudente", "Prudente", 0]], targaPrudente(r), "Di targa e prudente"), ...(notaPes(r) ? [h("p", "aiuto", notaPes(r))] : []), u);
  }
  const PAROLA = { verde: "bene", giallo: "attenzione", rosso: "problema", info: "da sapere" }, ORDINE = { rosso: 0, giallo: 1, verde: 2, info: 3 };
  function semafori(lista) {
    const u = h("ul", "chp-semafori"); [...lista].sort((a, b) => ORDINE[a.livello] - ORDINE[b.livello]).forEach((x) => { const li = h("li", `liv-${x.livello}`); li.append(h("span", "chp-luce", PAROLA[x.livello]), h("b", null, x.titolo), h("p", null, x.testo)); if (x.campo && st.per.has(x.campo)) li.appendChild(bottone("vai al valore", () => vaiAlCampo(x.campo), "fv-ripristina")); u.appendChild(li); }); return u;
  }
  function disegnaRisultati() {
    const box = $("chp-risultati"); richiesta($("chp-manca"), mancano());
    if (!st.ris) { box.replaceChildren(h("p", "aiuto", st.atteso ? "Calcolo…" : "Mancano dei dati: li trovi qui sopra.")); return; }
    const lista = grafici(), tab = tabelle(), vecchi = new Map([...box.querySelectorAll("[data-blocco]")].map((x) => [x.dataset.blocco, x])), nodi = [];
    const blocco = (id, crea) => { let b = vecchi.get(id); if (!b) { b = h("section", "fv-blocco"); b.dataset.blocco = id; crea(b); } nodi.push(b); return b; };
    blocco("cifre", (b) => b.append(h("h2", null, "Risultati"), h("div", "cifre"))).querySelector(".cifre").replaceChildren(...cifre(true));
    bloccoTarga(blocco("targa", (b) => b.append(h("h3", null, "Di targa e prudente"))));
    { const b = blocco("semafori", (x) => x.append(h("h3", null, "Che cosa va bene e che cosa no"), h("div"))); b.lastChild.replaceChildren(semafori(st.ris.semafori)); }
    const nt = (t) => { const b = blocco(`t-${t.id}`, (x) => x.append(h("h3"), h("div", "fv-tab"), h("p", "aiuto"))); b.querySelector("h3").textContent = t.titolo; const q = b.querySelector(".fv-tab"); q.classList.toggle("chp-lunga", !!t.lunga); q.replaceChildren(tabella(t.colonne, t.righe, t.titolo)); b.querySelector(":scope > p.aiuto").textContent = t.testo || ""; if (t.spiega && !b.querySelector(".fv-spiega")) { const d = h("details", "fv-spiega"), u = h("ul"); t.spiega.forEach(([a, s]) => { const li = h("li"); li.append(h("b", null, a), `: ${s}.`); u.appendChild(li); }); d.append(h("summary", null, "Che cosa dicono"), u); b.appendChild(d); } };
    const car = tab.find((t) => t.id === "car"); nt(car);
    for (const g of lista) { const b = blocco(`g-${g.id}`, (x) => { x.append(h("h3")); if (g.scelta) { const d = h("div", "fv-scelta-grafico"), l = scelta("Stagione", Object.keys(st.ris.vista.settimane).map((k) => [k, k]), st.stagione, (v) => { st.stagione = v; disegnaRisultati(); }); d.appendChild(l); x.appendChild(d); } x.append(h("div", "fv-tela"), h("p", "aiuto")); }); b.querySelector("h3").textContent = g.titolo; g.b = b; }
    if (!st.conf) blocco("attesa", (b) => b.append(h("p", "aiuto", "Confronto taglie e modelli…")));
    tab.filter((t) => t !== car).forEach(nt);
    if (box.children.length !== nodi.length || nodi.some((n, i) => box.children[i] !== n)) box.replaceChildren(...nodi);      // chi muove un comando non perde il fuoco
    for (const g of lista) { G.mostra(g.b.querySelector(".fv-tela"), g.titolo, g.D, { nomeFile: `chp-${g.id}` }); g.b.querySelector(":scope > p.aiuto").textContent = g.testo; }
  }

  // ================================================================== 4. sintesi e download
  const ipotesi = () => [...st.per.values()].filter((c) => c.attivo !== false && !NEL_WIDGET.has(c.id) && pieno(valore(c.id)) && (cambiato(c.id) || ["Comune", "Anno", "CatElettrico", "CatTermico", "EtaCaldaie", "PCI", "RegimeScelto", "Durata", "Tasso", "IVAdet", "PrezzoTEE", "UsaRendReali", "UsaMonostadio", "UsaCaldaieCHP"].includes(c.id)) && !["ElFattMF", "GasFattM"].includes(c.id))
    .map((c) => ({ voce: c.etichetta, valore: leggibile(c, valore(c.id)), unita: c.tipo === "percentuale" || c.tipo === "si_no" ? "" : c.unita || "", origine: st.origini[c.id] ? `${st.origini[c.id].fonte}${st.origini[c.id].data ? `, ${st.origini[c.id].data}` : ""}` : cambiato(c.id) ? "scritto da te" : uguali(base(c), c.predefinito) ? "predefinito" : "ricavato dal comune o dai tuoi dati" }));
  const daVerificare = () => [...st.per.values()].filter((c) => c.attivo !== false && c.stato === "da verificare" && !cambiato(c.id) && pieno(valore(c.id)) && c.gruppo < 18);
  function fonti() {
    const m = new Map(), u = (testo, url = null) => m.set(testo, { testo, url });
    if (st.gradi) u("Gradi giorno: ERA5 ed ERA5-Land (Copernicus) tramite Open-Meteo.com, elaborati da EuGEnio, CC BY 4.0", "https://open-meteo.com/");
    const j = st.modelliJson.modelli.find((x) => x.nome === valore("ModelloScelto")), f = j && st.modelliJson.fonti.find((x) => x.id === j.fonte); if (f) u(`Dati del cogeneratore: ${f.titolo}`, f.indirizzo); else if (modello()) u(modello().nota || "Macchina generica");
    for (const id in st.origini) u(`${st.per.get(id).etichetta}: ${st.origini[id].fonte}${st.origini[id].data ? `, ${st.origini[id].data}` : ""}`);
    if (st.gme.el || st.gme.gas) u("Prezzi di mercato: file caricato dall'utente, non distribuito da EuGEnio");
    u("Emissioni e fattori: ISPRA, Rapporto 430/2026, tab. 1.7 e 1.8"); for (const [re, nome] of [[/2015\/2402/, "Reg. delegato (UE) 2015/2402, come modificato dal 2023/2104"], [/^D\.?Lgs\.? 20\/2007/, "D.Lgs. 20/2007"], [/^DM 4\/8\/2011/, "DM 4 agosto 2011"], [/^DM 5\/9\/2011/, "DM 5 settembre 2011"], [/^D\.?Lgs\.? 504\/1995/, "D.Lgs. 504/1995 (accise)"], [/^DPR 633\/1972/, "DPR 633/1972 (IVA)"]]) { const p = st.norme.parametri.find((x) => x.url && re.test(x.atto)); if (p) u(nome, p.url); }
    return [...m.values()];
  }
  const NOTA_ALTRE = "Elettricità dalle centrali termoelettriche: 0,3665 kg di CO₂ per kWh (ISPRA).";
  function sintesi() {
    const r = st.ris, g = $("chp-giudizio"); for (const b of document.querySelectorAll("#chp-excel, #chp-scarica-scheda button, #chp-scarica-dati button")) b.disabled = !r;
    if (!r) { g.replaceChildren(h("p", "aiuto", st.atteso ? "Calcolo…" : "Il giudizio si scrive da solo quando ci sono tutti i dati.")); richiesta(g.appendChild(h("div", "messaggio attenzione")), mancano()); $("chp-cifre").replaceChildren(); $("chp-avvisi").replaceChildren(); } else {
      const x = r.giudizio, d = h("div", `chp-verdetto ${x.classe.replace(/ /g, "-")}`); d.append(h("span", null, "Giudizio"), h("b", null, x.classe)); const u = h("ul"); x.motivi.forEach((t) => u.appendChild(h("li", null, t))); const u2 = h("ul"); x.cambia.forEach((t) => u2.appendChild(h("li", null, t)));
      g.replaceChildren(d, u, h("h3", null, "Che cosa lo cambierebbe"), u2, h("p", "aiuto", `Regola: «conviene» se il guadagno (VAN) è positivo anche nello scenario prudente e con le tre prudenze, il rientro sta entro ${fmt(valore("RitornoMax"))} anni e nessun avviso è rosso; «non conviene» se il guadagno è negativo; altrimenti «da approfondire».`));
      $("chp-cifre").replaceChildren(...cifre(true)); $("chp-avvisi").replaceChildren(semafori(r.semafori.filter((y) => y.livello !== "verde")));
    }
    const v = daVerificare(); $("chp-ipotesi").replaceChildren(tabella([["voce", "Voce"], ["valore", "Valore"], ["unita", "Unità"], ["origine", "Da dove viene"]], ipotesi(), "Ipotesi principali"));
    $("chp-da-verificare").replaceChildren(h("p", "aiuto", `${v.length} valori hanno una fonte non riletta sull'atto o un'interpretazione aperta: controllali per il tuo caso.`), tabella([["voce", "Voce"], ["valore", "Valore usato"], ["unita", "Unità"], ["nota", "Nota"]], v.map((c) => ({ voce: c.etichetta, valore: leggibile(c, valore(c.id)), unita: c.tipo === "percentuale" ? "" : c.unita || "", nota: c.nota || "" })), "Valori da verificare"));
    $("chp-fonti").replaceChildren(...fonti().map((f) => { const li = h("li"); if (f.url) { const a = h("a", null, f.testo); a.href = f.url; a.target = "_blank"; a.rel = "noopener"; li.appendChild(a); } else li.textContent = f.testo; return li; }));
  }
  const nomeFile = () => `eugenio_chp_autoconsumo${st.comune ? `_${semplice(st.comune.nome)}` : ""}_${new Date().toISOString().slice(0, 10)}`;
  const compilato = () => `Compilato il ${new Date().toLocaleDateString("it-IT")} con eugenio.statocritico.it/chp-autoconsumo.html`;

  // ---- Excel: celle dal catalogo (campi.excel); i valori sono quelli usati davvero nel calcolo
  function ingressiExcel() {
    const altro = st.gme.el && st.gme.el.serie && st.gme.el.anno !== anno(), v = conPrezzi(valoriTutti(), altro, false), s = serie(), n = (x, k) => (x ? Array.from({ length: k }, (_, i) => (fin(x[i]) ? x[i] : null)) : null);
    for (const c of st.per.values()) if (c.tipo === "data" && v[c.id]) v[c.id] = Math.round((Date.parse(`${v[c.id]}T00:00:00Z`) - Date.UTC(1899, 11, 30)) / 864e5);
    return { valori: v, serie: { ElMis: n(s.ElMis, 8784), GasGiorno: n(s.GasGiorno, 366), GradiGiorno: n(s.GradiGiorno, 366), PrezzoZonaleOra: altro ? null : n(s.PrezzoZonaleOra, 8784)      /* il foglio ha un solo calendario */, PrezzoGasGiorno: n(s.PrezzoGasGiorno, 366) } };
  }
  async function creaExcel() {
    const r = await fetch(`strumenti/CHP_autoconsumo.xlsx${V}`); if (!r.ok) throw new Error(`il modello non si scarica (${r.status}): riprova tra poco`);
    if (!st.cat.excel) throw new Error("il modello non è ancora disponibile");
    const { vista, giudizio, semafori: _s, ...leggero } = st.ris;
    return window.EUGENIO_XLSX.scarica({ modello: await r.arrayBuffer(), campi: st.cat.excel, ingressi: ingressiExcel(), risultati: JSON.parse(JSON.stringify(leggero)), testi: { compilato: compilato(), c_compilato: compilato(), fonti: fonti().map((f) => f.testo).join("; ") } });
  }
  const occupato = async (b, idm, inizio, fai) => { b.disabled = true; b.setAttribute("aria-busy", "true"); messaggio(idm, inizio); try { messaggio(idm, await fai()); } catch (e) { console.error(e); messaggio(idm, `File non preparato: ${e.message}.`, true); } finally { b.disabled = !st.ris; b.removeAttribute("aria-busy"); } };
  $("chp-excel").addEventListener("click", (e) => occupato(e.currentTarget, "chp-messaggio-excel", "Preparo il foglio…", async () => {
    const byte = await creaExcel(), nome = `${nomeFile()}.xlsx`, solo = [...st.per.values()].filter((c) => c.solo_pagina && cambiato(c.id)); G.salva(new Blob([byte], { type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" }), nome);
    return `Download avviato: ${nome} (${fmt(byte.length / 1e6, 1)} MB).${solo.length ? ` Attenzione: nel foglio non contano ${solo.map((c) => `«${c.etichetta}»`).join(", ")}, quindi i suoi risultati saranno diversi da questi.` : ""}`;
  }));

  // ---- scheda e dati: stesso documento per PDF, Word, Excel, ODS e CSV
  async function documento({ immagini = false, tutto = false } = {}) {
    const r = st.ris, x = r.giudizio, cv = (l) => l.map(([nome, v, unita, decimali]) => ({ nome, valore: v === undefined || (typeof v === "number" && !fin(v)) ? null : v, unita, decimali })), blocchi = [];
    blocchi.push(...(st.origini.PrezzoAcqF && /inventato/.test(st.origini.PrezzoAcqF.fonte) ? [{ tipo: "avvertenza", testo: "DATI INVENTATI: consumi, prezzi e macchina di prova, non di un edificio vero." }] : []), { tipo: "paragrafo", testo: `Giudizio: ${x.classe}.`, forte: true }, { tipo: "elenco", voci: x.motivi }, { tipo: "avvertenza", testo: "Pagina sperimentale: stima da non usare al posto di un progetto o di un preventivo." });
    const sezioni = [{ titolo: "Sintesi", blocchi: [...blocchi, { tipo: "chiave_valore", voci: cv([["Cogeneratore", valore("ModelloScelto"), ""], ["Potenza elettrica", r.Pel_n, "kW", 0], ["Potenza termica", r.Pth_n, "kW", 0], ["Ore di lavoro equivalenti", r.OreEq, "h", 0], ["Elettricità prodotta", r.TotEel / 1000, "MWh", 0], ["di cui usata nell'edificio", r.TotAuto / 1000, "MWh", 0], ["Calore utile", r.TotUtile / 1000, "MWh", 0], ["Calore buttato via", r.TotDissip / 1000, "MWh", 0], ["Risparmio annuo", r.Risparmio, "€", 0], ["Investimento", r.InvTot, "€", 0], ["CO₂ evitata rispetto alle centrali termoelettriche", -r.CO2termo, "t/anno", 0], ...indicatori(r).map((q) => q.slice(0, 4))]) }, { tipo: "paragrafo", testo: NOTA_ALTRE }] }];
    const T = (t) => ({ titolo: t.titolo, blocchi: [{ tipo: "tabella", intestazioni: t.colonne.map((c) => c[1]), decimali: t.colonne.map((c) => c[2]), righe: t.righe.map((q) => t.colonne.map(([k], i) => { const v = q[k]; return v === undefined || (typeof v === "number" && !fin(v)) ? null : q.decimali !== undefined && typeof v === "number" && i ? (tutto ? +v.toFixed(q.decimali) : fmt(v, q.decimali)) : v; })) }, ...(t.testo ? [{ tipo: "paragrafo", testo: t.testo }] : [])] });
    sezioni.push(T({ titolo: "Di targa e prudente", colonne: [["voce", "Voce"], ["targa", "Di targa"], ["prudente", "Prudente"]], righe: targaPrudente(r), testo: `Prudente: ${r.prudente.voci.map((v) => v.titolo.toLowerCase()).join("; ")}. ${notaPes(r)}`.trim() }), { titolo: "Che cosa cambierebbe il giudizio", blocchi: [{ tipo: "elenco", voci: x.cambia }] });
    const av = r.semafori.filter((y) => y.livello !== "verde").sort((a, b) => ORDINE[a.livello] - ORDINE[b.livello]); if (av.length) sezioni.push({ titolo: "Avvisi", blocchi: [{ tipo: "elenco", voci: av.map((y) => `${PAROLA[y.livello]} – ${y.titolo}: ${y.testo}`) }] });
    if (immagini) { const im = []; for (const g of grafici().filter((y) => tutto || !["settimana-th", "taglie-ore"].includes(y.id))) { const b = await G.immagine(g.D, g.titolo, "jpeg", { larghezza: 900, altezza: g.D.tipo === "tornado" ? 160 : 320, scala: 1.5, fonte: false }); im.push({ tipo: "immagine", didascalia: g.titolo, jpeg: { byte: new Uint8Array(await b.arrayBuffer()), larghezza: b.larghezza, altezza: b.altezza } }); if (g.testo) im.push({ tipo: "paragrafo", testo: g.testo }); } sezioni.push({ titolo: "Grafici", blocchi: im }); }
    for (const t of tabelle()) if (tutto || ["car", "mesi", "costi", "scenari", "taglie"].includes(t.id)) sezioni.push(T(t));
    sezioni.push({ titolo: "Ipotesi principali", blocchi: [{ tipo: "tabella", intestazioni: ["Voce", "Valore", "Da dove viene"], righe: ipotesi().map((q) => [q.voce, `${q.valore}${q.unita && !/^(anno|[–-])$/.test(q.unita) ? ` ${q.unita}` : ""}`, q.origine]) }] });
    const v = daVerificare().filter((c) => !c.matrice); if (v.length) sezioni.push({ titolo: "Valori da verificare", blocchi: [{ tipo: "tabella", intestazioni: ["Voce", "Valore usato"], righe: v.map((c) => [c.etichetta, `${leggibile(c, valore(c.id))}${c.tipo === "percentuale" || !c.unita || c.unita === "–" ? "" : ` ${c.unita}`}`]) }] });
    return { titolo: tutto ? "Calcolo CHP in autoconsumo" : "Scheda di fattibilità di un cogeneratore", sottotitolo: [valore("NomeProgetto"), st.comune ? `${st.comune.nome} (${st.comune.prov})` : null, `${fmt(r.Pel_n)} kW elettrici`, `consumi del ${anno()}`].filter(Boolean).join(", "), sezioni, fonti: fonti() };
  }
  const cella = (v) => { const s = v === null || v === undefined ? "" : typeof v === "number" ? String(+v.toFixed(6)).replace(".", ",") : String(v); return /[;"\n]/.test(s) || /^[=+@]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s; };
  const testaCsv = () => `${window.EUGENIO_DOCUMENTI.CITA} (CC BY 4.0), dati estratti il ${new Date().toLocaleDateString("it-IT")}`, foglioCsv = (r) => new Blob(["\ufeff" + r.join("\r\n") + "\r\n"], { type: "text/csv;charset=utf-8" });
  function csv(doc) {
    const r = [testaCsv()];
    for (const s of doc.sezioni) for (const b of s.blocchi) { if (b.tipo === "chiave_valore") r.push("", s.titolo, "Voce;Valore;Unità", ...b.voci.map((v) => [v.nome, v.valore, v.unita].map(cella).join(";"))); if (b.tipo === "tabella") r.push("", cella(s.titolo), b.intestazioni.map(cella).join(";"), ...b.righe.map((x) => x.map(cella).join(";"))); if (b.tipo === "elenco") r.push("", s.titolo, ...b.voci.map(cella)); }
    r.push("", "Fonti", ...doc.fonti.map((f) => cella(`${f.testo}${f.url ? ` – ${f.url}` : ""}`))); return foglioCsv(r);
  }
  const ore = () => new Promise((ok, ko) => { const id = `ore${Date.now()}`; richieste.set(id, (r) => (r ? ok(r) : ko(new Error("ricalcola e riprova")))); manda({ tipo: "ore", id }); });
  const FORMATI = {
    scheda: { titolo: "Scheda di fattibilità:", voci: { "scheda-pdf": ["PDF", "_scheda.pdf", "application/pdf", async (ff) => window.EUGENIO_DOCUMENTI.pdf(ff, await documento({ immagini: true }))], "scheda-docx": ["Word", "_scheda.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document", async (ff) => window.EUGENIO_CHP_WORD.docx(ff, await documento({ immagini: true }))] } },
    dati: { titolo: "Tutti i risultati:", voci: { csv: ["CSV", "_risultati.csv", "text/csv", async () => csv(await documento({ tutto: true }))], xlsx: ["Excel", "_risultati.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", async (ff) => window.EUGENIO_DOCUMENTI.xlsx(ff, await documento({ tutto: true }))], ods: ["ODS", "_risultati.ods", "application/vnd.oasis.opendocument.spreadsheet", async (ff) => window.EUGENIO_DOCUMENTI.ods(ff, await documento({ tutto: true }))],
      ore: ["CSV delle ore", "_ore.csv", "text/csv", async () => foglioCsv([testaCsv(), ...(await ore()).map((r) => r.map(cella).join(";"))])], immagini: ["Immagini", "_immagini.zip", "application/zip", async (ff) => { const f = {}; for (const g of grafici()) f[`chp-${g.id}.png`] = new Uint8Array(await (await G.immagine(g.D, g.titolo, "png", g.D.tipo === "tornado" ? { altezza: 180 } : {})).arrayBuffer()); return ff.zipSync(f, { level: 0 }); }] } } };
  for (const [k, g] of Object.entries(FORMATI)) { const box = $(`chp-scarica-${k}`); box.appendChild(h("span", "scarica-titolo", g.titolo));
    for (const [id, [nome, coda, mime, fai]] of Object.entries(g.voci)) { const b = bottone(nome, () => occupato(b, "chp-messaggio-dati", `Preparo il file ${nome}…`, async () => { const x = await fai(await window.EUGENIO_XLSX.fflate()), file = `${nomeFile()}${coda}`; G.salva(x instanceof Blob ? x : new Blob([x], { type: mime }), file); return `Download avviato: ${file}.`; }), "bottone secondario"); b.dataset.formato = id; box.appendChild(b); } }

  // ================================================================== collegamento
  // ?valori=id*valore*id*valore…; tabelle con le celle separate da _. Solo ciò che differisce dai predefiniti, mai i consumi.
  const pulito = (v) => String(v).replace(/[*_]/g, " ");
  const scriviValori = () => Object.entries(st.valori).filter(([id]) => st.per.has(id) && !NON_NEL_COLLEGAMENTO.has(id) && !/invent/.test((st.origini[id] || {}).fonte || "")).map(([id, v]) => `${id}*${Array.isArray(v) ? v.flat().map((x) => (x === null ? "" : typeof x === "string" ? pulito(x) : x)).join("_") : typeof v === "string" ? pulito(v) : v}`).join("*");
  function leggiValori(t) {
    const p = String(t || "").split("*");
    for (let i = 0; i + 1 < p.length; i += 2) {
      const c = st.per.get(p[i]), s = p[i + 1]; if (!c || NON_NEL_COLLEGAMENTO.has(c.id) || c.attivo === false || s === "") continue;
      const uno = (x) => { if (x === "") return null; if (["elenco", "si_no"].includes(c.tipo)) { const e = c.id === "ModelloScelto" ? Object.keys(DB()) : elenco(c), k = e.find((y) => pulito(y) === x); return k === undefined ? undefined : k; } if (c.tipo === "data") return /^\d{4}-\d{2}-\d{2}$/.test(x) ? x : undefined; if (c.tipo === "testo") return x.slice(0, 120); const n = +x; return fin(n) && !controlla(c, n) ? n : undefined; };
      if (c.righe * c.colonne > 1 || c.matrice) { const q = s.split("_").map(uno); if (q.length !== c.righe * c.colonne || q.includes(undefined)) continue; st.valori[c.id] = [...Array(c.righe).keys()].map((r) => q.slice(r * c.colonne, (r + 1) * c.colonne)); } else { const v = uno(s); if (v !== undefined && v !== null) st.valori[c.id] = v; }
    }
  }
  if (COL) COL.registra({ chiavi: ["comune", "valori"], principali: ["comune", "valori"], pronto: () => st.pronto, leggi: () => (st.pronto ? { comune: st.istat, valori: scriviValori() || null } : null),
    async applica(p) { if (!st.cat) return; leggiValori(p.get("valori")); mostraTutti(); segni(); const i = p.get("comune"), c = i && await window.EUGENIO_SCELTA_COMUNE.trova(i).catch(() => null); if (c) await scegli(c); calcola(); } });

  // ================================================================== avvio
  const schede = window.EUGENIO_SCHEDE.crea($("schede"), { suCambio: (n) => { $("lato-luogo").hidden = n !== "dati"; $("lato-cifre").hidden = n === "dati"; if (st.pronto) tutto(); } });
  document.querySelectorAll("[data-vai]").forEach((b) => b.addEventListener("click", () => { schede.scegli(b.dataset.vai, { fuoco: true }); $("schede").scrollIntoView({ block: "nearest" }); }));
  const campo = window.EUGENIO_SCELTA_COMUNE.attacca($("chp-comune"), { suScelta: scegli });
  E.suRegione = () => mappe.vai(E.regione).catch(erroreMappa); mappe.vai(E.regione).catch(erroreMappa);
  $("chp-mostra").addEventListener("change", filtra); $("chp-esempio").addEventListener("click", esempio);
  $("chp-apri-tutti").addEventListener("click", (e) => { const d = [...document.querySelectorAll("#chp-gruppi .fv-gruppo:not([hidden])")], apri = d.some((x) => !x.open); d.forEach((x) => { x.open = apri; }); e.target.textContent = apri ? "Chiudi tutti i gruppi" : "Apri tutti i gruppi"; });
  $("chp-azzera").addEventListener("click", () => { const tieni = Object.fromEntries(["ElFattMF", "GasFattM"].filter((k) => k in st.valori).map((k) => [k, st.valori[k]])); st.valori = tieni; st.origini = {}; st.errori.clear(); st.costiStimati = null; mostraTutti(); segni(); programma(); if (COL) COL.aggiorna(); });
  function schedaDati() {
    const luogo = $("chp-luogo-campi"); for (const id of ["TipoSoggetto", "CHPesistente", "Anno"]) { const c = st.per.get(id); if (!c) continue; const l = h("label", null, `${c.etichetta} `), v = controllo(c); l.htmlFor = v.id; l.appendChild(v.nodo); luogo.appendChild(l); }
    const e = $("chp-edificio"); elenco(st.per.get("CatElettrico")).filter((x) => !/^pers \d/.test(x)).forEach((x) => e.append(new Option(x, x))); e.addEventListener("change", () => { for (const id of ["CatTermico", "CatElettrico", "CatFrigo"]) imposta(id, e.value); }); aggiungiVista("CatElettrico", { mostra: () => { e.value = valore("CatElettrico"); } }); e.value = valore("CatElettrico");
    carEl = caricatore($("chp-curva-el"), { id: "el", testo: "Carica la curva elettrica", accetta: ".csv,.txt,.xlsx,.ods", leggi: leggiEl, togli: () => { st.el = null; } });
    carGas = caricatore($("chp-curva-gas"), { id: "gas", testo: "Carica il file del gas", accetta: ".csv,.txt", leggi: leggiGas, togli: () => { st.gas = null; } });
    carGme = caricatore($("chp-gme"), { id: "gme", testo: "Carica i prezzi scaricati dal GME", accetta: ".csv,.txt,.xlsx,.xml,.zip", leggi: leggiGme, togli: () => {}, multiplo: true });
    const r = h("div", "riga-campi"); for (const id of ["CostoVendita", "GasSpread"]) { const c = st.per.get(id); if (!c) continue; const l = h("label", null, `${c.etichetta} (${c.unita}) `), v = controllo(c); l.htmlFor = v.id; l.appendChild(v.nodo); r.appendChild(l); } $("chp-gme").appendChild(r);
    const t = st.cat.tabelle.find((x) => x.id === "consumi_mese"), sup = bottone("Leggi le bollette da un CSV", () => fb.click()), fb = h("input"); fb.type = "file"; fb.hidden = true; fb.accept = ".csv,.txt"; fb.id = "file-bollette";
    fb.addEventListener("change", async () => { const f = fb.files[0]; fb.value = ""; if (!f) return; try { const x = K.leggiMesiFasce(await testoFile(f)); st.valori.ElFattMF = x.mesiFasce; if (x.gas) st.valori.GasFattM = x.gas.map((y) => [y]); if (x.anno && !anno()) st.valori.Anno = x.anno; msg.textContent = x.avvisi.join(" "); msg.classList.remove("errore"); } catch (er) { msg.textContent = `File non letto: ${er.message}.`; msg.classList.add("errore"); } dopoFile(); });
    const msg = h("div", "messaggio"); msg.setAttribute("role", "status"); $("chp-bollette").append(griglia(t, t.colonne.map((c) => st.per.get(c.id)), { didascalia: "Consumi dei dodici mesi" }), h("p", "aiuto", "Puoi incollare un blocco di celle da Excel. Con la curva caricata le bollette elettriche si riempiono da sole e servono solo per le ore mancanti. Il freddo serve solo con un assorbitore."), sup, fb, msg);
  }
  const json = (u) => fetch(`${u}${V}`).then((r) => { if (!r.ok) throw new Error(`${u}: ${r.status}`); return r.json(); });
  Promise.all([json("dati/chp/campi.json"), json("dati/chp/parametri_chp.json"), json("dati/chp/modelli.json").catch(() => ({ modelli: [], fonti: [] }))]).then(([cat, norme, mod]) => {
    st.cat = cat; st.norme = norme; st.modelliJson = mod; st.modelli = M.modelliDa(mod); st.zoneClima = window.EUGENIO_CAR.tabelle(norme).RegioniClima;
    for (const c of cat.campi) st.per.set(c.id, { ...c, righe: 1, colonne: 1 });
    for (const t of cat.tabelle) for (const c of t.colonne) st.per.set(c.id, { ...c, etichetta: t.colonne.length > 1 ? `${t.titolo}: ${c.etichette[0]}` : t.titolo, gruppo: t.gruppo, nota: t.nota, fonte: t.fonte, stato: t.stato, attivo: t.attivo && t.id !== "modelli", righe: Array.isArray(t.righe) ? t.righe.length : t.righe, colonne: c.etichette.length, matrice: true });
    costruisciValori(); schedaDati(); st.pronto = true; $("chp-avviso-esistente").hidden = valore("CHPesistente") !== "Sì"; lato(); calcola(); if (schede.scelta !== "dati") tutto();
  }).catch((e) => { console.error(e); st.pronto = true; messaggio("chp-messaggio-valori", "L'elenco dei valori non si carica: ricarica la pagina.", true); messaggio("chp-messaggio-luogo", "I dati della pagina non si caricano: ricarica la pagina.", true); });
  window.EUGENIO_CHP_PAGINA = { st, valore, imposta, calcola, valoriTutti, serie, ingressiExcel, creaExcel, documento, vaiAlCampo, NON_NEL_COLLEGAMENTO };
})();
